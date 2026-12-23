"""LeakTrace API.  Run:  uvicorn api.main:app --port 8000   (from the repo root, with PYTHONPATH=.)

Paper Preparation Module  POST /api/prepare   (paper + centres + secret key) -> background job -> ZIP of per-centre PDFs
Investigation Dashboard   POST /api/decode    (photo + case id + key)         -> ranked centres, strength of match, accept/reject, overlay
Every route except health and login needs a signed-in account with the right role (see api/auth.py).
The secret key is used in memory only; it is never written to disk or logged.
"""
from __future__ import annotations
import os, io, json, uuid, zipfile, threading, hashlib, base64, time, re, secrets
from collections import OrderedDict
import numpy as np, cv2
from PIL import Image
from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Depends, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware
from common.config import DEFAULT_ALPHA
from common.keys import SignBank, word_offsets, derive_key
from embed.typeset import render, rasterise, to_image_pdf, FONTS
from decode.pipeline import Decoder
from decode.handwriting import blurred, read_oriented, read_page, transcribe
from decode.guided import PaperGuide
from decode.overlay import clearest_line, draw_overlay, NOTICE
from decode.advice import advise
from api import auth, audit, report, layers, issued, classroom
from common.wording import code, compile_plan, preflight
from common import order, paper_import
from embed.layered import check_layout

app = FastAPI(title="LeakTrace", description="Exam-paper leak attribution. " + NOTICE, docs_url=None, redoc_url=None, openapi_url=None)
app.include_router(classroom.router)
# Refuse other Host names so a web page cannot reach this local service through DNS rebinding
# (it matters more now that fresh installs have a known admin / 1234). Add a real host name here when deploying.
app.add_middleware(TrustedHostMiddleware, allowed_hosts=os.environ.get("LEAKTRACE_HOSTS", "localhost,127.0.0.1,[::1],testserver").split(","))
DATA = os.environ.get("LEAKTRACE_DATA", "outputs/cases")
os.makedirs(DATA, exist_ok=True)
ALPHA = float(os.environ.get("LEAKTRACE_ALPHA", DEFAULT_ALPHA))      # fixed by the operator, never by the person investigating
if not 0 < ALPHA <= 0.01: raise RuntimeError("LEAKTRACE_ALPHA must be above 0 and at most 0.01")
MB = 2 ** 20
MAX_PAPER, MAX_CENTRES, MAX_PHOTO, MAX_BODY, MAX_PIXELS = 2 * MB, 1 * MB, 25 * MB, 80 * MB, 64_000_000
MAX_TRANSCRIPT = 200_000     # bytes of leaked text compared with the exam; a 40-question paper is under 10,000
MAX_PHOTOS = 10
MAX_CACHED_DECODERS = 4
JOBS: dict[str, dict] = {}
_DEC: OrderedDict[str, Decoder] = OrderedDict()
_LOCK = threading.Lock()
_PREPARE_SLOT, _DECODE_SLOTS = threading.Semaphore(1), threading.Semaphore(2)
DISCLAIMER = ("A match is an investigative lead about a copy. It cannot prove who leaked it. "
              "Retyping removes spacing. Rewriting may also remove wording evidence.")

def log(user, action, **d): audit.record(f"{DATA}/audit.jsonl", user, action, **d)

@app.middleware("http")
async def limit_body(request: Request, call_next):
    """Refuse oversized uploads before reading them."""
    if request.method == "POST":
        n = request.headers.get("content-length", "")
        if not n.isdigit(): return JSONResponse(dict(detail="Content-Length required"), 411)
        if int(n) > MAX_BODY: return JSONResponse(dict(detail="upload too large"), 413)
    r = await call_next(request)
    r.headers["X-Content-Type-Options"] = "nosniff"; r.headers["X-Frame-Options"] = "DENY"; r.headers["Referrer-Policy"] = "no-referrer"
    r.headers["Content-Security-Policy"] = "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'"
    p = request.url.path      # the page itself is always re-checked, so an update shows up at once; asset names change with their content
    r.headers["Cache-Control"] = "no-store" if p.startswith("/api") else "public, max-age=31536000, immutable" if p.startswith("/assets/") and r.status_code == 200 else "no-cache"
    return r

# ---- input checks -----------------------------------------------------------------------------
def read_upload(f: UploadFile, limit: int, what: str) -> bytes:
    raw = f.file.read(limit + 1)
    if len(raw) > limit: raise HTTPException(413, f"the {what} is larger than {limit // MB} MB")
    return raw

def paper_from_upload(name: str, raw: bytes, lang: str) -> dict:
    if lang not in FONTS: raise HTTPException(400, f"language must be one of {sorted(FONTS)}")
    try: txt = raw.decode("utf-8-sig")
    except UnicodeDecodeError: raise HTTPException(400, "the paper must be UTF-8 text")
    if (name or "").lower().endswith(".json"):
        try: src = json.loads(txt)
        except ValueError: raise HTTPException(400, "the paper is not valid JSON")
        if not isinstance(src, dict): raise HTTPException(400, "the paper must be a JSON object")
        p = dict(lang=src.get("lang", lang), title=src.get("title"), subtitle=src.get("subtitle", ""), instructions=src.get("instructions", []), questions=src.get("questions"))
        ok = (p["lang"] in ("en", "hi") and all(isinstance(p[k], str) for k in ("title", "subtitle")) and
              all(isinstance(p[k], list) and all(isinstance(t, str) for t in p[k]) for k in ("instructions", "questions")))
        if not ok: raise HTTPException(400, "the paper needs a title, a list of questions, and language en or hi")
        if "alternatives" in src:
            p["alternatives"] = src["alternatives"]
        sections = src.get("sections")
    else:
        blocks = [b.strip().replace("\n", " ") for b in re.split(r"\n\s*\n", txt.strip().replace("\r", "")) if b.strip()]
        questions, sections = [], []
        for b in blocks[1:]:      # a block such as "Part B" names the questions after it
            if order.HEADING.fullmatch(b): sections.append([len(questions), b])
            else: questions.append(b)
        p = dict(lang=lang, title=blocks[0] if blocks else "", subtitle="", instructions=[], questions=questions)
    if not p["title"].strip() or not p["questions"] or any(not q.strip() for q in p["questions"]):
        raise HTTPException(400, "the paper needs a title and nonempty questions")
    if sections:
        try: p["sections"] = order.check(sections, len(p["questions"]))
        except ValueError as exc: raise HTTPException(400, str(exc)) from exc
    return p

_ID = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9 ._-]{0,62}[A-Za-z0-9_-])?")
_RESERVED = re.compile(r"(con|prn|aux|nul|com\d|lpt\d)(\..*)?", re.I)      # names Windows cannot use for files

def parse_centres(raw: bytes) -> list[str]:
    try: lines = raw.decode("utf-8-sig").splitlines()
    except UnicodeDecodeError: raise HTTPException(400, "the centre list must be UTF-8 text")
    ids = [l.split(",")[0].strip() for l in lines]
    ids = [i for i in ids if i and i.lower() not in ("centre", "centre_id", "id")]
    if not ids: raise HTTPException(400, "the centre list is empty")
    if len(ids) > 5000: raise HTTPException(400, "at most 5000 centres")
    for i in ids:      # ids become file names inside the ZIP
        if not _ID.fullmatch(i) or ".." in i or _RESERVED.fullmatch(i):
            raise HTTPException(400, f"centre id {i[:70]!r} is not allowed: use letters, digits, spaces and . _ - (max 64, no trailing dot)")
    if len({i.lower() for i in ids}) != len(ids): raise HTTPException(400, "centre ids must be unique (upper and lower case count as the same)")
    return ids

CASE_ID = re.compile(r"[0-9a-f]{10}|[0-9a-f]{32}")

def case_dir(case_id: str) -> str:
    if not CASE_ID.fullmatch(case_id) or not os.path.exists(f"{DATA}/{case_id}/meta.json"): raise HTTPException(404, "unknown case")
    return f"{DATA}/{case_id}"

def load_json(p):
    with open(p, encoding="utf-8") as f: return json.load(f)

# ---- accounts -----------------------------------------------------------------------------------
@app.post("/api/login")
def login(response: Response, user: str = Form(..., max_length=100), password: str = Form(..., max_length=200)):
    try: tok, me = auth.login(user, password)
    except HTTPException as e:      # an unknown name may be a mistyped password, so it is not written down
        log(user if user in auth.load_users() else "(unknown)", "login_failed", status=e.status_code); raise
    log(user, "login")
    response.set_cookie(auth.COOKIE, tok, max_age=auth.SESSION_S, httponly=True, samesite="strict", secure=os.environ.get("LEAKTRACE_HTTPS") == "1")
    return me

@app.post("/api/logout")
def logout(request: Request, response: Response, me=Depends(auth.current)):
    auth.logout(request.cookies.get(auth.COOKIE)); response.delete_cookie(auth.COOKIE); log(me["user"], "logout"); return dict(ok=True)

@app.get("/api/me")
def whoami(me=Depends(auth.current)): return me

# ---- preparation ----------------------------------------------------------------------------------
@app.get("/api/example/{name}")
def example(name: str, me=Depends(auth.need("preparer"))):
    if name not in ("english.json", "hindi.json", "layered.json", "centres.csv"):
        raise HTTPException(404, "unknown example")
    return FileResponse(f"data/mock_papers/{name}", filename=name)


@app.post("/api/paper/extract")
def extract_paper(paper: UploadFile = File(...), lang: str = Form("en"), me=Depends(auth.need("preparer"))):
    """PDF, Word or photo -> editable draft. Nothing is stored; the preparer checks it before use."""
    if lang not in FONTS: raise HTTPException(400, f"language must be one of {sorted(FONTS)}")
    raw = read_upload(paper, MAX_PHOTO, "paper")
    with _PREPARE_SLOT:
        try: draft = paper_import.extract(paper.filename, raw, lang, read_photo)
        except HTTPException: raise
        except ValueError as exc: raise HTTPException(400, str(exc)) from exc
        except Exception as exc: raise HTTPException(400, "could not read this file") from exc  # malformed PDF or image
    log(me["user"], "paper_extract", sha256=hashlib.sha256(raw).hexdigest(), ocr=draft["ocr"], questions=len(draft["questions"]))
    return draft


@app.post("/api/inspect")
def inspect(paper: UploadFile = File(...), centres: UploadFile = File(...), lang: str = Form("en"),
            automatic: bool = Form(False), layered: bool = Form(True), shuffle: bool = Form(False), me=Depends(auth.need("preparer"))):
    source = paper_from_upload(paper.filename, read_upload(paper, MAX_PAPER, "paper"), lang)
    ids = parse_centres(read_upload(centres, MAX_CENTRES, "centre list"))
    try:
        with _PREPARE_SLOT:
            preview = layers.draft(source, automatic, len(ids), layers.share(True, shuffle, ALPHA), preview=True) if layered else dict(choices=0, centres=len(ids))
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    if shuffle:
        n, sections = len(source["questions"]), order.check(source.get("sections"), len(source["questions"]))
        preview["order"] = dict(questions=n, sections=[dict(name=s[1], size=len(g)) for s, g in zip(sections, order.groups(sections, n))],
                                refers=order.refers(source["questions"]), needed=order.needed(len(ids), layers.share(False, True, ALPHA), sections, n),
                                most=order.capacity(sections, n, layers.share(False, True, ALPHA)),
                                most_with_wording=order.capacity(sections, n, layers.share(True, True, ALPHA)))
    log(me["user"], "inspect", automatic=automatic, choices=preview["choices"], centres=len(ids), shuffle=shuffle)
    return preview


def build_case(case_id, user, paper, ids, key, delta, eps, progress=lambda n: None, layered=False, shuffle=False):
    """Write a complete case (unmarked original, layout, ZIP of marked copies, meta) into the data folder."""
    d = f"{DATA}/{case_id}"; os.makedirs(d, exist_ok=True)
    pdf, layout = render(paper); salt = secrets.token_bytes(16)
    with open(f"{d}/master.pdf", "wb") as f: f.write(pdf)
    with open(f"{d}/layout.json", "w", encoding="utf-8") as f: json.dump(layout, f)
    case_key = derive_key(key, salt)
    part = layers.share(layered, shuffle, ALPHA)
    n, sections = len(paper["questions"]), order.check(paper.get("sections"), len(paper["questions"]))
    if shuffle:
        for _ in range(20):      # two centres rarely draw the same order; a new salt redraws all of them
            if order.preflight(case_key, ids, sections, n, part): break
            salt = secrets.token_bytes(16); case_key = derive_key(key, salt)
        else: raise ValueError("Could not give every centre its own question order. Turn shuffling off for this paper.")
    plan = compile_plan(paper, len(ids), part) if layered else None
    if plan:
        check_layout(paper, layout, plan)
        preflight(plan, case_key, ids)
    else:
        if not shuffle: bank = SignBank(case_key, layout, ids)
        paper = {k: v for k, v in paper.items() if k != "alternatives"}
    with open(f"{d}/paper.json", "w", encoding="utf-8") as f:
        json.dump(paper, f, ensure_ascii=False)
    answers = ["Centre," + ",".join(f"Printed question {i + 1}" for i in range(n))]
    with zipfile.ZipFile(f"{d}/copies.zip", "w", zipfile.ZIP_DEFLATED) as z:      # centre copies only: the unmarked original stays here
        for i, cid in enumerate(ids):
            if plan or shuffle:
                copy = plan.apply(paper, code(case_key, cid, plan.indices)) if plan else paper
                if shuffle:
                    drawn = order.permutation(case_key, cid, sections, n); copy = order.apply(copy, drawn)
                    answers.append(cid + "," + ",".join(str(q + 1) for q in drawn))
                _, reference = render(copy)
                bank = SignBank(case_key, reference, [cid])
            else:
                copy, reference = paper, layout
            off = word_offsets(reference, bank, 0 if plan or shuffle else i, delta, eps)
            z.writestr(f"copies/{cid}.pdf", to_image_pdf(render(copy, off)[0]))
            progress(i + 1)
        z.writestr("README.txt", f"LeakTrace case {case_id}\nOne PDF per centre. Give each centre only its own file, and print at 100% / actual size.\n{DISCLAIMER}\n")
    # written last: a case exists only once it is complete
    meta = dict(version=2, check_issued=True, salt=salt.hex(), centres=ids, delta=delta, eps=eps, lang=paper["lang"], title=paper["title"], created=time.time(), created_by=user)
    if plan:
        meta.update(version=4 if "extra_readings" in paper else 3, wording=len(plan.indices), wording_alpha=part,
                    automatic=paper.get("grammar_version") == 1)
    if shuffle:
        meta["order"] = sections
        with open(f"{d}/order.csv", "w", encoding="utf-8-sig", newline="") as f: f.write("\r\n".join(answers) + "\r\n")
    with open(f"{d}/meta.json.tmp", "w", encoding="utf-8") as f: json.dump(meta, f)
    os.replace(f"{d}/meta.json.tmp", f"{d}/meta.json")

def _prepare_worker(job_id, user, layered, shuffle, *args):
    J = JOBS[job_id]
    try:
        with _PREPARE_SLOT: build_case(job_id, user, *args, progress=lambda n: J.update(done=n), layered=layered, shuffle=shuffle)
        log(user, "prepare_done", case=job_id); J["state"] = "done"
    except Exception as e:
        log(user, "prepare_failed", case=job_id, error=type(e).__name__); J["error"] = str(e); J["state"] = "error"

@app.post("/api/prepare")
def prepare(paper: UploadFile = File(...), centres: UploadFile = File(...), key: str = Form(..., max_length=500), lang: str = Form("en"),
            delta: float = Form(0.30), eps: float = Form(0.30), wording: bool = Form(False),
            automatic: bool = Form(False), approved_pairs: str | None = Form(None), shuffle: bool = Form(False),
            me=Depends(auth.need("preparer"))):
    if len(key.strip()) < 12: raise HTTPException(400, "secret key must be at least 12 characters")
    if not (0.02 <= delta <= 1.5 and 0.02 <= eps <= 1.5): raise HTTPException(400, "delta/epsilon must be between 0.02 and 1.5 pt")
    pap = paper_from_upload(paper.filename, read_upload(paper, MAX_PAPER, "paper"), lang); ids = parse_centres(read_upload(centres, MAX_CENTRES, "centre list"))
    layered = automatic or wording
    if layered:
        try:
            with _PREPARE_SLOT:
                pap = layers.draft(pap, automatic, len(ids), layers.share(True, shuffle, ALPHA), approved_pairs)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
    if shuffle:
        try: order.preflight(b"size check only", ids, order.check(pap.get("sections"), len(pap["questions"])), len(pap["questions"]), layers.share(layered, True, ALPHA))
        except ValueError as exc: raise HTTPException(400, str(exc)) from exc
    job_id = uuid.uuid4().hex[:10]; os.makedirs(f"{DATA}/{job_id}")
    JOBS[job_id] = dict(state="running", done=0, total=len(ids))
    log(me["user"], "prepare", case=job_id, centres=len(ids), delta=delta, eps=eps, layered=layered, automatic=automatic, shuffle=shuffle)
    threading.Thread(target=_prepare_worker, args=(job_id, me["user"], layered, shuffle, pap, ids, key, delta, eps), daemon=True).start()
    return dict(case_id=job_id, centres=len(ids))

@app.get("/api/prepare/{job_id}")
def prepare_status(job_id: str, me=Depends(auth.need("preparer"))):
    if job_id in JOBS: return JOBS[job_id]
    n = len(load_json(f"{case_dir(job_id)}/meta.json")["centres"])      # finished before the last restart
    return dict(state="done", done=n, total=n)

@app.get("/api/prepare/{job_id}/zip")
def prepare_zip(job_id: str, me=Depends(auth.need("preparer"))):
    d = case_dir(job_id)
    if not os.path.exists(f"{d}/copies.zip"): raise HTTPException(404, "not ready")
    if load_json(f"{d}/meta.json").get("version", 1) < 2:
        raise HTTPException(404, "legacy archive contains the private original")
    log(me["user"], "download_copies", case=job_id)
    return FileResponse(f"{d}/copies.zip", media_type="application/zip", filename=f"leaktrace_{job_id}.zip")

@app.get("/api/prepare/{job_id}/order")
def answer_order(job_id: str, me=Depends(auth.need("preparer"))):
    """For marking: which original question stands at each printed number of each centre's copy."""
    d = case_dir(job_id)
    if not os.path.exists(f"{d}/order.csv"): raise HTTPException(404, "every copy of this exam has the same order")
    log(me["user"], "download_order", case=job_id)
    return FileResponse(f"{d}/order.csv", media_type="text/csv", filename=f"leaktrace_{job_id}_answer_order_keep_secret.csv")

@app.get("/api/prepare/{job_id}/original")
def original(job_id: str, me=Depends(auth.need("preparer"))):
    d = case_dir(job_id); log(me["user"], "download_unmarked_original", case=job_id)
    return FileResponse(f"{d}/master.pdf", media_type="application/pdf", filename=f"leaktrace_{job_id}_UNMARKED_keep_secret.pdf")

# ---- investigation --------------------------------------------------------------------------------
@app.get("/api/cases")
def cases(me=Depends(auth.current)):
    out = []
    for c in sorted(os.listdir(DATA)):
        if CASE_ID.fullmatch(c) and os.path.exists(f"{DATA}/{c}/meta.json"):
            m = load_json(f"{DATA}/{c}/meta.json")
            out.append(dict(case_id=c, title=m["title"], lang=m["lang"], created=m["created"], n_centres=len(m["centres"]),
                            wording=m.get("wording", 0), archive=m.get("version", 1) >= 2, shuffled=bool(m.get("order")),
                            text=bool(m.get("wording") or m.get("check_issued"))))
    return sorted(out, key=lambda c: -c["created"])

def _decoder(case_id, key):
    d = case_dir(case_id); meta = load_json(f"{d}/meta.json")
    k = layers.case_key(case_id, meta, key)
    if k is None:
        raise HTTPException(400, "Key does not match this legacy case.")
    kh = hashlib.sha256(case_id.encode() + b"|" + k).hexdigest()
    with _LOCK:
        if kh not in _DEC:
            with open(f"{d}/master.pdf", "rb") as f: master = rasterise(f.read())
            _DEC[kh] = Decoder(load_json(f"{d}/layout.json"), master, k, meta["centres"], meta["delta"], meta["eps"], alpha=ALPHA)
            while len(_DEC) > MAX_CACHED_DECODERS: _DEC.popitem(last=False)
        _DEC.move_to_end(kh); return _DEC[kh], meta

def read_photo(raw: bytes):
    try:
        with Image.open(io.BytesIO(raw)) as im: w, h = im.size      # header only: size is checked before any pixels are unpacked
    except Exception: raise HTTPException(400, "could not read the image")
    if min(w, h) < 16: raise HTTPException(400, "the photo is too small")
    if w * h > MAX_PIXELS: raise HTTPException(413, f"the photo is larger than {MAX_PIXELS // 10 ** 6} megapixels")
    img = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)
    if img is None: raise HTTPException(400, "could not read the image")
    return img

_HANDWRITING_SLOT = threading.Semaphore(1)


@app.post("/api/handwriting")
def handwriting(photo: UploadFile = File(...), case_id: str = Form("", max_length=32),
                key: str = Form("", max_length=500), mode: str = Form("", max_length=8),
                rotation: int = Form(-1), me=Depends(auth.need("investigator"))):
    if mode not in ("", "fast", "full", "unclear", "best") or rotation not in (-1, 0, 90, 180, 270):
        raise HTTPException(400, "Choose a valid reader and page rotation.")
    raw = read_upload(photo, MAX_PHOTO, "photo")
    with _HANDWRITING_SLOT:
        img = read_photo(raw)
        if min(img.shape[:2]) < 64:
            raise HTTPException(400, "Use an upright photo showing the page.")
        try:
            guide = None
            if case_id and key:
                d = case_dir(case_id)
                meta = load_json(f"{d}/meta.json")
                if meta.get("wording") and meta.get("lang") == "en" and meta.get("check_issued"):
                    # Only unlock the approved text with a verified case key.
                    k = layers.case_key(case_id, meta, key)
                    if k is None or not issued.matches(d, meta, k, meta["centres"][0]):
                        raise HTTPException(400, "Cannot verify this exam key and archive. Check the key or use plain OCR.")
                    paper = load_json(f"{d}/paper.json")
                    plan = compile_plan(paper, len(meta["centres"]), meta["wording_alpha"])
                    guide = PaperGuide(paper, plan)
            if mode or rotation != -1:
                rows, angle, reader = read_oriented(img, mode=mode or "full", rotation=rotation,
                                                    paired=bool(guide))
                result = guide.review(rows) if guide else dict(lines=[line for line, _ in rows if line])
                if mode == "unclear":      # a second reading that differs is offered next to the first
                    for line, (kept, other) in zip(result["lines"], rows):
                        if other and line["uncertain"]: line["other"] = other["text"] if line["text"] != other["text"] else kept["text"]
                result.update(rotation=angle, reader=reader, blurred=blurred(img, angle))
            else:
                # Existing API clients retain their original reader and response format.
                result = guide.review(read_page(img, paired=True)) if guide else dict(lines=transcribe(img))
        except (FileNotFoundError, ImportError) as exc:
            raise HTTPException(503, "The best-quality reader is not installed. Run scripts/get_handwriting_model.py best, or use the thorough read." if mode == "best"
                                else "Install local handwriting models and ONNX Runtime.") from exc
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
    log(me["user"], "handwriting", sha256=hashlib.sha256(raw).hexdigest(), lines=len(result["lines"]))
    return result


def _plain(v):
    if isinstance(v, (np.floating, np.integer)): return v.item()
    if isinstance(v, dict): return {k: _plain(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)): return [_plain(x) for x in v]
    return v

_PUBLIC = ("accept", "reason", "best_centre", "ranking", "candidate_centres", "lines_by_centre", "conflict", "p_best", "z_best", "margin_z", "chance_match", "n_centres",
           "n_gaps", "n_lines", "n_photos_used", "page", "channel", "evidence", "ambiguous", "issued_mismatch")

@app.post("/api/decode")
def decode(photo: list[UploadFile] | None = File(None), case_id: str = Form(...),
           key: str = Form(..., max_length=500), note: str = Form("", max_length=500),
           text: list[str] | None = Form(None), me=Depends(auth.need("investigator"))):
    """Photos and/or transcribed fragments of one leaked copy."""
    photo = photo or []
    texts = [t for t in text or [] if t.strip()]
    if not photo and not texts: raise HTTPException(400, "Provide photos or a transcript.")
    if len(photo) > MAX_PHOTOS or len(texts) > MAX_PHOTOS:
        raise HTTPException(400, f"At most {MAX_PHOTOS} photos and {MAX_PHOTOS} text fragments.")
    if sum(len(t.encode()) for t in texts) > MAX_TRANSCRIPT:
        raise HTTPException(413, "Transcript too large.")
    d = case_dir(case_id)
    meta = load_json(f"{d}/meta.json")
    if texts and not (meta.get("wording") or meta.get("check_issued")):
        raise HTTPException(400, "This case only supports photos.")
    hashes = [hashlib.sha256(t.encode()).hexdigest() for t in texts]
    raws = [read_upload(f, MAX_PHOTO, "photo") for f in photo]; shas = [hashlib.sha256(r).hexdigest() for r in raws]
    if len(set(shas)) != len(shas): raise HTTPException(400, "the same photo was added twice")
    with _DECODE_SLOTS:
        imgs = [read_photo(r) for r in raws]
        if meta.get("wording") or meta.get("order"):
            k = layers.case_key(case_id, meta, key)
            if k is None: raise HTTPException(400, "Key does not match this legacy case.")
            r, singles, dec = layers.investigate(load_json(f"{d}/paper.json"), meta, k, ALPHA,
                                                 imgs, texts, load_json(f"{d}/layout.json") if imgs else None)
        elif not imgs:      # spacing marks only: the text can still show which exam this is
            k = layers.case_key(case_id, meta, key)
            r, singles, dec = dict(accept=False, ranking=[], n_centres=len(meta["centres"]),
                                   reason="These copies carry spacing marks only, so a retyped text cannot show which centre it came from. "
                                          "Add a photo of the leaked copy if there is one."), [], None
        else:
            dec, meta = _decoder(case_id, key)
            r, singles = dec.decode_many(imgs, ocr_scales=(1.5, 3.0, 4.5), deskew=True)
            r["channel"] = "spacing"
            k = dec.bank.key
        if meta.get("check_issued"):
            centre = r.get("best_centre") if r["accept"] else next(
                (s["best_centre"] for s in singles if s["accept"]), None)
            # Without a lead any copy tells whether the key opens this exam: a wrong key looks like weak evidence otherwise.
            if not issued.matches(d, meta, k, centre or meta["centres"][0]):
                r = dict(accept=False, issued_mismatch=True, ranking=[], n_centres=len(meta["centres"]),
                         reason="This key does not reproduce the copies issued for this exam. Check that you chose the right exam and "
                                "entered the whole key. If both are right, the saved case files or the fonts have changed since then.")
                for s in singles:
                    s.update(accept=False, best_centre=None, chance_match=None, reason=r["reason"])
        # The questions themselves are shown only to someone who holds the exam's key.
        content = layers.compare(load_json(f"{d}/paper.json"), texts) if texts and meta.get("check_issued") and not r.get("issued_mismatch") else None
    if not r["accept"]:
        r.update(best_centre=None, ranking=[], candidate_centres=[], lines_by_centre={})
    photos = []
    for f, sha, s in zip(photo, shas, singles):
        g = s.get("_debug"); overlay = line = None
        if g is not None and r["accept"] and ("spacing" in r["channel"] or r["channel"] == "both"):
            ov = draw_overlay(cv2.cvtColor(g["norm"], cv2.COLOR_GRAY2BGR), g, dec.bank, r["best"], meta["delta"], meta["eps"])
            overlay = "data:image/jpeg;base64," + base64.b64encode(cv2.imencode(".jpg", ov, [cv2.IMWRITE_JPEG_QUALITY, 85])[1]).decode()
            line = clearest_line(g, dec.bank, r["best"], meta["delta"])      # words the saved overlay already shows
        if not s["accept"] or r.get("ambiguous"):
            s.update(best_centre=None, accept=False)
        photos.append(dict(name=re.sub(r"[^\w .()-]", "_", os.path.basename(f.filename or "photo"))[:80], sha256=sha, overlay=overlay, line=line,
                           **{k: _plain(s.get(k)) for k in ("accept", "reason", "best_centre", "chance_match", "n_gaps", "n_lines", "page", "recovery", "motion_px")}))
    out = dict(id=uuid.uuid4().hex[:12], created=time.time(), by=me["user"], note=note.strip(), case_id=case_id, case_title=meta["title"], alpha=ALPHA,
               result={k: _plain(r.get(k)) for k in _PUBLIC}, advice=advise(r, singles, len(meta["centres"]), ALPHA),
               photos=photos, transcript_sha256=hashes, notice=NOTICE, disclaimer=DISCLAIMER)
    if content:      # saved without the leaked or original wording
        out["content"] = dict(total=content["total"], rows=[{k: x[k] for k in ("question", "score", "changed")} for x in content["rows"]])
    os.makedirs(f"{DATA}/results", exist_ok=True); p = f"{DATA}/results/{out['id']}.json"
    with open(p + ".tmp", "w", encoding="utf-8") as f: json.dump(out, f)
    os.replace(p + ".tmp", p)
    log(me["user"], "decode", case=case_id, result=out["id"], photo_sha256=shas, transcript_sha256=hashes,
        channel=r.get("channel"), accept=bool(r["accept"]), centre=r.get("best_centre") if r["accept"] else None,
        p=_plain(r.get("p_best")), alpha=ALPHA)
    return JSONResponse(dict(out, content=content) if content else out)

def load_result(rid: str) -> dict:
    if not re.fullmatch(r"[0-9a-f]{12}", rid) or not os.path.exists(f"{DATA}/results/{rid}.json"): raise HTTPException(404, "unknown result")
    return load_json(f"{DATA}/results/{rid}.json")

@app.get("/api/results")
def results(me=Depends(auth.need("investigator"))):
    d = f"{DATA}/results"; out = []
    for f in os.listdir(d) if os.path.isdir(d) else []:
        if re.fullmatch(r"[0-9a-f]{12}\.json", f):
            r = load_json(f"{d}/{f}")
            out.append(dict({k: r[k] for k in ("id", "created", "by", "note", "case_id", "case_title")}, accept=r["result"]["accept"], best_centre=r["result"]["best_centre"] if r["result"]["accept"] else None, n_photos=len(r["photos"]), n_text=len(r.get("transcript_sha256", []))))
    return sorted(out, key=lambda r: -r["created"])

@app.get("/api/results/{rid}")
def result(rid: str, me=Depends(auth.need("investigator"))): return load_result(rid)

@app.get("/api/results/{rid}/report")
def result_report(rid: str, me=Depends(auth.need("investigator"))):
    r = load_result(rid); pdf = report.build(r); log(me["user"], "download_report", result=rid, case=r["case_id"])
    return Response(pdf, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="leaktrace_report_{rid}.pdf"'})

@app.get("/api/health")
def health(): return dict(ok=True, notice=NOTICE)

# the built web app (web/dist), so that one process serves everything; during development `make web` is used instead
_WEB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web", "dist")
if os.path.isdir(_WEB): app.mount("/", StaticFiles(directory=_WEB, html=True), name="web")
