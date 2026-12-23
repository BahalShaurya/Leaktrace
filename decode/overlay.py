"""Visual overlay of the decoded spacing changes drawn on the leaked photo."""
import numpy as np, cv2

NOTICE = "INVESTIGATIVE LEAD - NOT PROOF"

def predicted(dbg, bank, centre_index):
    """Per-word direction of the shift this centre's key asks for: the running sum of the gap signs inside each line."""
    S, by_line, on_line, pred = bank.S_gap[centre_index], {}, {}, {}
    for j, (p, ln, k) in enumerate(bank.gap_ids):
        if p == dbg["page"]: by_line.setdefault(ln, []).append(S[j])
    for i, w in enumerate(dbg["words"]): on_line.setdefault(w["line"], []).append(i)
    for ln, idxs in on_line.items():
        cum = np.concatenate([[0.0], np.cumsum(np.array(by_line.get(ln, []), float))])
        for k, i in enumerate(idxs):
            pred[i] = cum[k] if k < len(cum) else 0.0
    return pred, on_line

def clearest_line(dbg, bank, centre_index, delta):
    """The printed line whose measured shifts show this centre's pattern best, as an illustration. It decides nothing.

    Shifts are in points, relative to where the whole line sits, because a photo only shows words moving against each other."""
    pred, on_line = predicted(dbg, bank, centre_index)
    best = None
    for idxs in on_line.values():
        seen = [i for i in idxs if dbg["q"][i] > 0.05]
        if len(seen) < 3 or len(seen) < 0.8 * len(idxs): continue
        base = float(np.median([dbg["dx"][i] - pred[i] * delta for i in seen]))
        shift = {i: float(dbg["dx"][i]) - base for i in seen}
        marked = [i for i in seen if pred[i]]
        fits = sum(np.sign(pred[i]) * shift[i] > 0.25 * delta for i in marked)
        rank = (2 * fits - len(marked), -sum(abs(shift[i] - pred[i] * delta) for i in seen) / len(seen))
        if fits >= 2 and (best is None or rank > best[0]):
            best = rank, [dict(text=w["text"], x0=round(w["x0"], 2), x1=round(w["x1"], 2), shift=round(shift[i], 2) if i in shift else None,
                               marked=bool(pred[i])) for i in idxs for w in [dbg["words"][i]]]
    return dict(page=int(dbg["page"]) + 1, words=best[1]) if best else None

def draw_overlay(img, dbg, bank, centre_index, delta, eps, max_side=1800):
    """Boxes are placed on the PHOTO using the estimated homography.
    green = measured displacement agrees with the top candidate's key, red = disagrees, grey = too poor to use / not shifted."""
    g = img if img.ndim == 3 else cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    out = g.copy()
    Hinv = np.linalg.inv(dbg["H"])
    words = dbg["words"]
    n_ok = n_bad = 0
    pred, _ = predicted(dbg, bank, centre_index)
    for i, w in enumerate(words):
        q = dbg["q"][i]
        pts = np.float32([[w["x0"], w["y0"]], [w["x1"], w["y0"]], [w["x1"], w["y1"]], [w["x0"], w["y1"]]])
        ph = cv2.perspectiveTransform(pts[None], Hinv)[0].astype(np.int32)
        if q <= 0.05:
            continue
        if pred.get(i, 0) == 0:
            col = (170, 170, 170)
        else:
            agree = np.sign(pred[i]) * dbg["dx"][i] > 0.25 * delta
            col = (60, 170, 60) if agree else (50, 50, 210)
            n_ok += int(agree); n_bad += int(not agree)
        cv2.polylines(out, [ph.reshape(-1, 1, 2)], True, col, 2, cv2.LINE_AA)
    h, w = out.shape[:2]
    f = min(1.0, max_side / max(h, w))
    if f < 1: out = cv2.resize(out, None, fx=f, fy=f, interpolation=cv2.INTER_AREA)
    bar = np.full((34, out.shape[1], 3), (30, 30, 30), np.uint8)
    cv2.putText(bar, f"{NOTICE}  |  green: shift agrees with top candidate ({n_ok})  red: disagrees ({n_bad})", (8, 23), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1, cv2.LINE_AA)
    return np.vstack([bar, out])
