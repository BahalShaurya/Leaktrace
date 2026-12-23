"""Score the E24 processor-only readings: words right and seconds per photo, then tracing on the E20 quiz pages.

    python -m eval.e24_score      reads outputs/e24/cpu_*.json, saved by eval/e24_cpu_kaggle.py on Kaggle
"""
import json
from pathlib import Path
import statistics as st

from common.classroom import CENTRES, exercise, trace
from decode.guided import PaperGuide
from eval.e16_real_handwriting import edits, norm
from eval.e20_guided import cases

if __name__ == "__main__":
    rows = [r for f in sorted(Path("outputs/e24").glob("cpu_*.json")) for r in json.loads(f.read_text("utf8"))]
    for side in (1024, 1280, 1800):
        p = [r for r in rows if "n" in r and r["side"] == side]
        print(f"{len(p)} photos at {side} px: words right {100 * sum(r['right'] for r in p) / sum(r['n'] for r in p):.1f}%, median {st.median(r['s'] for r in p):.0f} s")
    plan, want, right, wrong = PaperGuide(*exercise()).plan, list(cases()), 0, 0
    for r in sorted((r for r in rows if "n" not in r), key=lambda r: r["page"]):
        case, qs = want[int(r["page"][5:7])]; truth = " ".join(qs); words = norm(truth).split()
        seen, real, got = plan.observe(r["text"]), plan.observe(truth), trace(r["text"])["centre"]
        right += got == case; wrong += got is not None and got != case
        print(case, "->", got, f"| word error {edits(words, norm(r['text']).split()) / len(words):.3f}, choices read {sum(x is not None for x in seen)},",
              f"wrong {sum(x is not None and x != y for x, y in zip(seen, real))}, {r['s']:.0f} s")
    print(f"{right} of {len(CENTRES)} copies traced, {wrong} wrong centres")
    assert not wrong
