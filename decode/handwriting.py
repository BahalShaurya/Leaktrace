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


def transcribe(image):
    if min(image.shape[:2]) < 64:
        raise ValueError("Use an upright photo showing the whole page.")
    detector, reader, chars = models()
    result = []
    count = 0
    for row in lines(image, detector):
        words, scores = [], []
        for _, _, height, width, src in row:
            count += 1
            if count > 120:
                raise ValueError("Too many regions. Crop to one page and try again.")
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
            result.append(dict(text=" ".join(words), uncertain=bool(np.mean(scores) < .85)))
    return result
