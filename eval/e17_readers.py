"""E17 · Compare free local handwriting readers on the E16 real-handwriting benchmark.

Readers: mobile (current PP-OCRv5 mobile), server (PP-OCRv5 server recognizer,
same detector and dictionary), trocr (Microsoft TrOCR base handwritten,
fp32 ONNX, whole detected lines, through the app's decode.handwriting.transcribe, batched with a KV cache;
the int8 export hallucinated). All run offline with ONNX Runtime.

Usage: python -m eval.e17_readers <gnhk folder> <candidates folder> [pages] [--only trocr,server]
--only appends to outputs/e17/rows.jsonl and merges summary.json.
"""
import glob
import json
import random
import sys
import time
from pathlib import Path

import cv2
import numpy as np

import decode.handwriting as hw
from common.classroom import CENTRES, questions, trace
from eval.e16_real_handwriting import compose, edits, labels, norm, word_bank


def session(path):
    import onnxruntime as ort
    options = ort.SessionOptions()
    options.intra_op_num_threads = 3
    options.log_severity_level = 3
    return ort.InferenceSession(str(path), options, providers=["CPUExecutionProvider"])


def readers(candidates):
    detector, mobile, chars = hw.models()
    server = session(candidates / "ppocrv5_server" / "inference.onnx")

    def with_rec(rec):
        def run(image):
            original = hw.models, hw.trocr
            hw.models, hw.trocr = (lambda: (detector, rec, chars)), (lambda: None)  # segment reader, no TrOCR
            try:
                return hw.transcribe(image)
            finally:
                hw.models, hw.trocr = original
        return run
    if not hw.trocr():
        raise SystemExit("Install TrOCR first: python scripts/get_handwriting_model.py")
    return dict(mobile=with_rec(mobile), server=with_rec(server), trocr=hw.transcribe)  # app path: batched, KV cache


def reading(name, read, folder, pages, out):
    rows = []
    for jpg in sorted(glob.glob(str(folder / "test" / "*.jpg")))[:pages]:
        image = cv2.imread(jpg)
        truth = norm(" ".join(w["text"] for w in labels(jpg[:-4] + ".json")))
        start = time.perf_counter()
        try:
            got, error = norm(" ".join(x["text"] for x in read(image))), None
        except ValueError as exc:
            got, error = "", str(exc)
        seconds = time.perf_counter() - start
        bag = {}
        for w in got.split():
            bag[w] = bag.get(w, 0) + 1
        found = 0
        for w in truth.split():
            if bag.get(w):
                bag[w] -= 1
                found += 1
        row = dict(reader=name, page=Path(jpg).name, words=len(truth.split()), error=error, seconds=round(seconds, 2),
                   cer=round(edits(got, truth) / max(1, len(truth)), 4), found=found)
        rows.append(row)
        print(json.dumps(row), file=out, flush=True)
    ok = [r for r in rows if not r["error"]]
    return dict(pages=len(rows), refused=len(rows) - len(ok),
                mean_cer=round(float(np.mean([r["cer"] for r in ok])), 3),
                median_cer=round(float(np.median([r["cer"] for r in ok])), 3),
                word_recall=round(sum(r["found"] for r in ok) / max(1, sum(r["words"] for r in ok)), 3),
                seconds_per_page=round(float(np.mean([r["seconds"] for r in rows])), 1))


def tracing(name, read, bank, font, out, seeds=3):
    rows, cache = [], {}
    for seed in range(seeds):
        for centre in CENTRES:
            image, _ = compose(questions(centre), bank, font, random.Random(f"{seed}-{centre}"), cache)
            got = " ".join(x["text"] for x in read(image))
            truth = norm(" ".join(questions(centre)))
            result = trace(got)
            row = dict(reader=name, seed=seed, expected=centre, centre=result["centre"], observed=result["observed"],
                       wer=round(edits(norm(got).split(), truth.split()) / len(truth.split()), 3))
            rows.append(row)
            print(json.dumps(row), file=out, flush=True)
    return dict(pages=len(rows), correct=sum(r["centre"] == r["expected"] for r in rows),
                wrong=sum(bool(r["centre"]) and r["centre"] != r["expected"] for r in rows),
                withheld=sum(r["centre"] is None for r in rows),
                mean_observed=round(float(np.mean([r["observed"] for r in rows])), 1),
                mean_wer=round(float(np.mean([r["wer"] for r in rows])), 3))


if __name__ == "__main__":
    args = sys.argv[1:]
    only = args[args.index("--only") + 1].split(",") if "--only" in args else None
    if only:
        del args[args.index("--only"):args.index("--only") + 2]
    folder, candidates = Path(args[0]), Path(args[1])
    pages = int(args[2]) if len(args) > 2 else 50
    dest = Path("outputs/e17")
    dest.mkdir(parents=True, exist_ok=True)
    bank = word_bank(folder)
    summary = json.loads((dest / "summary.json").read_text()) if only and (dest / "summary.json").exists() else {}
    with open(dest / "rows.jsonl", "a" if only else "w", encoding="utf8") as out:
        for name, read in readers(candidates).items():
            if only and name not in only:
                continue
            summary[name] = dict(reading=reading(name, read, folder, pages, out),
                                 tracing=tracing(name, read, bank, "C:/Windows/Fonts/Inkfree.ttf", out))
            print(name, summary[name], flush=True)
            (dest / "summary.json").write_text(json.dumps(summary, indent=2))
