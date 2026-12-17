"""E6 - false matches and large centre lists.  SIMULATION.
Innocent photos (unmarked pages, and valid copies of centres that are not on the list) and genuine photos, scored against 200 and
5000 candidate centres on the same measurements.
   python -m eval.e6_false_match [--workers 8]      # run (resumable)
   python -m eval.e6_false_match analyse"""
import sys, os, json, time, zlib, argparse, numpy as np
from collections import defaultdict
from multiprocessing import Pool
from common.config import SEED, DEFAULT_ALPHA
from degrade.simulate import Degrade, photograph, crop_for_lines
from decode import score
from eval.harness import Env, load, wilson

OUT = "outputs/e6"; RES = f"{OUT}/e6_results.jsonl"; NS = (200, 5000)
NOM = dict(out_width=1600, persp=0.3, noise=3, jpeg=90, blur=0.8)
CONDS = dict(nominal=NOM, whatsapp=dict(NOM, whatsapp=True), blur=dict(NOM, blur=1.5), motion=dict(NOM, motion=5), width900=dict(NOM, out_width=900),
             hard=dict(out_width=1000, persp=0.6, rot_deg=4, blur=1.5, noise=8, light=0.5, jpeg=60, whatsapp=True))
UNLISTED_POOL, GENUINE_POOL = 40, 30
_E = {}

def env(lang):
    if lang not in _E: _E[lang] = Env(lang, n_centres=max(NS))
    return _E[lang]

def jobs(n_false, n_true):
    rng = np.random.default_rng(SEED + 6); out = []
    for kind, n in (("plain", n_false // 2), ("unlisted", n_false // 2), ("genuine", n_true)):
        for i in range(n):
            out.append(dict(id=f"e6|{kind}|{i}", kind=kind, lang=("en", "hi")[i % 2], cond=list(CONDS)[(i // 2) % len(CONDS)], lines=(0, 12, 6)[(i // 12) % 3],
                            page=int(rng.integers(3)), first=float(rng.random()), ci=int(rng.integers(UNLISTED_POOL if kind == "unlisted" else GENUINE_POOL))))
    return out

def run_one(j):
    try:
        e = env(j["lang"])
        pages = e.master if j["kind"] == "plain" else e.copy_pages(j["ci"] + (max(NS) if j["kind"] == "unlisted" else 0))
        d = Degrade(**CONDS[j["cond"]], seed=(SEED + zlib.crc32(j["id"].encode())) % 2 ** 31)
        if j["lines"]:
            n = len(e.layout["pages"][j["page"]]["lines"]); d.crop = crop_for_lines(e.layout, j["page"], int(j["first"] * max(1, n - j["lines"] + 1)), j["lines"])
        r = e.dec.decode(photograph(pages[j["page"]], d, e.layout["page_size_pt"])[0], debug=True); g = r.get("_debug")
        rec = dict(job=j, scored=g is not None, reason=r.get("reason"))
        if g is not None:
            a = score.bit_amplitudes(e.bank, g["r_gap"], g["q_gap"], g["r_line"], g["q_line"], e.dec.w_line)
            _, den = score.scores(e.bank, g["r_gap"], g["q_gap"], g["r_line"], g["q_line"], e.dec.w_line)
            p = score.tail_prob(a, g["T"] * den); ok_den = den >= 6.0      # 25 separate 200-centre lists judged on the same photo
            rec["lists"] = [float(min(1.0, 200 * q)) if ok_den else 1.0 for q in p.reshape(-1, 200).min(1)]
            for N in NS:
                x = score.decide(g["T"][:N], den, a, DEFAULT_ALPHA, min_den=6.0)
                rec[str(N)] = dict(best=x["best"], p=x["p_best"], z=x["z_best"], accept=x["accept"], p1=float(score.tail_prob(a, g["T"][0] * den)[0]))
        return rec
    except Exception:
        import traceback; return dict(job=j, error=traceback.format_exc()[-600:])

def run(a):
    os.makedirs(OUT, exist_ok=True)
    done = {r["job"]["id"] for r in load(RES)} if os.path.exists(RES) else set()
    J = jobs(a.false, a.true)
    for lang in ("en", "hi"):                       # render the shared copies once, before the workers start
        e = env(lang)
        for c in [*range(GENUINE_POOL), *range(max(NS), max(NS) + UNLISTED_POOL)]: e.copy_pages(c)
    todo = [j for j in J if j["id"] not in done]; t0 = time.time()
    with open(RES, "a") as f, Pool(a.workers) as pool:
        for i, r in enumerate(pool.imap_unordered(run_one, todo), 1):
            f.write(json.dumps(r, default=float) + "\n"); f.flush()
            if i % 200 == 0: print(f"{i}/{len(todo)} {time.time()-t0:.0f}s", flush=True)

def analyse():
    R = load(RES); err = [r for r in R if "error" in r]; R = [r for r in R if "error" not in r]
    L = ["# E6 results - false matches and large centre lists (SIMULATION)\n", "Accepted = family-wise p < 0.001. English and Hindi, 6 photo conditions, full pages and 12- / 6-line crops.\n",
         "## Innocent photos\n", "| photo | candidates | photos | readable and scored | accepted (false match) | 95% CI on scored |", "|---|---|---|---|---|---|"]
    inn = [r for r in R if r["job"]["kind"] != "genuine"]
    for kind, rs in [("unmarked page", [r for r in inn if r["job"]["kind"] == "plain"]), ("copy of an unlisted centre", [r for r in inn if r["job"]["kind"] == "unlisted"]), ("**all**", inn)]:
        sc = [r for r in rs if r["scored"]]
        for N in NS:
            k = sum(r[str(N)]["accept"] for r in sc); lo, hi = wilson(k, len(sc)); L.append(f"| {kind} | {N} | {len(rs)} | {len(sc)} | {k} | {100*lo:.2f}-{100*hi:.2f}% |")
    sc = [r for r in inn if r["scored"]]
    P = np.array([r["lists"] for r in sc]); n = P.size
    L += ["\n## The same photos against 25 separate lists of 200 centres\n",
          "One fixed list reuses the same centres on every photo, so one unlucky centre can repeat. 25 disjoint lists average over that.\n",
          "| accept below p | allowed rate | lists checked | false matches | observed rate |", "|---|---|---|---|---|"]
    for q in (0.05, 0.01, 1e-3, 1e-4):
        k = int((P < q).sum()); L.append(f"| {q:g} | {q:g} | {n} | {k} | {k/n:.6f} |")
    rep = defaultdict(int)
    for r in sc:
        if r["200"]["accept"]: rep[(r["job"]["lang"], r["job"]["page"], r["200"]["best"])] += 1
    L.append(f"\nFalse matches on the fixed list by (language, page, centre): {dict(rep) or 'none'}")
    L += ["\n## Is the p-value honest?\n", "Share of scored innocent photos whose p-value for one fixed, uninvolved centre falls below each level. An honest p-value gives at most the level itself.\n",
          "| level | observed | expected count | observed count |", "|---|---|---|---|"]
    for q in (0.5, 0.1, 0.05, 0.01):
        k = sum(r["200"]["p1"] < q for r in sc); L.append(f"| {q} | {k/len(sc):.4f} | {q*len(sc):.0f} | {k} |")
    L += ["\n## Genuine photos\n", "| photo | candidates | n | correct and accepted | accepted but wrong | rejected |", "|---|---|---|---|---|---|"]
    by = defaultdict(list)
    for r in R:
        if r["job"]["kind"] == "genuine": by[r["job"]["lines"]].append(r)
    for ln in (0, 12, 6):
        for N in NS:
            rs = by[ln]; ok = sum(r["scored"] and r[str(N)]["accept"] and r[str(N)]["best"] == r["job"]["ci"] for r in rs); acc = sum(r["scored"] and r[str(N)]["accept"] for r in rs)
            L.append(f"| {'full page' if not ln else f'{ln} lines'} | {N} | {len(rs)} | {ok} ({100*ok/max(1,len(rs)):.0f}%) | {acc-ok} | {len(rs)-acc} |")
    if err: L.append(f"\n{len(err)} trials errored and are excluded.")
    open(f"{OUT}/e6_tables.md", "w").write("\n".join(L) + "\n"); print("\n".join(L))

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("cmd", nargs="?", default="run"); ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--false", type=int, default=4000); ap.add_argument("--true", type=int, default=360); a = ap.parse_args()
    analyse() if a.cmd == "analyse" else run(a)
