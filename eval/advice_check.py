"""Does the advice name the real problem?  SIMULATION.   python -m eval.advice_check [--workers 8]  -> outputs/advice/advice_table.md
The costly mistake is telling someone that a genuine marked copy "matches no centre", so genuine photos are the larger part."""
import os, argparse, numpy as np
from collections import Counter
from multiprocessing import Pool
from eval.harness import get_env
from eval.e2_identification import NOM, HARD
from degrade.simulate import Degrade, photograph, crop_for_lines
from decode.advice import advise

#        name: (photo settings, visible lines, which pages)
CASES = {"clear page": (NOM, 0, "marked"), "poor page": (HARD, 0, "marked"), "2 lines": (NOM, 2, "marked"), "3 lines": (NOM, 3, "marked"), "poor, 4 lines": (HARD, 4, "marked"), "poor, 8 lines": (HARD, 8, "marked"),
         "poor, 12 lines": (HARD, 12, "marked"), "out of focus": (dict(NOM, blur=5), 0, "marked"), "half out of focus": (dict(NOM, blur=3.5), 12, "marked"), "camera shake": (dict(NOM, motion=15), 0, "marked"),
         "tiny picture": (dict(NOM, out_width=400), 0, "marked"), "unmarked copy, clear": (NOM, 0, "plain"), "unmarked copy, poor, 12 lines": (HARD, 12, "plain"), "different paper": (NOM, 0, "other")}

def one(a):
    name, i = a; st, n, kind = CASES[name]; e = get_env("en"); rng = np.random.default_rng(i * 1000 + len(name)); pg = int(rng.integers(3)); d = dict(st, seed=int(rng.integers(2 ** 31)))
    pages = e.master if kind == "plain" else get_env("hi").master if kind == "other" else e.copy_pages(int(rng.integers(8)), print_dpi=600, jitter=.05)
    if n: d.update(crop=crop_for_lines(e.layout, pg, int(rng.integers(0, len(e.layout["pages"][pg]["lines"]) - n + 1)), n), crop_exact=True)
    r, s = e.dec.decode_many([photograph(pages[pg], Degrade(**d), e.layout["page_size_pt"])[0]], ocr_scales=(1.5, 3.0, 4.5), deskew=True)
    return name, "centre named" if r["accept"] else advise(r, s, len(e.ids), e.dec.alpha)[0]["code"]

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--workers", type=int, default=8); ap.add_argument("--n", type=int, default=24); a = ap.parse_args(); get_env("en"); get_env("hi")
    with Pool(a.workers) as p: R = p.map(one, [(c, i) for c in CASES for i in range(a.n)], chunksize=1)
    L = ["# Advice given for each kind of photo (SIMULATION)\n", "| photo | result |", "|---|---|"] + [f"| {c} | {', '.join(f'{k} {v}' for k, v in Counter(x for n, x in R if n == c).most_common())} |" for c in CASES]
    os.makedirs("outputs/advice", exist_ok=True); open("outputs/advice/advice_table.md", "w").write("\n".join(L) + "\n"); print("\n".join(L))
