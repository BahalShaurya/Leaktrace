"""Post-capture attacks an adversary (or a messaging app) may apply to a leaked photo."""
import numpy as np, cv2

def apply_post(img, kind, p):
    if kind == "rotate":                       # arbitrary in-plane rotation, canvas expanded
        h, w = img.shape[:2]; M = cv2.getRotationMatrix2D((w / 2, h / 2), p, 1.0)
        c, s = abs(M[0, 0]), abs(M[0, 1]); nw, nh = int(h * s + w * c), int(h * c + w * s)
        M[0, 2] += nw / 2 - w / 2; M[1, 2] += nh / 2 - h / 2
        return cv2.warpAffine(img, M, (nw, nh), flags=cv2.INTER_CUBIC, borderValue=55)
    if kind == "rot90":
        return np.ascontiguousarray(np.rot90(img, int(p) // 90))
    if kind == "rescale":                      # shrink by factor p then enlarge back (lossy re-sampling)
        small = cv2.resize(img, None, fx=p, fy=p, interpolation=cv2.INTER_AREA)
        return cv2.resize(small, (img.shape[1], img.shape[0]), interpolation=cv2.INTER_CUBIC)
    if kind == "jpeg":
        return cv2.imdecode(cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, int(p)])[1], 0)
    if kind == "median":
        return cv2.medianBlur(img, int(p))
    if kind == "unsharp":
        b = cv2.GaussianBlur(img, (0, 0), 2.0); return cv2.addWeighted(img, 1 + p, b, -p, 0)
    if kind == "contrast":
        return np.clip((img.astype(np.float32) - 128) * p + 128, 0, 255).astype(np.uint8)
    if kind == "whatsapp":                     # forwarded p times: each hop re-compresses (quality drifts a little between phones)
        for i in range(int(p)):
            f = min(1.0, (1600 if i % 2 == 0 else 1280) / max(img.shape[:2]))
            if f < 1: img = cv2.resize(img, None, fx=f, fy=f, interpolation=cv2.INTER_AREA)
            img = cv2.imdecode(cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 72 - 3 * (i % 3)])[1], 0)
        return img
    if kind == "screenshot":                   # shown on a phone screen p px wide, captured, then sent on
        f = p / img.shape[1]; img = cv2.resize(img, None, fx=f, fy=f, interpolation=cv2.INTER_AREA if f < 1 else cv2.INTER_CUBIC)
        return apply_post(img, "jpeg", 75)
    raise ValueError(kind)

def photocopy(page, rng, generations=1, scale=4.0):
    """Page raster after `generations` of photocopying: scan blur, small scale / skew error, toner threshold, speckle."""
    h, w = page.shape
    for _ in range(generations):
        M = cv2.getRotationMatrix2D((w / 2, h / 2), float(rng.uniform(-0.5, 0.5)), float(rng.uniform(0.985, 1.015)))
        g = cv2.warpAffine(cv2.GaussianBlur(page, (0, 0), 0.18 * scale), M, (w, h), flags=cv2.INTER_CUBIC, borderValue=255).astype(np.float32)
        g += rng.normal(0, 14, g.shape).astype(np.float32)
        page = cv2.GaussianBlur(np.where(g > rng.uniform(120, 160), 255, 0).astype(np.uint8), (0, 0), 0.5)
    return page
