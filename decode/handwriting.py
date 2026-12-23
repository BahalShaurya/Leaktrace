"""Local English page OCR. No case, candidate list or expected answers enter this module."""
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import re

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1] / "models" / "handwriting"
HASHES = {
    "det.onnx": "6bdf743af375b13fbbeeb47a91a40063af5bfb7a7f197f6df8cb990dc827e5d6",
    "rec.onnx": "1205c2e14cc3ecaf7a57fe14736521ded32489603c40d98e36fe4212a70d8be5",
    "rec.dict.json": "02c0a0121c577dfa211f11de21084e3abd23478a77ea4fbdf71ee7a3e990a717",
}


def place(name):
    """Folder of an optional model. Under WSL a project on a Windows drive (/mnt/...) is read at about 12 MB/s, minutes for
    these files, so they belong in the Linux home. A copy already inside the project is still used."""
    home = Path.home() / ".leaktrace-models" / name
    return home if str(ROOT).startswith("/mnt/") and (home.exists() or not (ROOT / name).exists()) else ROOT / name


# Optional stronger line reader: Microsoft TrOCR base handwritten (MIT), fp32 ONNX export
# by Xenova at revision e301d1c4. 1.3 GB, fetched by scripts/get_handwriting_model.py, not in git.
# The int8 export of the same model invents text on real photos; do not swap it in.
TROCR = place("trocr")
TROCR_HASHES = {
    "encoder_model.onnx": "0bece888fe151d9971052f81b60f14de9995de9f7c099927a08764b2be158836",
    "decoder_model.onnx": "329ea84731810097e1ab02cc1b79b205d2851b5a22203c8f88206739141566b6",
    "decoder_with_past_model.onnx": "8fa0136b7712127f7069fc39ac996863148b9de5ac27863ab4465f8434bfb773",
    "vocab.json": "ed19656ea1707df69134c4af35c8ceda2cc9860bf2c3495026153a133670ab5e",
}


def artifact(name):
    raw = (ROOT / ("PP-OCRv5_mobile_" + name)).read_bytes()
    if hashlib.sha256(raw).hexdigest() != HASHES[name]:
        raise ValueError("Unexpected handwriting model checksum.")
    return raw


@lru_cache(maxsize=1)
def models():
    import onnxruntime as ort
    options = ort.SessionOptions()
    options.intra_op_num_threads = 3
    options.log_severity_level = 3

    def session(name):
        return ort.InferenceSession(artifact(name), options, providers=["CPUExecutionProvider"])

    return session("det.onnx"), session("rec.onnx"), ["", *json.loads(artifact("rec.dict.json")), " "]


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def byte_decoder():
    """GPT-2 byte-level BPE alphabet, inverted."""
    bs = list(range(33, 127)) + list(range(161, 173)) + list(range(174, 256))
    cs, n = bs[:], 0
    for b in range(256):
        if b not in bs:
            bs.append(b)
            cs.append(256 + n)
            n += 1
    return {chr(c): b for b, c in zip(bs, cs)}


@lru_cache(maxsize=1)
def trocr():
    """Encoder, decoder, vocabulary and byte map, or None when the files were not fetched."""
    if not all((TROCR / name).exists() for name in TROCR_HASHES):
        return None
    for name, expected in TROCR_HASHES.items():
        if sha256(TROCR / name) != expected:
            raise ValueError("Unexpected handwriting model checksum.")
    import onnxruntime as ort
    options = ort.SessionOptions()
    options.intra_op_num_threads = 3
    options.log_severity_level = 3
    enc, dec, step = (ort.InferenceSession(str(TROCR / name), options, providers=["CPUExecutionProvider"])
                      for name in ("encoder_model.onnx", "decoder_model.onnx", "decoder_with_past_model.onnx"))
    vocab = {i: t for t, i in json.loads((TROCR / "vocab.json").read_text("utf8")).items()}
    return enc, dec, step, vocab, byte_decoder()


def read_lines(crops, model, batch=16):
    """Greedy TrOCR decoding of many lines at once, reusing past attention (KV cache).

    Returns (text, mean token probability) per crop. Same tokens as decoding each line
    alone without a cache: every line in a batch has the same encoder length (577), and
    finished lines simply keep emitting end tokens that are ignored.
    """
    enc, dec, step, vocab, to_byte = model
    out = []
    for i in range(0, len(crops), batch):
        chunk = crops[i:i + batch]
        pixels = np.stack([((cv2.cvtColor(cv2.resize(c, (384, 384), interpolation=cv2.INTER_CUBIC), cv2.COLOR_BGR2RGB)
                             .astype(np.float32) / 255 - .5) / .5).transpose(2, 0, 1) for c in chunk])
        hidden = enc.run(None, {"pixel_values": pixels})[0]
        n = len(chunk)
        names = [o.name for o in dec.get_outputs()]
        first = dict(zip(names, dec.run(None, {"input_ids": np.full((n, 1), 2, np.int64), "encoder_hidden_states": hidden})))
        # Encoder attention keys and values never change; decoder ones grow each step.
        cross = {k.replace("present", "past_key_values"): v for k, v in first.items() if ".encoder." in k}
        past = {k.replace("present", "past_key_values"): v for k, v in first.items() if ".decoder." in k}
        logits = first["logits"][:, -1]
        ids, probs, done = [[] for _ in range(n)], [[] for _ in range(n)], np.zeros(n, bool)
        step_names = [o.name for o in step.get_outputs()]
        for _ in range(48):
            p = np.exp(logits - logits.max(1, keepdims=True))
            p /= p.sum(1, keepdims=True)
            nxt = p.argmax(1)
            for j in np.flatnonzero(~done):
                probs[j].append(float(p[j, nxt[j]]))
                if nxt[j] == 2:
                    done[j] = True
                else:
                    ids[j].append(int(nxt[j]))
            if done.all():
                break
            nxt = np.where(done, 2, nxt)
            res = dict(zip(step_names, step.run(None, {"input_ids": nxt[:, None].astype(np.int64), **past, **cross})))
            past = {k.replace("present", "past_key_values"): v for k, v in res.items() if k != "logits"}
            logits = res["logits"][:, -1]
        for j in range(n):
            text = "".join(vocab.get(t, "") for t in ids[j] if t > 3)
            out.append((bytearray(to_byte.get(c, 32) for c in text).decode("utf8", "replace").strip(),
                        float(np.mean(probs[j]))))
    return out


def infer(session, pixels):
    data = pixels.transpose(2, 0, 1)[None].astype(np.float32)
    return session.run(None, {session.get_inputs()[0].name: data})[0][0]


def lines(image, detector):
    h, w = image.shape[:2]
    scale = min(1536 / max(h, w), 2)
    dw, dh = (max(32, round(d * scale / 32) * 32) for d in (w, h))
    pixels = cv2.resize(image, (dw, dh)).astype(np.float32) / 255
    prob = infer(detector, (pixels - [.485, .456, .406]) / [.229, .224, .225])[0]
    binary = np.uint8(prob > .30)
    contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    regions = []
    for c in sorted(contours, key=cv2.contourArea, reverse=True)[:240]:
        (x, y), (a, b), angle = cv2.minAreaRect(c)
        if min(a, b) < 3 or max(a, b) < 10:
            continue
        if b > a:
            a, b, angle = b, a, angle - 90
        angle = (angle + 90) % 180 - 90
        if abs(angle) > 38:
            continue
        mask = np.zeros(binary.shape, np.uint8)
        cv2.drawContours(mask, [c], 0, 1, -1)
        if cv2.mean(prob, mask=mask)[0] < .50:
            continue
        # Expand the text core to include ascenders, dots and descenders.
        pad = .76 * a * b / (a + b)
        width, height = a + 2 * pad, b + 2 * pad
        theta = np.deg2rad(angle)
        along = np.array([np.cos(theta), np.sin(theta)]) * width / 2
        down = np.array([-np.sin(theta), np.cos(theta)]) * height / 2
        center = np.array([x, y])
        src = np.float32([center-along-down, center+along-down, center-along+down])
        src *= np.float32([w / dw, h / dh])
        regions.append((x, y, height, width, src))
    # Compare baselines at the page centre. On a sloped line the midpoint
    # of a short final phrase can be level with the previous long line.
    slopes = [(src[1, 1] - src[0, 1]) / (src[1, 0] - src[0, 0])
              for _, _, height, width, src in regions if width > 5 * height]
    slope = float(np.median(slopes)) if slopes else 0.

    def baseline(region):
        return region[1] - slope * (region[0] - dw / 2)

    def overlaps(a, b):
        # Two separate text strips covering the same column are distinct
        # lines even if their centre heights are close. Allow padding overlap.
        return (a[3] + b[3]) / 2 - abs(a[0] - b[0]) > .4 * min(a[3], b[3])

    rows = []
    for region in sorted(regions, key=baseline):
        if (not rows or baseline(region) - baseline(rows[-1][0]) > .48 * max(region[2], rows[-1][0][2])
                or any(overlaps(region, previous) for previous in rows[-1])):
            rows.append([])
        rows[-1].append(region)
    for row in rows:
        yield sorted(row, key=lambda r: r[0])


def row_crop(image, row):
    # A bounding box around a long tilted line includes adjacent handwriting.
    # Sample along the detector's own baseline instead.
    if len(row) == 1:
        src = row[0][-1]
        along, down = src[1] - src[0], src[2] - src[0]
        width, height = round(float(np.linalg.norm(along))), round(float(np.linalg.norm(down)))
        if min(width, height) > 8 and abs(along[1]) > height * .25:
            matrix = cv2.getAffineTransform(src, np.float32([[0, 0], [width, 0], [0, height]]))
            return cv2.warpAffine(image, matrix, (width, height), borderMode=cv2.BORDER_REPLICATE)
    corners = np.array([p for *_, src in row for p in (src[0], src[1], src[2], src[1] + src[2] - src[0])])
    (x0, y0), (x1, y1) = np.maximum(corners.min(0).astype(int), 0), corners.max(0).astype(int)
    return image[y0:y1, x0:x1] if y1 - y0 > 8 and x1 - x0 > 8 else None


def _regions(image):
    if min(image.shape[:2]) < 64:
        raise ValueError("Use an upright photo showing the whole page.")
    rows = list(lines(image, models()[0]))
    if sum(map(len, rows)) > 120:
        raise ValueError("Too many regions. Crop to one page and try again.")
    return rows


def _mobile(image, rows):
    _, reader, chars = models()
    result = []
    for row in rows:
        words, scores = [], []
        for _, _, height, width, src in row:
            size = max(16, min(2048, round(48 * width / height)))
            matrix = cv2.getAffineTransform(src, np.float32([[0, 0], [size, 0], [0, 48]]))
            crop = cv2.warpAffine(image, matrix, (size, 48), borderMode=cv2.BORDER_REPLICATE)
            padded = np.zeros((48, max(320, size), 3), np.float32)
            padded[:, :size] = crop.astype(np.float32) / 127.5 - 1
            probs = infer(reader, padded)
            ids = probs.argmax(axis=1)
            keep = (ids != 0) & (ids != np.r_[-1, ids[:-1]])
            text = "".join(chars[i] for i in ids[keep]).strip()
            if text:
                words.append(text)
                scores.extend(probs[keep, ids[keep]].tolist())
        result.append(dict(text=" ".join(words), uncertain=bool(np.mean(scores) < .85)) if words else None)
    return result


def _full(image, rows, paired, mobile=None):
    # Detect first. A blank upload should never start the large optional model.
    if not rows:
        return [], "fast"
    model = trocr()
    if not model or paired:
        mobile = _mobile(image, rows) if mobile is None else mobile
    if not model:
        return [(line, None) for line in mobile if line], "fast"

    result = [[None, mobile[i] if paired else None] for i in range(len(rows))]
    crops, positions = [], []
    for i, row in enumerate(rows):
        crop = row_crop(image, row)
        if crop is not None:
            positions.append(i)
            crops.append(crop)
    if crops:
        for i, (text, confidence) in zip(positions, read_lines(crops, model), strict=True):
            if text:
                result[i][0] = dict(text=text, uncertain=bool(confidence < .80))
    return [(a, b) for a, b in result if a or b], "full"


def _unclear(image, rows, mobile):
    """Second look with the strong reader at the lines the quick reader was unsure of, and only those.

    On 19 real handwriting pages this took words read correctly from 55% to 62% and no page got worse. Enlarging or
    sharpening the same lines for the quick reader did not help (eval/e22_unclear.py). Two different readings are
    both returned, so the reviewer decides."""
    todo = [i for i, line in enumerate(mobile) if not line or line["uncertain"]]
    crops = [(i, crop) for i in todo if (crop := row_crop(image, rows[i])) is not None]
    model = trocr() if crops else None
    result = [(line, None) for line in mobile]
    if not model:
        return [r for r in result if r[0]], "fast"
    same = lambda a, b: re.sub(r"\W+", " ", a).casefold().strip() == re.sub(r"\W+", " ", b).casefold().strip()
    for (i, _), (text, confidence) in zip(crops, read_lines([c for _, c in crops], model), strict=True):
        quick = mobile[i]
        if not text:
            continue
        if quick and same(text, quick["text"]):
            result[i] = dict(quick, uncertain=False), None
        elif confidence >= .80 or not quick:
            result[i] = dict(text=text, uncertain=True), quick
        else:
            result[i] = quick, dict(text=text, uncertain=True)
    return [r for r in result if r[0]], "both"


BLURRED = .20      # focused photos score .45 or more; at .20 about half of the readable words are already lost


def blurred(image, degrees=0):
    """True if the writing itself is out of focus. Lines are compared at one height, so photo size does not matter."""
    image, scores = _rotate(image, degrees), []
    for *_, src in (region for row in lines(image, models()[0]) for region in row):
        width, height = np.linalg.norm(src[1] - src[0]), max(np.linalg.norm(src[2] - src[0]), 1)
        size = max(16, min(2048, round(48 * width / height)))
        crop = cv2.warpAffine(image, cv2.getAffineTransform(src, np.float32([[0, 0], [size, 0], [0, 48]])), (size, 48),
                              flags=cv2.INTER_AREA, borderMode=cv2.BORDER_REPLICATE)
        gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY).astype(np.float32)
        scores.append(cv2.Laplacian(gray, cv2.CV_32F).std() / max(gray.std(), 1))
    return bool(scores) and float(np.median(scores)) < BLURRED


def read_page(image, *, paired=False):
    """Return aligned (primary, optional second opinion) rows from the same regions."""
    return _full(image, _regions(image), paired)[0]


def _rotate(image, degrees):
    return np.ascontiguousarray(np.rot90(image, -(degrees // 90))) if degrees else image


def _quality(mobile):
    # English letter count discounts fragments and low-confidence upside-down noise.
    # No paper, assigned wording or centre information enters orientation selection.
    return sum(sum(c.isascii() and c.isalpha() for c in line["text"])
               * (1 if line["uncertain"] else 2) for line in mobile if line)


def read_oriented(image, *, mode="fast", rotation=-1, paired=False):
    """Return aligned lines, clockwise correction and actual reader. -1 means auto."""
    if mode not in ("fast", "full", "unclear", "best") or rotation not in (-1, 0, 90, 180, 270):
        raise ValueError("Choose a valid reader and page rotation.")
    best = None
    for angle in ([rotation] if rotation != -1 else [0, 270, 90, 180]):
        page = _rotate(image, angle)
        rows = _regions(page)
        mobile = _mobile(page, rows)
        score = _quality(mobile)
        if best is None or score > best[0]:
            best = score, angle, rows, mobile
        # Skip extra attempts for legible pages. A sideways page can still
        # have a few small horizontal fragments, so don't stop at one word.
        if score >= 40 and any(line and not line["uncertain"] for line in mobile):
            break
    _, angle, rows, mobile = best
    if mode == "full":
        result, reader = _full(_rotate(image, angle), rows, paired, mobile)
    elif mode == "best":
        from decode import vision      # separate module: it runs another program and is rarely needed
        result, reader = [(line, None) for line in vision.read(_rotate(image, angle))] if rows else [], "best"
    elif mode == "unclear":
        result, reader = _unclear(_rotate(image, angle), rows, mobile)
    else:
        result, reader = [(line, None) for line in mobile if line], "fast"
    return result, angle, reader


def transcribe(image):
    return [primary for primary, _ in read_page(image) if primary]
