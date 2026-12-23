"""E22: does a second look at unclear handwriting help, and can the app tell that a photo is out of focus?

    python -m eval.e22_unclear <gnhk folder> lines      quick reader, then the strong reader on unclear lines only (needs TrOCR)
    python -m eval.e22_unclear <gnhk folder> blur       real pages with added blur, measured by decode.handwriting.blurred's score
"""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import glob
import sys

import cv2
import numpy as np

from decode import handwriting as hw
from eval.e16_real_handwriting import labels, norm


def truth(jpg):
    return Counter(norm(" ".join(w["text"] for w in labels(jpg[:-4] + ".json"))).split())


def hits(lines, want):
    got = Counter(norm(" ".join(lines)).split())
    right = sum((got & want).values())
    return right, sum(got.values()) - right


def second_look(jpg):
    image, want = cv2.imread(jpg), truth(jpg)
    try: rows = hw._regions(image)
    except ValueError: return None
    quick = hw._mobile(image, rows)
    both, _ = hw._unclear(image, rows, [dict(q) if q else None for q in quick])
    full, _ = hw._full(image, rows, False)
    return dict(n=sum(want.values()), rows=len(rows), unclear=sum(not q or q["uncertain"] for q in quick),
                quick=hits([q["text"] for q in quick if q], want), both=hits([a["text"] for a, _ in both], want), full=hits([a["text"] for a, _ in full if a], want))


def focus(job):
    jpg, strength = job
    cv2.setNumThreads(1)
    image = cv2.imread(jpg); f = 1600 / max(image.shape[:2]); image = cv2.resize(image, None, fx=f, fy=f, interpolation=cv2.INTER_AREA)
    try:
        height = np.median([np.linalg.norm(s[2] - s[0]) for row in hw._regions(image) for *_, s in row] or [40])
        if strength: image = cv2.GaussianBlur(image, (0, 0), strength * height)
        lines = [q["text"] for q in hw._mobile(image, hw._regions(image)) if q]
    except ValueError: return None
    want = truth(jpg)
    return strength, hw.blurred(image), hits(lines, want)[0] / max(1, sum(want.values()))


if __name__ == "__main__":
    pages = sorted(glob.glob(sys.argv[1] + "/test/*.jpg"))
    if sys.argv[2] == "lines":
        with ProcessPoolExecutor(3) as pool: rows = [r for r in pool.map(second_look, pages[3::9]) if r]
        n = sum(r["n"] for r in rows)
        print(len(rows), "pages,", sum(r["unclear"] for r in rows), "of", sum(r["rows"] for r in rows), "lines unclear")
        for k in ("quick", "both", "full"):
            print(f"{k:6} words right {100 * sum(r[k][0] for r in rows) / n:.1f}%  wrong or extra {100 * sum(r[k][1] for r in rows) / n:.1f}%  "
                  f"pages better/worse than quick {sum(r[k][0] > r['quick'][0] for r in rows)}/{sum(r[k][0] < r['quick'][0] for r in rows)}")
    else:
        levels = (0, .03, .06, .1)
        with ProcessPoolExecutor(6) as pool: rows = [r for r in pool.map(focus, [(p, s) for p in pages[1::7] for s in levels]) if r]
        for s in levels:
            r = [x for x in rows if x[0] == s]
            print(f"blur {s:.2f} of line height: warned on {sum(x[1] for x in r)}/{len(r)} pages, words right {100 * np.mean([x[2] for x in r]):.0f}%")
