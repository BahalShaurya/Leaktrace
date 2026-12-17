"""Seeded wording trials on automatic papers and longer synthetic codes."""
import json
from collections import Counter
from pathlib import Path

from api.layers import draft, wording_evidence
from common.wording import Plan, code, preflight, score_text
from embed.layered import inspect_paper

IDS = [f"C{i}" for i in range(8)]


def run(name):
    source = json.loads(Path(f"data/mock_papers/{name}.json").read_text(encoding="utf8"))
    paper = draft(source, True, len(IDS), .0005)
    plan, _ = inspect_paper(paper, len(IDS))
    print(name, sum(bool(a) for a in paper["alternatives"]), "questions", len(plan.indices), "choices")
    for trial in range(100):
        key = f"mock/{trial}".encode()
        preflight(plan, key, IDS)
        copies = [plan.apply(paper, code(key, c, plan.indices))["questions"] for c in (*IDS[:3], "other")]
        for label, pattern in (("clean", [0]), ("unissued", [3]), ("half", [0, 1]),
                               ("uneven", [0, 0, 0, 1]), ("sparse", [0] * 9 + [1]), ("thirds", [0, 1, 2])):
            qs = [copies[pattern[i % len(pattern)]][i] for i in range(len(source["questions"]))]
            observed, verdict = wording_evidence(plan, [" ".join(qs)], key, IDS, .0005)
            if label == "clean":
                assert observed == code(key, IDS[0], plan.indices)
            yield dict(paper=name, trial=trial, scenario=label, lead=verdict.get("best_centre"),
                       target=IDS[0] if label == "clean" else None, mixture=verdict.get("mixture"),
                       ambiguous=bool(verdict.get("ambiguous")))


def long_codes():
    plan = Plan([], [], list(range(120)), {})
    for trial in range(100):
        key = f"long/{trial}".encode()
        patterns = [code(key, c, plan.indices) for c in IDS]
        bits = [patterns[i % 3][i] for i in plan.indices]
        r = score_text(plan, bits, key, IDS)
        yield dict(paper="synthetic", trial=trial, scenario="thirds", lead=r.get("best_centre"),
                   target=None, mixture=r.get("mixture"), ambiguous=bool(r.get("ambiguous")))


if __name__ == "__main__":
    dest = Path("outputs/e13")
    dest.mkdir(parents=True, exist_ok=True)
    totals = Counter()
    with (dest / "trials.jsonl").open("w") as stream:
        for rows in (run("english"), run("hindi"), long_codes()):
            for row in rows:
                print(json.dumps(row), file=stream)
                status = ("mixture" if row["mixture"] else "conflict" if row["ambiguous"] else
                          "no lead" if not row["lead"] else "correct" if row["target"] == row["lead"]
                          else "single lead on mixed or unissued")
                totals["initial" if row["trial"] < 50 else "held-out", row["paper"], row["scenario"], status] += 1
    for item, count in sorted(totals.items()):
        print(*item, count)
