"""Local English page OCR. No case, candidate list or expected answers enter this module."""
from functools import lru_cache
import hashlib
import json
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1] / "models" / "handwriting"
HASHES = {
    "det.onnx": "6bdf743af375b13fbbeeb47a91a40063af5bfb7a7f197f6df8cb990dc827e5d6",
    "rec.onnx": "1205c2e14cc3ecaf7a57fe14736521ded32489603c40d98e36fe4212a70d8be5",
    "rec.dict.json": "02c0a0121c577dfa211f11de21084e3abd23478a77ea4fbdf71ee7a3e990a717",
}


# Optional stronger line reader: Microsoft TrOCR base handwritten (MIT), fp32 ONNX export
# by Xenova at revision e301d1c4. 1.3 GB, fetched by scripts/get_handwriting_model.py, not in git.
# The int8 export of the same model invents text on real photos; do not swap it in.
TROCR = ROOT / "trocr"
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
    # Group short segments of the same line before sorting left to right.
    rows = []
    for region in sorted(regions, key=lambda r: r[1]):
        if not rows or region[1] - rows[-1][0][1] > .48 * max(region[2], rows[-1][0][2]):
            rows.append([])
        rows[-1].append(region)
    for row in rows:
        yield sorted(row, key=lambda r: r[0])


def row_crop(image, row):
    corners = np.array([p for *_, src in row for p in (src[0], src[1], src[2], src[1] + src[2] - src[0])])
    (x0, y0), (x1, y1) = np.maximum(corners.min(0).astype(int), 0), corners.max(0).astype(int)
    return image[y0:y1, x0:x1] if y1 - y0 > 8 and x1 - x0 > 8 else None


def read_page(image, *, paired=False):
    """Return aligned (primary, optional second opinion) rows from the same regions."""
    if min(image.shape[:2]) < 64:
        raise ValueError("Use an upright photo showing the whole page.")
    detector, reader, chars = models()
    line_model = trocr()
    result, crops, positions = [], [], []
    count = 0
    for row in lines(image, detector):
        count += len(row)
        if count > 120:
            raise ValueError("Too many regions. Crop to one page and try again.")
        if line_model:
            crop = row_crop(image, row)
            if crop is not None:
                positions.append(len(result))
                crops.append(crop)
        result.append([None, None])
        if line_model and not paired:
            continue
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
        if words:
            result[-1][int(bool(line_model))] = dict(text=" ".join(words), uncertain=bool(np.mean(scores) < .85))
    if crops:
        for i, (text, confidence) in zip(positions, read_lines(crops, line_model), strict=True):
            if text:
                result[i][0] = dict(text=text, uncertain=bool(confidence < .80))
    return [(primary, second) for primary, second in result if primary or second]


def transcribe(image):
    return [primary for primary, _ in read_page(image) if primary]
