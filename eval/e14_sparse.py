"""Compare sparse replacements to the exact wording actually visible to a reader."""
from collections import Counter
from pathlib import Path
import json
import random

from api.layers import draft, wording_evidence
from common.wording import code, compile_plan


def trials(language):
    source = json.loads(Path(f"data/mock_papers/{language}.json").read_text(encoding="utf8"))
    ids = [f"C{i}" for i in range(8)]
    paper = draft(source, True, len(ids), .0005)
    plan = compile_plan(paper, len(ids))
    for seed in range(50, 150):
        rng = random.Random(seed)
        key = f"mock/{seed}".encode()
        a, b, c = [plan.apply(paper, code(key, cid, plan.indices))["questions"] for cid in ids[:3]]
        different = [i for i in range(len(a)) if a[i] != b[i]]
        swap = rng.choice(different)
        for label, indices in [("clean", []), ("one_visible", [swap]), ("one_random", [rng.randrange(40)]),
                               ("tenth", [9, 19, 29, 39]), ("quarter", list(range(3, 40, 4))),
                               ("random_four", rng.sample(range(40), 4)), ("duplicate", []),
                               ("thirds", []), ("missing", [])]:
            questions = a.copy()
            for i in indices:
                questions[i] = b[i]
            if label == "duplicate":
                questions.append(b[swap])
            if label == "thirds":
                questions = [[a, b, c][i % 3][i] for i in range(40)]
            if label == "missing":
                questions.pop(swap)
            changed = questions != a and label != "missing"
            _, result = wording_evidence(plan, [" ".join(questions)], key, ids, .0005)
            yield dict(paper=language, seed=seed, scenario=label, changed=changed,
                       lead=result.get("best_centre"), mixture=bool(result.get("mixture")),
                       review=result.get("review"), contradictions=result["contradictions"])


if __name__ == "__main__":
    path = Path("outputs/e14")
    path.mkdir(parents=True, exist_ok=True)
    counts = Counter()
    with (path / "trials.jsonl").open("w") as log:
        for language in ("english", "hindi"):
            for row in trials(language):
                print(json.dumps(row), file=log)
                counts["repeat" if row["seed"] < 100 else "fresh", row["scenario"],
                       row["changed"], row["lead"]] += 1
    for label, count in counts.items():
        print(*label, count)
