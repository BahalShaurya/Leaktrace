"""E3 repeated with crops that show exactly the stated number of lines, and the current decoder with the app's settings.  SIMULATION.
In the first E3 the crop was an upright box around a tilted region, so "hard" photos (4 degrees tilt) also showed parts of neighbouring lines.
   python -m eval.e3_exact | python -m eval.e3_exact analyse"""
import sys, numpy as np
from common.config import SEED
from eval.harness import run_jobs, load, wilson, get_env
from eval.e2_identification import POOL, seed_of
from eval.e3_partial import QUAL, NS_A, PHYS

OUT = "outputs/e3"; RES = f"{OUT}/e3_exact_results.jsonl"; N = 30

def run():
    rng = np.random.default_rng(SEED + 203); env = get_env("en"); jobs = []
    for q, base in QUAL.items():
        for nl in NS_A:
            for i in range(N):
                jid = f"exact|{q}|{nl}|{i}"; ci = int(rng.integers(POOL)); pg = int(rng.integers(3)); first = int(rng.integers(0, max(1, len(env.layout["pages"][pg]["lines"]) - nl)))
                jobs.append(dict(**PHYS, id=jid, exp="exact", cond=q, n_lines=nl, lang="en", ci=ci, page=pg, crop_lines=[first, nl], truth_idx=[ci], ocr_scales=[1.5, 3.0, 4.5], deskew=True,
                                 deg=dict(base, seed=seed_of(jid), crop_exact=True)))
    run_jobs(jobs, RES)

def analyse():
    R = load(RES); ids = get_env("en").ids; bad = [r for r in R if "error" in r]; wrong = 0
    L = ["# E3 repeated with exact crops (SIMULATION, English, 200 candidate centres, current decoder)\n", "| visible lines | good photo | 95% CI | low-quality photo | 95% CI |", "|---|---|---|---|---|"]
    for nl in NS_A:
        row = f"| {nl} "
        for q in QUAL:
            S = [r for r in R if "error" not in r and r["job"]["cond"] == q and r["job"]["n_lines"] == nl]; k = sum(bool(r["accept"]) and r["best"] == ids[r["job"]["ci"]] for r in S)
            wrong += sum(bool(r["accept"]) and r["best"] != ids[r["job"]["ci"]] for r in S); lo, hi = wilson(k, len(S)); row += f"| {k}/{len(S)} = {100*k/len(S):.0f}% | {100*lo:.0f}-{100*hi:.0f}% "
        L.append(row + "|")
    L.append(f"\nWrong centre named: {wrong}. Errors: {len(bad)}."); open(f"{OUT}/e3_exact_tables.md", "w").write("\n".join(L) + "\n"); print("\n".join(L))

if __name__ == "__main__": analyse() if "analyse" in sys.argv else run()
