"""Paired, local regression test for handwriting OCR and downstream attribution.

Run python -m eval.e19_handwriting_check <Inkfree.ttf> <segoesc.ttf>.
Uses generated exam text only. Never reads user photos or modifies thresholds.
"""
import argparse
from collections import Counter
from contextlib import nullcontext
import json
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

import cv2
import numpy as np

from common.classroom import CENTRES, KEY, exercise, questions, trace
from common.wording import code
from decode import handwriting as hw
from eval import e15_handwriting as generator
from eval.e16_real_handwriting import edits, norm


def samples(fonts):
    for i, centre in enumerate(CENTRES):
        font = fonts[i % len(fonts)]
        clean = generator.simulate(centre, font, i + 101)
        yield "clear", i, font.name, clean, questions(centre), centre
        small = cv2.resize(clean, (840, 750), interpolation=cv2.INTER_AREA)
        soft = cv2.GaussianBlur(small, (0, 0), .95)
        jpeg = cv2.imencode(".jpg", soft, [cv2.IMWRITE_JPEG_QUALITY, 48])[1]
        yield "soft", i, font.name, cv2.imdecode(jpeg, 1), questions(centre), centre

    paper, _ = exercise()
    a, b = questions(CENTRES[0]), questions(CENTRES[1])
    for kind, qs in [
        ("unissued", paper["questions"]),
        ("mixed", a[:5] + b[5:]),
        ("unrelated", [f"Write a sentence about {topic} in your notebook." for topic in
                       "spring autumn winter summer rain snow sunlight clouds plants hills".split()]),
    ]:
        with patch.object(generator, "questions", return_value=qs):
            page = generator.simulate(None, fonts[0], 202)
        yield kind, 0, fonts[0].name, page, qs, None
    yield "blank", 0, None, np.full((750, 840, 3), 255, np.uint8), [], None


def measure(kind, index, font, image, qs, target, engine):
    start = perf_counter()
    # Bypass only the optional line model for a paired fallback comparison.
    with (patch.object(hw, "trocr", return_value=None) if engine == "mobile" else nullcontext()):
        lines = hw.transcribe(image)
    elapsed = perf_counter() - start
    got = " ".join(line["text"] for line in lines)
    reference = " ".join(f"{i}. {q}" for i, q in enumerate(qs, 1))
    words, expected = norm(got).split(), norm(reference).split()
    verdict = trace(got)
    _, plan = exercise()
    bits = plan.observe(got)
    result = dict(engine=engine, scenario=kind, index=index, font=font,
                  expected=target, lead=verdict["centre"], observed=verdict["observed"],
                  detected_lines=len(lines), uncertain=sum(x["uncertain"] for x in lines),
                  seconds=round(elapsed, 3), words=len(expected), word_edits=edits(expected, words),
                  words_found=sum((Counter(words) & Counter(expected)).values()))
    if target:
        assert trace(reference)["centre"] == target
        truth = code(KEY, target, plan.indices)
        for side, name in ((0, "opening"), (1, "middle")):
            comparison = list(zip(bits[side::2], truth[side::2]))
            result[name + "_correct"] = sum(a == b for a, b in comparison)
            result[name + "_wrong"] = sum(a is not None and a != b for a, b in comparison)
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("fonts", type=Path, nargs="+")
    parser.add_argument("--output", type=Path, default=Path("outputs/e19"))
    args = parser.parse_args()
    args.output.mkdir(exist_ok=True, parents=True)
    start = perf_counter()
    if hw.trocr() is None:
        raise RuntimeError("TrOCR files are missing. This test requires both readers.")
    hw.models()
    print(f"Verified and loaded both models in {perf_counter()-start:.1f}s", flush=True)
    with (args.output / "trials.jsonl").open("w", encoding="utf8") as out:
        for sample in samples(args.fonts):
            for engine in ("trocr", "mobile"):
                row = measure(*sample, engine)
                print(json.dumps(row), file=out, flush=True)
                print(engine, *sample[:3], row["observed"], row["lead"], row["seconds"], flush=True)


if __name__ == "__main__":
    main()
