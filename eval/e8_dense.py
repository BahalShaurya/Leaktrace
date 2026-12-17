"""E8 - EXPERIMENT ONLY, not used by the app: mark every inner word instead of every second one.  SIMULATION.

Current scheme: the gaps of a line are paired, so one keyed bit moves every second word by +-delta.
Dense scheme:   every word except the first and last of a line moves by its own keyed +-delta.  About twice the bits per line, but two
neighbouring words can move in opposite directions, so a single gap can change by 2 x delta.  Dense at 0.15 pt therefore has the same
largest gap change (0.30 pt) as the current scheme at 0.30 pt.  Whether readers notice it is NOT tested.
   python -m eval.e8_dense [--workers 8] | analyse"""
import os, json, time, zlib, argparse, hashlib, numpy as np, cv2
from collections import defaultdict
from multiprocessing import Pool
from common.config import SEED, DEFAULT_ALPHA
from common.keys import centre_seed, _bits, word_offsets
from degrade.simulate import Degrade, photograph, crop_for_lines
from decode import score
from embed.typeset import render
from eval.harness import get_env, load, wilson, print_raster, KEY, CACHE
from eval.e2_identification import NOM, HARD

OUT = "outputs/e8"; RES = f"{OUT}/e8_results.jsonl"; POOL = 16
SCHEMES = {"current 0.30": ("cur", .30), "dense 0.15": ("dense", .15), "dense 0.20": ("dense", .20), "dense 0.30": ("dense", .30)}

def dense_signs(layout, cid):
    seed = centre_seed(KEY, cid); s = {}
    for pg in layout["pages"]:
        for ln in pg["lines"]:
            b = _bits(seed, "W", pg["index"], ln["id"]); ws = ln["words"]
            for k in range(1, len(ws) - 1): s[ws[k]] = 1 if b[k % 256] else -1
    return s

def pages_for(env, ci, scheme, delta):
    p = [f"{CACHE}/dense_{hashlib.sha1(f'{ci}|{scheme}|{delta}'.encode()).hexdigest()[:12]}_{i}.png" for i in range(len(env.layout["pages"]))]
    if not all(map(os.path.exists, p)):
        off = word_offsets(env.layout, env.bank, ci, delta, .30)
        if scheme == "dense":
            s = dense_signs(env.layout, env.ids[ci]); off = {w: (s.get(w, 0) * delta, dy) for w, (_, dy) in off.items()}      # same line marks in both schemes
        rng = np.random.default_rng(ci + 99); off = {w: (x + rng.normal(0, .05), y + rng.normal(0, .05)) for w, (x, y) in off.items()}
        for f, im in zip(p, print_raster(render(env.paper, off)[0], 600)): cv2.imwrite(f, im)
    return [cv2.imread(f, 0) for f in p]

_S = {}
def run_one(j):
    try:
        e = get_env("en"); kind, delta = SCHEMES[j["scheme"]]; pg = j["page"]; seed = zlib.crc32(j["trial"].encode()) % 2 ** 31
        n = len(e.layout["pages"][pg]["lines"]); d = Degrade(**{**(dict(NOM, blur=1.0) if j["q"] == "nominal" else HARD), "seed": seed, "crop_exact": True}); d.crop = crop_for_lines(e.layout, pg, int(j["first"] * (n - j["lines"] + 1)), j["lines"])
        dec = e.decoder(delta, .30); r = dec.decode(photograph(pages_for(e, j["ci"], kind, delta)[pg], d, e.layout["page_size_pt"])[0], debug=True); g = r.get("_debug")
        if g is None: return dict(job=j, ok=False, accept=False, bits=0)
        if kind == "cur":
            acc, best = r["accept"], r["best"]; bits = len(np.unique(e.bank.gap_pair[g["q_gap"] > 0]))
        else:
            if not _S:
                W = len(e.layout["words"]); M = np.zeros((len(e.ids), W), np.int8)
                for c, cid in enumerate(e.ids):
                    for w, s in dense_signs(e.layout, cid).items(): M[c, w] = s
                _S["M"] = M
            M = _S["M"]; val = np.zeros(M.shape[1]); by = defaultdict(list)
            for i, w in enumerate(g["words"]): by[w["line"]].append(i)
            for idx in by.values():
                q = g["q"][idx]
                if (q > 0).sum() < 2: continue
                x = g["dx"][idx] - np.sum(q * g["dx"][idx]) / q.sum()
                for i, xi, qi in zip(idx, x, q): val[g["words"][i]["id"]] = qi * np.clip(xi / delta, -2, 2) * (M[0, g["words"][i]["id"]] != 0)
            lq = e.dec.w_line * g["q_line"] * g["r_line"]
            T = M.astype(float) @ val + e.bank.S_line.astype(float) @ lq
            a = np.concatenate([np.abs(val), score.bit_amplitudes(e.bank, g["r_gap"] * 0, g["q_gap"], g["r_line"], g["q_line"], e.dec.w_line, False, True)]); a = a[a > 1e-12]
            x = score.decide(T, 1.0, a, DEFAULT_ALPHA); acc, best = x["accept"], x["best"]; bits = int((val != 0).sum())
        return dict(job=j, accept=bool(acc), ok=bool(acc and best == j["ci"]), bits=bits)
    except Exception:
        import traceback; return dict(job=j, error=traceback.format_exc()[-700:])

def run(a):
    os.makedirs(OUT, exist_ok=True); rng = np.random.default_rng(SEED + 8); J = []
    for q in ("nominal", "hard"):
        for ln in (1, 2, 3, 4, 6):
            for i in range(a.n):
                t = dict(trial=f"e8|{q}|{ln}|{i}", q=q, lines=ln, ci=int(rng.integers(POOL)), page=int(rng.integers(3)), first=float(rng.random()))
                J += [dict(t, scheme=s, id=t["trial"] + "|" + s) for s in SCHEMES]      # same crop, centre and photo noise for every scheme
    done = {r["job"]["id"] for r in load(RES) if "error" not in r} if os.path.exists(RES) else set(); J = [j for j in J if j["id"] not in done]
    e = get_env("en"); [pages_for(e, c, *s) for c in range(POOL) for s in SCHEMES.values()]; t0 = time.time()
    with open(RES, "a") as f, Pool(a.workers) as pool:
        for i, r in enumerate(pool.imap_unordered(run_one, J), 1):
            f.write(json.dumps(r, default=float) + "\n"); f.flush()
            if i % 100 == 0: print(f"{i}/{len(J)} {time.time()-t0:.0f}s", flush=True)

def analyse():
    R = load(RES); err = [r for r in R if "error" in r]; by = defaultdict(list)
    for r in R:
        if "error" not in r: by[(r["job"]["q"], r["job"]["lines"], r["job"]["scheme"])].append(r)
    L = ["# E8 results - denser marks (SIMULATION, EXPERIMENT ONLY, not in the app)\n", "Correct and accepted out of n, same crops for every scheme; in brackets the median number of readable word bits.\n", "| quality | visible lines | n | " + " | ".join(s + " pt" for s in SCHEMES) + " |", "|---|---|---|" + "---|" * len(SCHEMES)]
    for q in ("nominal", "hard"):
        for ln in (1, 2, 3, 4, 6):
            c = [by[(q, ln, s)] for s in SCHEMES]; L.append(f"| {q} | {ln} | {len(c[0])} | " + " | ".join(f"{sum(r['ok'] for r in x)} ({np.median([r['bits'] for r in x]):.0f})" for x in c) + " |")
    L.append(f"\nWrong centre named: " + ", ".join(f"{s}: {sum(r['accept'] and not r['ok'] for k, x in by.items() if k[2] == s for r in x)}" for s in SCHEMES))
    if err: L.append(f"\n{len(err)} trials errored and are excluded.")
    open(f"{OUT}/e8_tables.md", "w").write("\n".join(L) + "\n"); print("\n".join(L)); [print(x["error"]) for x in err[:1]]

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("cmd", nargs="?", default="run"); ap.add_argument("--workers", type=int, default=8); ap.add_argument("--n", type=int, default=24); a = ap.parse_args()
    analyse() if a.cmd == "analyse" else run(a)
