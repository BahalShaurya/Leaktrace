"""Compare unassisted and guided OCR on the SAME synthetic GNHK word collages.

From project root, run python -m eval.e20_guided ../datasets/gnhk C:/Windows/Fonts/Inkfree.ttf
Pass --replay to score the saved model readings without rerunning either model.
"""
import argparse
import json
from pathlib import Path
import random

from common.classroom import CENTRES, exercise, questions, trace
from decode.guided import PaperGuide
from decode.handwriting import read_page, trocr
from eval.e16_real_handwriting import compose, edits, norm, word_bank
from eval.e19_handwriting_check import samples

ROOT = Path("outputs/e20")


class CropCache(dict):
    def __setitem__(self, key, value):
        if len(self) >= 14:
            self.pop(next(iter(self)))
        super().__setitem__(key, value)


def cases():
    for c in CENTRES:
        yield c, questions(c)
    yield "original", exercise()[0]["questions"]
    yield "mixed", questions(CENTRES[0])[:5] + questions(CENTRES[1])[5:]


def measure(rows, qs, guide):
    result = guide.review(rows)
    truth = " ".join(qs)
    words = norm(truth).split()
    target = guide.plan.observe(truth)
    metrics = {}
    for field in ("raw_lines", "lines"):
        text = "\n".join(row["text"] for row in result[field])
        obs = guide.plan.observe(text)
        metrics[field] = dict(wer=round(edits(words, norm(text).split()) / len(words), 4) if words else None,
                              wrong=sum(x is not None and x != y for x, y in zip(obs, target)),
                              **trace(text))
        if field == "raw_lines":
            before = obs
        else:
            assert all(x is None or x == y for x, y in zip(before, obs))
    return metrics


def run(args):
    ROOT.mkdir(exist_ok=True, parents=True)
    if not args.replay:
        assert trocr() is not None
        bank, cache = word_bank(Path(args.dataset)), CropCache()
    guide = PaperGuide(*exercise())
    report = []
    for i, (case, qs) in enumerate(cases()):
        path = ROOT / f"{i}.json"
        if args.replay:
            rows = json.loads(path.read_text(encoding="utf8"))
        else:
            image, count = compose(qs, bank, args.font, random.Random(f"e20-fresh-{i}"), cache)
            print(count, "font substitutions")
            rows = read_page(image, paired=True)
            path.write_text(json.dumps(rows), encoding="utf8")
        metrics = measure(rows, qs, guide)
        report.append(dict(case=case, **metrics))
        print(case, *(str((v["wer"], v["observed"], v["wrong"], v["centre"])) for v in metrics.values()))
    (ROOT / "collages.json").write_text(json.dumps(report, indent=2), encoding="utf8")


def fonts(paths):
    """Repeat E19, checking both the installed model and the mobile-only path."""
    ROOT.mkdir(exist_ok=True, parents=True)
    assert trocr() is not None
    guide = PaperGuide(*exercise())
    report = []
    for kind, i, font, image, qs, expected in samples(paths):
        rows = read_page(image, paired=True)
        numbered = [f"{n}. {q}" for n, q in enumerate(qs, 1)]
        for engine, readings in (("trocr", rows), ("mobile", [(b, None) for _, b in rows if b])):
            metrics = measure(readings, numbered, guide)
            report.append(dict(case=kind, index=i, font=font, expected=expected, engine=engine, **metrics))
            print(kind, i, engine, expected, *(v["centre"] for v in metrics.values()), flush=True)
    (ROOT / "fonts.json").write_text(json.dumps(report, indent=2), encoding="utf8")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("dataset", nargs="?")
    p.add_argument("font", nargs="?")
    p.add_argument("--replay", action="store_true")
    p.add_argument("--fonts", nargs="+", type=Path)
    opts = p.parse_args()
    if opts.fonts:
        fonts(opts.fonts)
    elif not opts.replay and not (opts.dataset and opts.font):
        p.error("Provide the GNHK folder and the handwriting font or use --replay.")
    else:
        run(opts)
