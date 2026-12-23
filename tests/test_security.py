import io, json, os, re, shutil, time, zipfile, threading
import cv2, numpy as np, pymupdf, pytest
from fastapi.testclient import TestClient
from api import main, auth, audit
from common.keys import derive_key, SignBank, word_offsets
from embed.typeset import render, rasterise, to_image_pdf
from degrade.simulate import Degrade, photograph

PW, KEY = "test-password-123", "security-test-secret-key"
PAPER = json.load(open("data/mock_papers/english.json", encoding="utf-8")); PAPER["questions"] = PAPER["questions"][:10]
LOG = f"{main.DATA}/audit.jsonl"

@pytest.fixture(scope="module", autouse=True)
def accounts():
    auth.add_user("prep", PW, ["preparer"]); auth.add_user("inv", PW, ["investigator"])

def client(user=None):
    c = TestClient(main.app)
    if user: assert c.post("/api/login", data={"user": user, "password": PW}).status_code == 200
    return c

def prepare(c, centres="A1\nA2\nA3", paper=None, name="p.json", **data):
    raw = json.dumps(PAPER) if paper is None else paper
    return c.post("/api/prepare", files={"paper": (name, raw), "centres": ("c.csv", centres)}, data={"key": KEY, "lang": "en", **data})

@pytest.fixture(scope="module")
def case(accounts):
    c = client("prep"); r = prepare(c); assert r.status_code == 200, r.text
    cid = r.json()["case_id"]
    for _ in range(120):
        s = c.get(f"/api/prepare/{cid}").json()
        if s["state"] != "running": break
        time.sleep(1)
    assert s["state"] == "done", s
    return cid

def photo(page, seed=5):
    img, _ = photograph(page, Degrade(out_width=1600, persp=0.3, blur=1.0, noise=3, jpeg=85, seed=seed), [595.28, 841.89])
    return cv2.imencode(".jpg", img)[1].tobytes()

# ---- who can do what --------------------------------------------------------------------------
def test_everything_needs_a_login_and_the_right_role(case):
    routes = [("get", "/api/me", "any"), ("get", "/api/cases", "any"), ("get", f"/api/prepare/{case}", "prep"), ("get", f"/api/prepare/{case}/zip", "prep"),
              ("get", f"/api/prepare/{case}/original", "prep"), ("get", f"/api/prepare/{case}/order", "prep"), ("post", "/api/prepare", "prep"), ("post", "/api/decode", "inv"), ("post", "/api/logout", "any"),
              ("get", "/api/results", "inv"), ("get", "/api/results/{rid}", "inv"), ("get", "/api/results/{rid}/report", "inv")]
    routes.extend([("post", "/api/inspect", "prep"), ("get", "/api/example/english.json", "prep"), ("post", "/api/paper/extract", "prep")])
    routes.extend([("post", "/api/handwriting", "inv"), ("get", "/api/classroom/pack", "inv")])
    routes.extend(("post", "/api/classroom/" + name, "inv") for name in ("draw", "trace", "reveal"))
    endpoints = [*main.app.routes, *main.classroom.router.routes]
    listed = {(m.lower(), r.path) for r in endpoints if getattr(r, "path", "").startswith("/api") for m in r.methods if m != "HEAD"}
    assert len(listed) == len(routes) + 2                                # + health and login: a new route must be added here
    anon, prep, inv = client(), client("prep"), client("inv")
    for m, url, who in routes:
        assert getattr(anon, m)(url).status_code == 401, url
        if who == "prep": assert getattr(inv, m)(url).status_code == 403, url
        if who == "inv": assert getattr(prep, m)(url).status_code == 403, url
    assert anon.get("/openapi.json").status_code == 404 and anon.get("/docs").status_code == 404

def test_logout_and_account_removal_end_the_session():
    c = client("inv"); tok = c.cookies[auth.COOKIE]; c.post("/api/logout")
    assert TestClient(main.app, cookies={auth.COOKIE: tok}).get("/api/me").status_code == 401
    auth.add_user("temp", PW, ["investigator"]); c = client("temp"); assert c.get("/api/me").status_code == 200
    u = auth.load_users(); del u["temp"]; auth._save(u); assert c.get("/api/me").status_code == 401

def test_session_cookie_and_cors():
    r = client().post("/api/login", data={"user": "inv", "password": PW}, headers={"Origin": "https://evil.example"})
    sc = r.headers["set-cookie"].lower(); assert "httponly" in sc and "samesite=strict" in sc
    assert "access-control-allow-origin" not in r.headers

def test_passwords_are_hashed_and_guessing_is_limited():
    assert PW not in open(auth.users_path()).read()
    auth.add_user("victim", PW, ["investigator"]); c = client()
    codes = [c.post("/api/login", data={"user": "victim", "password": f"wrong-{i}"}).status_code for i in range(7)]
    assert codes == [401] * 5 + [429] * 2
    assert c.post("/api/login", data={"user": "victim", "password": PW}).status_code == 429
    with pytest.raises(ValueError): auth.add_user("x", "short", ["preparer"])

def test_default_admin_only_when_there_are_no_accounts(monkeypatch, tmp_path):
    assert not auth.ensure_default_admin() and "admin" not in auth.load_users()      # real accounts exist: no admin
    monkeypatch.setenv("LEAKTRACE_USERS", str(tmp_path / "fresh.json"))
    assert auth.ensure_default_admin() and not auth.ensure_default_admin()
    assert auth.login("admin", "1234")[1]["roles"] == list(auth.ROLES)

def test_rebound_host_names_are_refused():
    assert client().get("/api/health", headers={"Host": "evil.example"}).status_code == 400
    assert client().get("/api/health", headers={"Host": "127.0.0.1:8000"}).status_code != 400

# ---- inputs -----------------------------------------------------------------------------------------
@pytest.mark.parametrize("bad", ["../evil", "a/b", "a\\b", "C:evil", "..", "x.", "CON", "nul.txt", "A" * 65, "A1\na1", "", "=cmd", "x\x00y"])
def test_bad_centre_ids_are_refused(bad): assert prepare(client("prep"), centres=bad).status_code == 400

def test_ordinary_centre_ids_are_accepted(): assert main.parse_centres(b"\xef\xbb\xbfcentre_id,city\nDelhi 01,x\nK-2_b.3,y\n") == ["Delhi 01", "K-2_b.3"]

@pytest.mark.parametrize("paper,name,data", [("{", "p.json", {}), ("[]", "p.json", {}), ('{"title":1,"questions":["a"]}', "p.json", {}), ('{"title":"t","questions":"abc"}', "p.json", {}),
    ('{"title":"t","questions":["a"],"lang":"\\"><script>"}', "p.json", {}), ("", "p.txt", {}), (b"\xff\xfe\x00", "p.txt", {}), (None, "p.json", {"lang": "xx"}), (None, "p.json", {"key": "short"}), (None, "p.json", {"delta": "9"})])
def test_bad_papers_are_refused(paper, name, data): assert prepare(client("prep"), paper=paper, name=name, **data).status_code == 400

def test_size_limits(monkeypatch, case):
    c = client("inv"); d = {"case_id": case, "key": KEY}
    small = cv2.imencode(".png", np.zeros((50, 50), np.uint8))[1].tobytes()
    monkeypatch.setattr(main, "MAX_PIXELS", 100); assert c.post("/api/decode", files={"photo": ("x.png", small)}, data=d).status_code == 413
    monkeypatch.setattr(main, "MAX_PHOTO", 10); assert c.post("/api/decode", files={"photo": ("x.png", small)}, data=d).status_code == 413
    monkeypatch.setattr(main, "MAX_BODY", 10); assert c.post("/api/login", data={"user": "a", "password": "b"}).status_code == 413
    assert c.post("/api/login", content=(b for b in [b"user=a"])).status_code == 411
    monkeypatch.undo()
    assert c.post("/api/decode", files={"photo": ("x.jpg", b"not an image")}, data=d).status_code == 400

@pytest.mark.parametrize("cid", ["../cases", "..", "0000000000", "x" * 10])
def test_case_id_cannot_leave_the_data_folder(cid):
    small = cv2.imencode(".png", np.zeros((50, 50), np.uint8))[1].tobytes()
    assert client("inv").post("/api/decode", files={"photo": ("x.png", small)}, data={"case_id": cid, "key": KEY}).status_code == 404

# ---- what leaves the server ---------------------------------------------------------------------------
def test_zip_has_only_image_only_centre_copies(case):
    c = client("prep"); z = zipfile.ZipFile(io.BytesIO(c.get(f"/api/prepare/{case}/zip").content))
    assert sorted(z.namelist()) == ["README.txt", "copies/A1.pdf", "copies/A2.pdf", "copies/A3.pdf"]
    for n in z.namelist()[:3]:
        doc = pymupdf.open(stream=z.read(n), filetype="pdf"); assert len(doc) >= 1
        for p in doc:
            assert p.get_text().strip() == "" and not p.get_fonts() and not p.get_drawings() and len(p.get_images()) == 1
            assert abs(p.rect.width - 595.28) < 0.1 and abs(p.rect.height - 841.89) < 0.1           # prints at true size
        assert not any(doc.metadata[k] for k in ("title", "author", "subject", "keywords", "creator"))
    assert "".join(p.get_text() for p in pymupdf.open(stream=c.get(f"/api/prepare/{case}/original").content, filetype="pdf")).strip()

def test_secret_key_is_not_on_disk(case):
    meta = json.load(open(f"{main.DATA}/{case}/meta.json")); k = derive_key(KEY, bytes.fromhex(meta["salt"]))
    for root, _, files in os.walk(main.DATA):
        for f in files:
            raw = open(os.path.join(root, f), "rb").read()
            assert KEY.encode() not in raw and k not in raw and k.hex().encode() not in raw
    assert derive_key(KEY, b"a" * 16) != derive_key(KEY, b"b" * 16) and not os.path.exists(f"{main.DATA}/_nullcache")

def test_status_survives_a_restart(case, monkeypatch):
    monkeypatch.setattr(main, "JOBS", {}); c = client("prep")
    assert c.get(f"/api/prepare/{case}").json()["state"] == "done" and c.get(f"/api/prepare/{case}/zip").status_code == 200

# ---- investigation ---------------------------------------------------------------------------------------
def test_threshold_is_fixed_and_result_is_logged(case):
    z = zipfile.ZipFile(io.BytesIO(client("prep").get(f"/api/prepare/{case}/zip").content)); raw = photo(rasterise(z.read("copies/A2.pdf"))[0])
    r = client("inv").post("/api/decode", files={"photo": ("leak.jpg", raw)}, data={"case_id": case, "key": KEY, "alpha": "0.9"}).json(); out, r = r, r["result"]
    assert r["accept"] and r["best_centre"] == "A2" and out["alpha"] == main.ALPHA == 1e-3
    assert "confidence" not in r and r["chance_match"].startswith("less than 1 in")
    e = [json.loads(l) for l in open(LOG)][-1]
    assert e["action"] == "decode" and e["user"] == "inv" and e["details"]["centre"] == "A2" and e["details"]["photo_sha256"] == [out["photos"][0]["sha256"]]

def test_saved_result_and_report(case):
    inv = client("inv"); plain = photo(rasterise(client("prep").get(f"/api/prepare/{case}/original").content)[0])
    out = inv.post("/api/decode", files=[("photo", ("<b>x</b>.jpg", plain)), ("photo", ("y.jpg", photo(rasterise(client("prep").get(f"/api/prepare/{case}/original").content)[0], 9)))],
                   data={"case_id": case, "key": KEY, "note": "<script>alert(1)</script>"}).json()
    assert not out["result"]["accept"] and len(out["photos"]) == 2 and "<" not in out["photos"][0]["name"]
    assert out["advice"] and all(set(x) == {"code", "title", "text", "photos"} for x in out["advice"])
    assert inv.get("/api/results").json()[0]["id"] == out["id"] and inv.get(f"/api/results/{out['id']}").json() == out
    pdf = inv.get(f"/api/results/{out['id']}/report"); txt = "".join(p.get_text() for p in pymupdf.open(stream=pdf.content, filetype="pdf"))
    assert out["id"] in txt and out["photos"][0]["sha256"][:16] in txt.replace("\n", "") and "not proof" in txt.lower() and "<script>alert(1)" in txt and KEY not in txt
    assert inv.get("/api/results/..%2Faudit").status_code == 404 and inv.get("/api/results/zzzzzzzzzzzz").status_code == 404
    twice = [("photo", ("a.jpg", plain)), ("photo", ("b.jpg", plain))]
    assert inv.post("/api/decode", files=twice, data={"case_id": case, "key": KEY}).status_code == 400

def test_cases_made_before_this_version_still_decode():
    cid, d = "00000000aa", f"{main.DATA}/00000000aa"; os.makedirs(d, exist_ok=True)
    pdf, lay = render(PAPER); ids = [f"K{i}" for i in range(6)]; off = word_offsets(lay, SignBank(KEY, lay, ids), 4, .3, .3)
    open(f"{d}/master.pdf", "wb").write(pdf); json.dump(lay, open(f"{d}/layout.json", "w"))
    json.dump(dict(centres=ids, delta=.3, eps=.3, lang="en", title="old", created=0), open(f"{d}/meta.json", "w"))
    r = client("inv").post("/api/decode", files={"photo": ("l.jpg", photo(rasterise(render(PAPER, off)[0])[0]))}, data={"case_id": cid, "key": KEY}).json()["result"]
    assert r["accept"] and r["best_centre"] == "K4"

# ---- activity log --------------------------------------------------------------------------------------------
def test_log_has_no_secrets_and_is_intact(case):
    c = client(); c.post("/api/login", data={"user": "my-mistyped-password", "password": "zzz-typed-here"})
    raw = open(LOG).read(); assert KEY not in raw and PW not in raw and "my-mistyped-password" not in raw and "zzz-typed-here" not in raw
    assert audit.verify(LOG)[0]

@pytest.mark.parametrize("how", ["edit", "delete", "swap"])
def test_log_tampering_is_detected(tmp_path, how):
    p = str(tmp_path / "a.jsonl")
    ts = [threading.Thread(target=audit.record, args=(p, "u", "act"), kwargs=dict(i=i)) for i in range(12)]
    [t.start() for t in ts]; [t.join() for t in ts]; assert audit.verify(p)[:2] == (True, 12)
    L = open(p).read().splitlines()
    if how == "edit": L[4] = L[4].replace('"u"', '"v"')
    elif how == "delete": del L[4]
    else: L[4], L[5] = L[5], L[4]
    open(p, "w").write("\n".join(L) + "\n"); assert audit.verify(p)[:2] == (False, 4)
