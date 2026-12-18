"""E16 · Real human handwriting from GNHK (CC BY 4.0, Lee, Chung and Lee, ICDAR 2021).

A) Reading: run the local reader on real camera photos and score it against
   GNHK's own transcripts (page CER, word recall, isolated-word accuracy).
B) Tracing: rebuild each classroom quiz from real handwritten word crops cut
   out of those photos, photograph-simulate it, read it and trace it.
   Words that never occur in GNHK are drawn with a handwriting font and counted.

Usage: python -m eval.e16_real_handwriting <gnhk folder with test/ and train/> [font]
Download GNHK yourself; it is not redistributed with LeakTrace.
"""
import glob
import json
import random
import re
import sys
from collections import defaultdict
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from common.classroom import CENTRES, questions, trace
from decode.handwriting import infer, models, read_lines, transcribe, trocr


def norm(text):
    return " ".join(re.sub(r"[^a-z0-9 ]+", " ", text.lower()).split())


def edits(a, b):
    """Levenshtein distance, two-row DP."""
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        cur = [i]
        for j, y in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (x != y)))
        prev = cur
    return prev[-1]


def labels(path):
    words = [w for w in json.load(open(path, encoding="utf8")) if w.get("type") == "H" and not w["text"].startswith("%")]
    for w in words:
        p = w["polygon"]
        w["box"] = (min(p["x0"], p["x3"]), min(p["y0"], p["y1"]), max(p["x1"], p["x2"]), max(p["y2"], p["y3"]))
    return sorted(words, key=lambda w: (w["line_idx"], w["box"][0]))


def read_word(crop):
    """Recognizer only, same preprocessing as decode.handwriting.transcribe."""
    _, reader, chars = models()
    h, w = crop.shape[:2]
    size = max(16, min(2048, round(48 * w / max(h, 1))))
    padded = np.zeros((48, max(320, size), 3), np.float32)
    padded[:, :size] = cv2.resize(crop, (size, 48)).astype(np.float32) / 127.5 - 1
    probs = infer(reader, padded)
    ids = probs.argmax(axis=1)
    keep = (ids != 0) & (ids != np.r_[-1, ids[:-1]])
    return "".join(chars[i] for i in ids[keep]).strip()


WORD_SAMPLE = 16  # isolated-word check: first words of each page, one TrOCR batch (all crops take ~100 s a page)


def part_a(folder, out):
    rows = []
    for jpg in sorted(glob.glob(str(folder / "test" / "*.jpg"))):
        image = cv2.imread(jpg)
        words = labels(jpg[:-4] + ".json")
        truth = norm(" ".join(w["text"] for w in words))
        crops = [(w["text"], image[max(0, w["box"][1]):w["box"][3], max(0, w["box"][0]):w["box"][2]]) for w in words]
        crops = [(t, c) for t, c in crops if c.size and norm(t)][:WORD_SAMPLE]
        # Same reader as the page path: TrOCR when installed (one batch per page), else PP-OCRv5 mobile.
        read = [t for t, _ in read_lines([c for _, c in crops], trocr())] if trocr() and crops else [read_word(c) for _, c in crops]
        crop_ok = sum(norm(got) == norm(t) for (t, _), got in zip(crops, read))
        crop_n = len(crops)
        try:
            got = norm(" ".join(line["text"] for line in transcribe(image)))
            error = None
        except ValueError as exc:
            got, error = "", str(exc)
        bag = defaultdict(int)
        for w in got.split():
            bag[w] += 1
        found = 0
        for w in truth.split():
            if bag[w]:
                bag[w] -= 1
                found += 1
        row = dict(page=Path(jpg).name, words=len(truth.split()), error=error,
                   cer=round(edits(got, truth) / max(1, len(truth)), 4),
                   word_recall=round(found / max(1, len(truth.split())), 4),
                   crop_correct=crop_ok, crop_total=crop_n)
        rows.append(row)
        print(json.dumps(row), file=out, flush=True)
    ok = [r for r in rows if not r["error"]]
    total = sum(r["words"] for r in ok)
    return dict(
        pages=len(rows), refused=len(rows) - len(ok),
        mean_cer=round(float(np.mean([r["cer"] for r in ok])), 3),
        median_cer=round(float(np.median([r["cer"] for r in ok])), 3),
        word_recall=round(sum(r["word_recall"] * r["words"] for r in ok) / max(1, total), 3),
        isolated_word_accuracy=round(sum(r["crop_correct"] for r in rows) / max(1, sum(r["crop_total"] for r in rows)), 3))


def word_bank(folder):
    bank = defaultdict(list)
    for jpg in glob.glob(str(folder / "*" / "*.jpg")):
        for w in labels(jpg[:-4] + ".json"):
            x0, y0, x1, y1 = w["box"]
            if re.fullmatch(r"[A-Za-z]+", w["text"]) and x1 - x0 > 4 and y1 - y0 > 4 and min(x0, y0) >= 0:
                bank[w["text"].lower()].append((jpg, w["box"]))
    return bank


def ink(crop):
    """Keep the real strokes, whiten the paper so crops from different photos sit on one page."""
    g = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY).astype(np.float32)
    paper, dark = np.percentile(g, 60), np.percentile(g, 1)
    return np.uint8(255 * np.clip((g - dark) / max(.7 * (paper - dark), 1), 0, 1))


def compose(lines, bank, font, rng, cache):
    page = np.full((3400, 2400), 255, np.uint8)
    y, faked = 90, 0
    for line in lines:
        x = 70
        for word in line.split():
            key = re.sub(r"[^a-z]", "", word.lower())
            if bank.get(key):
                jpg, (x0, y0, x1, y1) = rng.choice(bank[key])
                if jpg not in cache:
                    cache[jpg] = cv2.imread(jpg)
                pad = (y1 - y0) // 8  # GNHK boxes are tight; slanted strokes spill over
                piece = ink(cache[jpg][max(0, y0 - pad):y1 + pad, max(0, x0 - pad):x1 + pad])
            else:  # word absent from GNHK
                faked += 1
                face = ImageFont.truetype(font, 56)
                img = Image.new("L", (int(face.getlength(word)) + 20, 90), 255)
                ImageDraw.Draw(img).text((10, 10), word, font=face, fill=30)
                piece = np.array(img)
            h = rng.randint(66, 78)
            piece = cv2.resize(piece, (max(8, round(piece.shape[1] * h / piece.shape[0])), h))
            if x + piece.shape[1] > page.shape[1] - 60:
                x, y = 110, y + 105
            page[y:y + h, x:x + piece.shape[1]] = np.minimum(page[y:y + h, x:x + piece.shape[1]], piece)
            x += piece.shape[1] + rng.randint(24, 40)
        y += 150
    img = cv2.cvtColor(page[:y + 40], cv2.COLOR_GRAY2BGR)
    m = cv2.getRotationMatrix2D((img.shape[1] / 2, img.shape[0] / 2), rng.uniform(-2.5, 2.5), 1)
    img = cv2.warpAffine(img, m, img.shape[1::-1], borderMode=cv2.BORDER_REPLICATE)
    img = cv2.GaussianBlur(img, (3, 3), 0)
    return cv2.imdecode(cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 80])[1], 1), faked


def part_b(folder, font, out, seeds=3, sample_dir=None):
    bank, cache, rows = word_bank(folder), {}, []
    for seed in range(seeds):
        for centre in CENTRES:
            rng = random.Random(f"{seed}-{centre}")
            lines = questions(centre)
            image, faked = compose(lines, bank, font, rng, cache)
            if sample_dir and seed == 0 and centre in CENTRES[:2]:
                cv2.imwrite(str(sample_dir / f"e16_{centre.replace(' ', '_')}.jpg"), image)
            got = " ".join(line["text"] for line in transcribe(image))
            truth = norm(" ".join(lines))
            result = trace(got)
            row = dict(seed=seed, expected=centre, centre=result["centre"], observed=result["observed"],
                       available=result["available"], font_words=faked,
                       wer=round(edits(norm(got).split(), truth.split()) / len(truth.split()), 3), reason=result["reason"],
                       text=got)
            rows.append(row)
            print(json.dumps(row), file=out, flush=True)
    return dict(pages=len(rows), correct=sum(r["centre"] == r["expected"] for r in rows),
                wrong=sum(bool(r["centre"]) and r["centre"] != r["expected"] for r in rows),
                withheld=sum(r["centre"] is None for r in rows),
                mean_wer=round(float(np.mean([r["wer"] for r in rows])), 3),
                font_words_per_page=round(float(np.mean([r["font_words"] for r in rows])), 1))


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    args = [x for x in sys.argv[1:] if not x.startswith("--")]
    font = args[1] if len(args) > 1 else "C:/Windows/Fonts/Inkfree.ttf"
    dest = Path("outputs/e16")
    dest.mkdir(parents=True, exist_ok=True)
    if "--tracing-only" in sys.argv:  # reuse an earlier reading run
        a = json.loads((dest / "summary.json").read_text())["reading"]
    else:
        with open(dest / "reading.jsonl", "w", encoding="utf8") as out:
            a = part_a(folder, out)
        (dest / "summary.json").write_text(json.dumps(dict(reading=a), indent=2))
    print("A reading", a, flush=True)
    with open(dest / "tracing.jsonl", "w", encoding="utf8") as out:
        b = part_b(folder, font, out, sample_dir=dest)
    print("B tracing", b, flush=True)
    (dest / "summary.json").write_text(json.dumps(dict(reading=a, tracing=b), indent=2))
