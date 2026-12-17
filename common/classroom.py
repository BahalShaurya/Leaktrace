"""Fixed public exercise. The detector has no access to the draw or any real cases."""
from functools import lru_cache
from common.wording import code, compile_plan, score_text

CENTRES = tuple(f"Centre {i:02d}" for i in range(1, 11))
KEY = b"LeakTrace public classroom v1"
# Two independently interchangeable instructions per item. No dependence on
# punctuation, numbering, text layout, filenames or visible centre labels.
ITEMS = [
    ("two sources of clean energy", "one benefit of each"),
    ("two parts of a plant", "one function of each"),
    ("two planets near the Sun", "one fact about each"),
    ("two natural sources of water", "one use of each"),
    ("two metals used in buildings", "one property of each"),
    ("two organs in the human body", "one job of each"),
    ("two common forms of transport", "one advantage of each"),
    ("two animals that live in deserts", "one adaptation of each"),
    ("two crops grown in India", "one use for each crop"),
    ("two ways to reduce waste", "one example of each"),
]


@lru_cache(maxsize=1)
def exercise():
    paper = dict(title="Science and everyday life", subtitle="Classroom exercise",
                 instructions=[], lang="en", questions=[], alternatives=[],
                 grammar_version=1, extra_readings=[])
    for subject, detail in ITEMS:
        versions = [f"{verb} {subject} and {second} {detail}."
                    for second in ("give", "state") for verb in ("Name", "List")]
        paper["questions"].append(versions[0])
        paper["alternatives"].append(versions[1])
        paper["extra_readings"].append(versions[2:])
    return paper, compile_plan(paper, len(CENTRES))


def questions(centre):
    paper, plan = exercise()
    return plan.apply(paper, code(KEY, centre, plan.indices))["questions"]


def trace(text):
    _, plan = exercise()
    bits, conflicts = plan.observe_many([text])
    verdict = score_text(plan, bits, KEY, CENTRES)
    ok = verdict["accept"] and not conflicts and verdict["matches"] == verdict["observed"]
    return dict(centre=verdict["best_centre"] if ok else None,
                observed=verdict["observed"], available=len(bits), conflicts=conflicts,
                reason=None if ok else ("Check the transcript for conflicting versions."
                                          if conflicts else verdict.get("reason", "Check the wording.")))
