"""E7 - harder photo chains, several photos of one leak, and copies mixed line by line.  SIMULATION, 200 candidate centres.
   python -m eval.e7_extensions [--workers 8] | analyse"""
import sys, os, json, time, zlib, argparse, numpy as np
from collections import defaultdict
from multiprocessing import Pool
from common.config import SEED
from degrade.simulate import Degrade, photograph, crop_for_lines
from degrade.attacks import apply_post, photocopy
from eval.harness import get_env, load, wilson
from eval.e2_identification import NOM, HARD

OUT = "outputs/e7"; RES = f"{OUT}/e7_results.jsonl"; POOL = 30; PHYS = dict(jitter=0.05, print_dpi=600)
CHAINS = {"photocopied once": dict(copy=1), "photocopied twice": dict(copy=2), "photocopied 3 times": dict(copy=3), "forwarded 3 times": dict(post=[("whatsapp", 3)]), "forwarded 8 times": dict(post=[("whatsapp", 8)]),
          "screenshot (1080 px)": dict(post=[("screenshot", 1080)]), "screenshot (720 px)": dict(post=[("screenshot", 720)]), "motion blur 5 px": dict(deg=dict(motion=5)),
          "motion blur 9 px": dict(deg=dict(motion=9)), "motion blur 15 px": dict(deg=dict(motion=15)),
          "photocopy + screenshot + forwarded 3 times": dict(copy=1, post=[("screenshot", 1080), ("whatsapp", 3)])}
V2 = dict(ocr_scales=(1.5, 3.0, 4.5), deskew=True)      # the settings the app uses

def jobs(n):
    rng = np.random.default_rng(SEED + 7); J = []
    for c in CHAINS:
        for lines in (0, 8):
            for i in range(n): J.append(dict(id=f"e7|chain|{c}|{lines}|{i}", part="chain", cond=c, lines=lines, ci=int(rng.integers(POOL)), page=int(rng.integers(3)), first=float(rng.random()), lang=("en", "hi")[i % 2]))
    for lines in (2, 3, 4):
        for q in ("nominal", "hard"):
            for i in range(n): J.append(dict(id=f"e7|multi|{lines}|{q}|{i}", part="multi", lines=lines, q=q, ci=int(rng.integers(POOL)), shots=[[int(rng.integers(3)), float(rng.random())] for _ in range(4)], lang="en"))
    for k in (1, 2, 3):
        for kind in (("mix", "avg") if k > 1 else ("single",)):
            for i in range(2 * n): J.append(dict(id=f"e7|mix|{k}|{kind}|{i}", part="mix", k=k, kind=kind, idx=[int(x) for x in rng.choice(POOL, k, replace=False)], page=int(rng.integers(3)), lang="en", jseed=500 + i))
    return J

def run_one(j):
    try:
        e = get_env(j["lang"]); seed = zlib.crc32(j["id"].encode()) % 2 ** 31; rng = np.random.default_rng(seed); ids = e.ids; size = e.layout["page_size_pt"]
        def crop(page, first, n):
            return crop_for_lines(e.layout, page, int(first * max(1, len(e.layout["pages"][page]["lines"]) - n + 1)), n)
        if j["part"] == "chain":
            c = CHAINS[j["cond"]]; pg = e.copy_pages(j["ci"], jseed=j["ci"], **PHYS)[j["page"]]
            if c.get("copy"): pg = photocopy(pg, rng, c["copy"])
            d = Degrade(**{**NOM, "blur": 1.0, **c.get("deg", {}), "seed": seed, "crop_exact": True}); d.crop = crop(j["page"], j["first"], j["lines"]) if j["lines"] else None
            img = photograph(pg, d, size)[0]
            for k, p in c.get("post", []): img = apply_post(img, k, p)
            r = e.dec.decode(img, **V2)
            return dict(job=j, accept=bool(r["accept"]), ok=bool(r["accept"] and r["best_centre"] == ids[j["ci"]]), reason=r["reason"])
        if j["part"] == "multi":
            pages = e.copy_pages(j["ci"], jseed=j["ci"], **PHYS); base = dict(NOM, blur=1.0) if j["q"] == "nominal" else HARD; im = []
            for s, (p, first) in enumerate(j["shots"]):
                im.append(photograph(pages[p], Degrade(**{**base, "seed": seed + s, "crop_exact": True, "crop": crop(p, first, j["lines"])}), size)[0])
            out = []
            for m in (1, 2, 3, 4):
                r, _ = e.dec.decode_many(im[:m], **V2); out.append([bool(r["accept"]), bool(r["accept"] and r["best_centre"] == ids[j["ci"]])])
            return dict(job=j, by_n=out)
        mix = None if j["k"] == 1 else [j["kind"], j["idx"]]
        pg = e.copy_pages(j["idx"][0], mix=mix, **PHYS, jseed=j["jseed"])[j["page"]]
        r = e.dec.decode(photograph(pg, Degrade(**dict(NOM, blur=1.0, seed=seed)), size)[0], **V2); tr = {ids[i] for i in j["idx"]}
        old = {ids[i] for i in r.get("candidates", [])} if r["accept"] else set(); new = set(r.get("candidate_centres", [])) if r["accept"] else set()
        return dict(job=j, old_all=tr <= old, new_all=tr <= new, any=bool(tr & new), old_inn=len(old - tr), new_inn=len(new - tr), top=r.get("best_centre") in tr)
    except Exception:
        import traceback; return dict(job=j, error=traceback.format_exc()[-700:])

def run(a):
    os.makedirs(OUT, exist_ok=True); done = {r["job"]["id"] for r in load(RES) if "error" not in r} if os.path.exists(RES) else set()
    J = [j for j in jobs(a.n) if j["id"] not in done]
    for lang in ("en", "hi"):
        for c in range(POOL): get_env(lang).copy_pages(c, jseed=c, **PHYS)
    t0 = time.time()
    with open(RES, "a") as f, Pool(a.workers) as pool:
        for i, r in enumerate(pool.imap_unordered(run_one, J), 1):
            f.write(json.dumps(r, default=float) + "\n"); f.flush()
            if i % 50 == 0: print(f"{i}/{len(J)} {time.time()-t0:.0f}s", flush=True)

def analyse():
    R = load(RES); err = [r for r in R if "error" in r]; R = [r for r in R if "error" not in r]; by = defaultdict(list)
    for r in R:
        j = r["job"]; by[{"chain": ("chain", j.get("cond"), j.get("lines")), "multi": ("multi", j.get("lines"), j.get("q")), "mix": ("mix", j.get("k"), j.get("kind"))}[j["part"]]].append(r)
    ci = lambda k, n: "%d/%d = %.0f%% (%.0f-%.0f%%)" % (k, n, 100 * k / n, *[100 * x for x in wilson(k, n)])
    L = ["# E7 results (SIMULATION, 200 candidate centres, 600 dpi print model, app decoder settings)\n", "Correct = right centre named and accepted, with 95% CI.\n", "## (a) Harder photo chains (English and Hindi)\n", "| what happened to the photo | full page | 8 lines | wrong centre named |", "|---|---|---|---|"]
    for c in CHAINS:
        f, p = by[("chain", c, 0)], by[("chain", c, 8)]; L.append(f"| {c} | {ci(sum(r['ok'] for r in f), len(f))} | {ci(sum(r['ok'] for r in p), len(p))} | {sum(r['accept'] and not r['ok'] for r in f + p)} |")
    L += ["\n## (b) Several small crops of one leaked copy, combined\n", "| each photo shows | quality | 1 photo | 2 photos | 3 photos | 4 photos | wrong centre named |", "|---|---|---|---|---|---|---|"]
    for ln in (2, 3, 4):
        for q in ("nominal", "hard"):
            rs = by[("multi", ln, q)]; L.append(f"| {ln} lines | {q} | " + " | ".join(ci(sum(r["by_n"][m][1] for r in rs), len(rs)) for m in range(4)) + f" | {sum(a and not o for r in rs for a, o in r['by_n'])} |")
    L += ["\n## (c) Copies mixed or averaged by several centres (one full page)\n", "Before = whole-page test only. After = with line-by-line attribution, on the same photos.\n", "| copies used | how | n | all sources found, before | all sources found, after | at least one found | innocent centres named, before | after |", "|---|---|---|---|---|---|---|---|"]
    for k, kind in ((1, "single"), (2, "mix"), (3, "mix"), (2, "avg"), (3, "avg")):
        rs = by[("mix", k, kind)]; n = len(rs)
        L.append(f"| {k} | {dict(single='not mixed', mix='mixed line by line', avg='averaged')[kind]} | {n} | {sum(r['old_all'] for r in rs)} | {sum(r['new_all'] for r in rs)} | {sum(r['any'] for r in rs)} | {sum(r['old_inn'] for r in rs)} | {sum(r['new_inn'] for r in rs)} |")
    if err: L.append(f"\n{len(err)} trials errored and are excluded.")
    open(f"{OUT}/e7_tables.md", "w").write("\n".join(L) + "\n"); print("\n".join(L)); [print(e["error"]) for e in err[:1]]

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("cmd", nargs="?", default="run"); ap.add_argument("--workers", type=int, default=8); ap.add_argument("--n", type=int, default=24); a = ap.parse_args()
    analyse() if a.cmd == "analyse" else run(a)
