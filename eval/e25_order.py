"""E25: name the centre from a completely rewritten paper, through the app's own tracing code.

    python -m eval.e25_order [trials]      200 centres, English mock paper, default marks (spacing + automatic wording + question order).

Every trial has its own key and centre. All trials share one set of 40 rewrites and 20 terse notes, written by one author.
"""
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
import json
import math
import random
import sys

import numpy as np

from api import layers
from common import order
from common.keys import derive_key
from common.wording import code, compile_plan
from embed.layered import advanced_paper
from embed.typeset import render

MOCK, N, ALPHA, WHOLE = "data/mock_papers/", 200, .001, [[0, ""]]
SOURCE = json.load(open(MOCK + "english.json", encoding="utf8"))
TEST = json.load(open(MOCK + "rewrites.json", encoding="utf8"))
NOTES = {int(q) - 1: t for q, t in TEST["notes"].items()}
IDS = [f"C{i:03}" for i in range(N)]
PAPER, PLAN = None, None


def start():
    global PAPER, PLAN
    PAPER, _ = advanced_paper(SOURCE, render(SOURCE)[1])
    PLAN = compile_plan(PAPER, N, ALPHA / 3)


def trial(job):
    kind, seed = job
    rng = random.Random(f"{kind}-{seed}")
    key = derive_key(f"e25-{seed}", b"0123456789abcdef")
    centre, other = rng.sample(IDS, 2)
    mine, theirs = (order.permutation(key, c, WHOLE, 40) for c in (centre, other))
    texts, seq, named = TEST["rewrites"], mine, centre
    if kind == "retyped word for word":
        texts = PLAN.apply(PAPER, code(key, centre, PLAN.indices))["questions"]
    elif kind.startswith("random "):
        keep = set(rng.sample(range(40), int(kind.split()[1])))
        seq = [q for q in mine if q in keep]
    elif kind == "20 terse notes":
        texts, seq = NOTES, [q for q in mine if q in NOTES]
    elif kind == "two neighbours swapped":
        i = rng.randrange(39); seq = mine[:i] + [mine[i + 1], mine[i]] + mine[i + 2:]      # still this centre's copy; the swap shows only if both are read
    elif kind == "rearranged at random":
        seq = rng.sample(range(40), 40); named = None
    elif kind == "half from each of two copies":
        seq = mine[:20] + [q for q in theirs if q not in mine[:20]]; named = None
    elif kind == "original order":
        seq = list(range(40)); named = None
    elif kind == "copy of an unlisted centre":
        seq = order.permutation(key, "not on the list", WHOLE, 40); named = None
    meta = dict(centres=IDS, order=WHOLE, wording=True, wording_alpha=ALPHA / 3, delta=.3, eps=.3)
    r, _, _ = layers.investigate(PAPER, meta, key, ALPHA, [], [" ".join(texts[q] for q in seq)])
    layer = r["evidence"]
    return kind, "withheld" if not r["accept"] else "correct" if r["best_centre"] == named else "WRONG", layer["order"]["observed"], \
        "+".join(k for k in layer if layer[k]["accept"]) or "-"


KINDS = ["retyped word for word", "all 40 rewritten", "random 24 rewritten", "random 16 rewritten", "random 12 rewritten", "random 10 rewritten", "random 8 rewritten",
         "20 terse notes", "two neighbours swapped", "rearranged at random", "half from each of two copies", "original order", "copy of an unlisted centre"]


def innocent(k, lists=40, each=5000):
    """How often k questions in a random order fit at least one of 200 centres, against the bound 200 / k!."""
    rng, hits = np.random.default_rng(k), 0
    for t in range(lists):
        key = derive_key(f"innocent-{t}", b"0123456789abcdef")
        place = np.argsort([order.permutation(key, c, WHOLE, 40) for c in IDS], axis=1)
        shown = rng.permuted(np.tile(np.arange(40), (each, 1)), axis=1)[:, :k]
        hits += int((np.diff(place[:, shown], axis=2) > 0).all(2).any(0).sum())      # centre x text x question
    return hits, lists * each, N / math.factorial(k)


if __name__ == "__main__":
    trials = int(sys.argv[1]) if len(sys.argv) > 1 else 200
    print("fewest questions in order needed:", order.needed(N, ALPHA / 3))
    tally, seen, by = defaultdict(Counter), defaultdict(list), defaultdict(Counter)
    with ProcessPoolExecutor(6, initializer=start) as pool:
        for kind, result, found, used in pool.map(trial, [(k, s) for k in KINDS for s in range(trials)], chunksize=10):
            tally[kind][result] += 1; seen[kind].append(found); by[kind][used] += 1
        for kind in KINDS:
            print(f"{kind:30} {dict(tally[kind])}  questions read {min(seen[kind])}-{max(seen[kind])}, mean {np.mean(seen[kind]):.1f}  {dict(by[kind])}")
        for k, (hits, n, bound) in zip((6, 7, 8), pool.map(innocent, (6, 7, 8))):
            print(f"innocent orders of {k} questions: {hits} of {n} fit a listed centre ({hits / n:.5f}), bound {bound:.5f}")
