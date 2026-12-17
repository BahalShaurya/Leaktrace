from __future__ import annotations
import time
import numpy as np, cv2
from common.config import RASTER_SCALE as S, DEFAULT_ALPHA
from common.keys import SignBank
from embed.typeset import render, rasterise
from decode import locate, measure, restore, score

_LANG = {"en": "eng", "hi": "hin+eng"}

def read_photo(img, layout, lang=None, ocr_scales=(1.5,), deskew=False, enhance=True):
    """Choose preprocessing by matching paper words, before any centre scoring."""
    t0 = time.time()
    g = locate.to_gray(img)
    norm = locate.flatten_illumination(g)
    res = dict(accept=False, reason=None, ranking=[], timing={}, recovery="original")
    ang = locate.estimate_skew(norm) if deskew else 0
    if deskew:
        res["skew_deg"] = ang

    def orient(image):
        return locate.rotate_expand(image, ang) if abs(ang) > 2.0 else image

    norm = original = orient(norm)
    lang = lang or _LANG[layout.get("lang", "en")]
    best_all = (0, [], [], 0, norm)

    def attempt(image, scale, rotation, kind):
        nonlocal best_all
        # Bound the expanded OCR buffer even on large uploads.
        scale = min(scale, np.sqrt(22_000_000 / image.size))
        ocr = locate.ocr_words(image, lang, upscale=scale)
        pairs = locate.match_to_master(ocr, layout)
        if (len(pairs), len(ocr)) > (best_all[0], len(best_all[1])):
            best_all = (len(pairs), ocr, pairs, rotation, image)
            res["recovery"] = kind

    attempt(norm, ocr_scales[0], 0, "original")
    vector = restore.motion(g) if enhance else None
    retry = None
    if vector:
        retry = orient(locate.flatten_illumination(restore.deblur(g, *vector)))
        kind = "motion"
        res["motion_px"] = round(float(np.hypot(*vector)), 1)
    elif enhance and best_all[0] < 12:
        retry = cv2.addWeighted(norm, 2.5, cv2.GaussianBlur(norm, (0, 0), 1.8), -1.5, 0)
        kind = "sharpen"
    if retry is not None:
        attempt(retry, ocr_scales[0], 0, kind)
    for sc in ocr_scales[1:]:
        if best_all[0] >= 12:
            break
        attempt(norm, sc, 0, "original")
    for k in (1, 3, 2):
        if best_all[0] >= 6:
            break
        attempt(np.ascontiguousarray(np.rot90(norm, k)), ocr_scales[0], k, "original")
        if vector:
            attempt(np.ascontiguousarray(np.rot90(retry, k)), ocr_scales[0], k, kind)
    _, ocr, pairs, k_, norm = best_all
    rot = 90 * k_
    res["timing"]["ocr"] = time.time() - t0
    res["rotated_by"] = rot
    # Sharpness of the photo as taken, not of a restored version: the advice limits were set on it.
    res["diag"] = dict(width=int(g.shape[1]), height=int(g.shape[0]), sharpness=locate.sharpness(original),
                       words_read=sum(len(o["text"]) >= 3 for o in ocr), anchors=len(pairs))
    return norm, ocr, pairs, res


class Decoder:
    def __init__(self, layout, master_pages, key, centre_ids, delta, eps, alpha=DEFAULT_ALPHA, w_line=1.0):
        self.layout, self.master_pages = layout, master_pages
        self.delta, self.eps, self.alpha, self.w_line = delta, eps, alpha, w_line
        self.bank = SignBank(key, layout, centre_ids)
        self.marked_gap = self.bank.gap_pair >= 0
        self._line_of = {w: (p["index"], ln["id"]) for p in layout["pages"] for ln in p["lines"] for w in ln["words"]}

    # ------------------------------------------------------------------
    def decode(self, img, use_gap=True, use_line=True, debug=False, lang=None, localiser="ocr", ocr_scales=(1.5,), deskew=False, reading=None):
        L = self.layout
        if reading is None:
            reading = read_photo(img, L, lang, ocr_scales, deskew)
        norm, ocr, pairs, res = reading
        t0 = time.time() - res["timing"]["ocr"]
        if len(pairs) < 4:
            res["reason"] = "alignment_failed: too few text anchors matched the master"; return res
        pages = np.bincount([L["words"][m]["page"] for _, m in pairs]); pg = int(pages.argmax())
        pairs = [(o, m) for o, m in pairs if L["words"][m]["page"] == pg]
        H, ninl, inl = locate.estimate_H(ocr, pairs, L)
        res.update(page=pg, n_anchors=len(pairs), n_inliers=ninl)
        if H is None or ninl < 5:
            res["reason"] = "alignment_failed: no consistent geometry"; return res
        words = [w for w in L["words"] if w["page"] == pg]
        wid = {w["id"]: i for i, w in enumerate(words)}
        master = self.master_pages[pg]
        poly = measure.visible_polygon(norm.shape, H)
        inside = [w for w in words if cv2.pointPolygonTest(poly.astype(np.float32).reshape(-1, 1, 2), ((w["x0"] + w["x1"]) / 2, (w["y0"] + w["y1"]) / 2), False) > 0]
        res["diag"]["lines_visible"] = len({self._line_of[w["id"]] for w in inside})
        blur = None
        for it in range(2):
            dx, dy, rho, ok, blur = measure.measure_words(norm, H, master, words, poly, blur_sigma=blur)
            nv = int((ok & (rho > 0.4)).sum())
            if nv < 6:
                res["reason"] = "alignment_failed: too few measurable words"; return res
            xy = np.array([[(w["x0"] + w["x1"]) / 2, (w["y0"] + w["y1"]) / 2] for w in words])
            wt = np.where(ok, np.clip((rho - 0.3) / 0.6, 0, 1), 0.0)
            order = 1 if nv >= 25 else 0
            cx, A = measure.fit_trend(xy, dx, wt, order); cy, _ = measure.fit_trend(xy, dy, wt, order)
            if it == 0:   # fold the affine part back into the image->page map and measure again
                vx, vy = A @ cx, A @ cy
                if order == 1:
                    M = np.array([[1 - cx[1] / 100, -cx[2] / 100, -cx[0]], [-cy[1] / 100, 1 - cy[2] / 100, -cy[0]], [0, 0, 1]])
                else:
                    M = np.array([[1, 0, -cx[0]], [0, 1, -cy[0]], [0, 0, 1]])
                H = M @ H
                poly = measure.visible_polygon(norm.shape, H)
        order = 2 if nv >= 160 else (1 if nv >= 25 else 0)
        cx, A = measure.fit_trend(xy, dx, wt, order); cy, _ = measure.fit_trend(xy, dy, wt, order)
        dx_r, dy_r = dx - A @ cx, dy - A @ cy
        q_w = np.where(ok & (np.abs(dx_r) < 2.0) & (np.abs(dy_r) < 2.0), np.clip((rho - 0.3) / 0.6, 0, 1), 0.0)
        # ---- per-position measurements -------------------------------------------------
        G, Lc = len(self.bank.gap_ids), len(self.bank.line_ids)
        r_gap = np.zeros(G); q_gap = np.zeros(G); r_line = np.zeros(Lc); q_line = np.zeros(Lc)
        for ln in L["pages"][pg]["lines"]:
            ids = [wid[i] for i in ln["words"]]
            for k in range(len(ids) - 1):
                j = self.bank.gap_index[(pg, ln["id"], k)]
                if not self.marked_gap[j]:
                    continue
                a, b = ids[k], ids[k + 1]
                qq = np.sqrt(q_w[a] * q_w[b])
                if qq > 0:
                    r_gap[j] = np.clip((dx_r[b] - dx_r[a]) / self.delta, -2, 2); q_gap[j] = qq
            qs = q_w[ids]
            if qs.sum() > 0:
                lj = self.bank.line_index[(pg, ln["id"])]
                r_line[lj] = np.clip(np.sum(qs * dy_r[ids]) / qs.sum() / self.eps, -2, 2)
                q_line[lj] = min(1.0, qs.sum() / 4.0) * float(self.bank.line_pair[lj] >= 0)
        res.update(self._judge(r_gap, q_gap, r_line, q_line, use_gap, use_line))
        res["blur_sigma_px"] = blur
        res["timing"]["total"] = time.time() - t0
        T = res.pop("_T")
        if debug:
            res["_debug"] = dict(H=H, words=words, dx=dx_r, dy=dy_r, q=q_w, norm=norm, T=T,
                                 r_gap=r_gap, q_gap=q_gap, r_line=r_line, q_line=q_line, page=pg)
        return res

    def _judge(self, r_gap, q_gap, r_line, q_line, use_gap=True, use_line=True):
        """Measurements -> scores, exact p-value, accept / reject, possible extra sources."""
        ids = self.bank.centre_ids
        T, den = score.scores(self.bank, r_gap, q_gap, r_line, q_line, self.w_line, use_gap, use_line)
        amps = score.bit_amplitudes(self.bank, r_gap, q_gap, r_line, q_line, self.w_line, use_gap, use_line)
        dec = score.decide(T, den, amps, self.alpha, min_den=6.0)
        res = dict(dec, best_centre=ids[dec["best"]], ranking=[(ids[i], float(T[i])) for i in np.argsort(-T)[:5]],
                   alpha=self.alpha, n_centres=len(ids), chance_match=score.odds_text(dec["p_best"]),
                   n_gaps=int((q_gap > 0).sum()), n_lines=int((q_line > 0).sum()), strength=float(q_gap.sum() / 2), lines_by_centre={}, reason=None, _T=T)
        cands = list(dec["candidates"])
        if dec["accept"] and use_gap:
            cands, by = score.line_sources(self.bank, r_gap, q_gap, cands, self.alpha)
            res["lines_by_centre"] = {ids[c]: n for c, n in by.items()}
        res["candidate_centres"] = [ids[i] for i in cands]
        if not dec["accept"]:
            res["reason"] = "rejected: no statistically valid fingerprint (best score could be chance, or the secret key is not the one used for this case)"
        return res

    def decode_many(self, imgs, readings=None, **kw):
        """Several photos of ONE leaked copy -> (combined result, list of single-photo results with _debug).

        Measurements of the same position are averaged by quality, so sending a photo twice adds nothing.  The exact p-value holds for
        any set of photos.  If photos that are significant on their own name different centres, no combined verdict is given."""
        singles = [self.decode(im, debug=True, reading=readings[i] if readings else None, **kw)
                   for i, im in enumerate(imgs)]
        ok = [r["_debug"] for r in singles if "_debug" in r]
        if len(imgs) == 1 or not ok:
            return {k: v for k, v in singles[0].items() if k != "_debug"}, singles
        def merge(r, q):
            Q = np.array([d[q] for d in ok]); R = np.array([d[r] for d in ok]); s = Q.sum(0)
            return np.divide((Q * R).sum(0), s, out=np.zeros_like(s), where=s > 0), Q.max(0)
        res = self._judge(*merge("r_gap", "q_gap"), *merge("r_line", "q_line")); res.pop("_T")
        res["n_photos_used"] = len(ok); res["timing"] = dict(total=sum(r["timing"].get("total", r["timing"].get("ocr", 0)) for r in singles))
        named = sorted({r["best_centre"] for r in singles if r["accept"]})
        if len(named) > 1 and not set(named) <= set.intersection(*[set(r["candidate_centres"]) for r in singles if r["accept"]]):
            res.update(accept=False, conflict=named, reason="the photos point to different centres (" + ", ".join(named) + "), so they are not all from one copy: check them separately")
        return res, singles

def build_master(paper, max_questions=None):
    pdf, layout = render(paper, None, max_questions)
    return pdf, layout, rasterise(pdf)
