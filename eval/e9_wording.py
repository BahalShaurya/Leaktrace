"""Deterministic transcript simulation. Run python -m eval.e9_wording."""
import json
import random
import re
from collections import Counter, defaultdict
from pathlib import Path

from common.config import SEED
from common.wording import code, compile_plan, preflight, score_text


def experiment(n_centres=200, trials=100, seed=SEED):
    paper = json.loads(Path("data/mock_papers/layered.json").read_text(encoding="utf-8"))
    centres = [f"C{i:03}" for i in range(n_centres)]
    key = b"public simulation only" if seed == SEED else f"holdout/{seed}".encode()
    plan = compile_plan(paper, n_centres)
    preflight(plan, key, centres)
    rng = random.Random(seed)
    for i in range(trials):
        centre = centres[i % n_centres]
        bits = code(key, centre, plan.indices)
        questions = plan.apply(paper, bits)["questions"]
        reordered = questions.copy()
        rng.shuffle(reordered)
        edited = bits.copy()
        for pos in rng.sample(range(len(bits)), 3):
            edited[pos] ^= 1
        mixed = questions[:20] + plan.apply(
            paper, code(key, centres[(i+1) % n_centres], plan.indices))["questions"][20:]
        transcript = " ".join(questions)
        scenarios = [
            ("verbatim", transcript, centre),
            ("punctuation_case_reflow", re.sub(r"[^\w\s]", "", transcript.upper()).replace(" ", "\n"), centre),
            ("shuffled", " ".join(reordered), centre),
            ("random_24", " ".join(rng.sample(questions, 24)), centre),
            ("random_10", " ".join(rng.sample(questions, 10)), centre),
            ("three_choices_reversed", " ".join(plan.apply(paper, edited)["questions"]), centre),
            ("mixed_half", " ".join(mixed), None),
            ("unmarked_original", " ".join(paper["questions"]), None),
            ("unissued_code", " ".join(plan.apply(paper, code(key, f"other{i}", plan.indices))["questions"]), None),
        ]
        for scenario, text, target in scenarios:
            result = score_text(plan, plan.observe(text), key, centres)
            outcome = ("rejected" if not result["accept"] else
                       "correct" if result["best_centre"] == target else "other_lead")
            yield dict(scenario=scenario, trial=i, outcome=outcome, **result)


if __name__ == "__main__":
    dest = Path("outputs/e9")
    dest.mkdir(parents=True, exist_ok=True)
    summary = defaultdict(lambda: defaultdict(Counter))
    with (dest / "trials.jsonl").open("w", encoding="utf-8") as f:
        for seed in [SEED, SEED + 1]:
            for row in experiment(seed=seed):
                summary[seed][row["scenario"]][row["outcome"]] += 1
                f.write(json.dumps(dict(seed=seed, **row)) + "\n")
    print(json.dumps(summary, indent=2))
