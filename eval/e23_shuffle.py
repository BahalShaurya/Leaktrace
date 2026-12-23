"""E23: photos of shuffled copies against photos of ordinary copies, for small and large lists of centres.

    python -m eval.e23_shuffle [seeds]  Simulated phone photos of the English mock paper, spacing marks, with and without question order.
"""
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
import json
import sys
import time

import numpy as np

from api import layers
from common import order
from common.keys import SignBank, derive_key, word_offsets
from degrade.simulate import Degrade, photograph
from decode.pipeline import Decoder
from embed.typeset import rasterise, render

PAPER = json.load(open("data/mock_papers/english.json", encoding="utf8"))
WHOLE = [[0, ""]]


def trial(job):
    shuffled, n, view, seed = job
    ids, key = [f"C{i:03}" for i in range(n)], derive_key(f"e23-{seed}", b"0123456789abcdef")
    centre, base = ids[(seed * 37) % n], {**PAPER, "alternatives": None}
    copy = order.apply(base, order.permutation(key, centre, WHOLE, 40)) if shuffled else base
    _, layout = render(copy)
    pdf, _ = render(copy, word_offsets(layout, SignBank(key, layout, [centre]), 0, .3, .3))
    page = rasterise(pdf, 300 / 72)[seed % 2]
    if view:
        lines = layout["pages"][seed % 2]["lines"]; at = 3 + (seed * 5) % (len(lines) - view - 3); s = 300 / 72
        page = page[int((lines[at]["y0"] - 2) * s):int((lines[at + view - 1]["y1"] + 2) * s)]
    img, _ = photograph(page, Degrade(out_width=1600, persp=.2, blur=1., noise=3, jpeg=88, seed=seed), [page.shape[1] * 72 / 300, page.shape[0] * 72 / 300])
    img = np.dstack([img] * 3) if img.ndim == 2 else img
    natural_pdf, natural = render(base)
    start = time.time()
    if shuffled:
        r, _, _ = layers.investigate(base, dict(centres=ids, order=WHOLE, delta=.3, eps=.3), key, .001, [img], [], natural)
    else:
        r, _ = Decoder(natural, rasterise(natural_pdf), key, ids, .3, .3, alpha=.001).decode_many([img], ocr_scales=(1.5, 3., 4.5), deskew=True)
    return shuffled, n, view, "correct" if r["accept"] and r["best_centre"] == centre else "WRONG" if r["accept"] else "withheld", time.time() - start


if __name__ == "__main__":
    seeds = int(sys.argv[1]) if len(sys.argv) > 1 else 5
    jobs = [(s, n, v, seed) for n in (10, 200) for v in (4, 8, 14, 0) for s in (False, True) for seed in range(seeds)]
    out, took = defaultdict(lambda: defaultdict(int)), defaultdict(list)
    with ProcessPoolExecutor(8) as pool:
        for s, n, v, result, t in pool.map(trial, jobs):
            out[n, v, s][result] += 1; took[n, v, s].append(t)
    for n in (10, 200):
        for v in (4, 8, 14, 0):
            print(f"{n} centres, {str(v) + ' lines' if v else 'full page'}: " + " | ".join(
                f"{'shuffled' if s else 'same order'} {dict(out[n, v, s])} {np.mean(took[n, v, s]):.0f} s" for s in (False, True)))
