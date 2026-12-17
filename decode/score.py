"""Scoring, exact p-values, accept/reject, collusion candidate set."""
from __future__ import annotations
import numpy as np

def scores(bank, r_gap, q_gap, r_line, q_line, w_line=1.0, use_gap=True, use_line=True):
    """T(c) = sum_j q_j s_j(c) r_j / sum_j q_j  over visible marked positions (both channels)."""
    num = np.zeros(len(bank.centre_ids), np.float64); den = 0.0
    if use_gap:
        ig = np.nonzero(q_gap > 0)[0]
        if len(ig):
            num += bank.S_gap[:, ig].astype(np.float32) @ (q_gap[ig] * r_gap[ig]).astype(np.float32)
            den += q_gap[ig].sum()
    if use_line:
        il = np.nonzero(q_line > 0)[0]
        if len(il):
            num += w_line * (bank.S_line[:, il].astype(np.float32) @ (q_line[il] * r_line[il]).astype(np.float32))
            den += w_line * q_line[il].sum()
    return (num / den if den > 0 else num), den

def bit_amplitudes(bank, r_gap, q_gap, r_line, q_line, w_line=1.0, use_gap=True, use_line=True):
    """Total influence of each independent keyed bit on the numerator of T.  Both positions of a pair share one bit."""
    out = []
    for use, pair, sgn, v in ((use_gap, bank.gap_pair, bank.gap_sgn, q_gap * r_gap), (use_line, bank.line_pair, bank.line_sgn, w_line * q_line * r_line)):
        m = pair >= 0
        if use and m.any():
            out.append(np.bincount(pair[m], weights=(sgn * v)[m]))
    a = np.abs(np.concatenate(out)) if out else np.zeros(0)
    return a[a > 1e-12]

def tail_prob(a, t, grid=2 ** 16):
    """P( sum_b s_b a_b >= t ) for independent fair signs s_b: an upper bound that is tight to the grid resolution.

    This is the chance that a centre whose copy was NOT photographed reaches score t on these very measurements: its keyed
    signs are independent of the photo.  Computed by dynamic programming over all sign patterns, so there is no sampling
    and no bell-curve extrapolation.  Amplitudes are rounded to a grid and t is lowered by the largest possible rounding error."""
    t = np.atleast_1d(np.asarray(t, float)); a = np.asarray(a, float); n = len(a)
    if n == 0 or a.sum() <= 0:
        return np.ones(len(t))
    h = a.sum() / grid
    k = np.rint(a / h).astype(int); tot = int(k.sum())
    pmf = np.zeros(tot + 1); pmf[0] = 1.0; hi = 0          # pmf over m = sum of k_b with s_b = +1;  sum s_b k_b = 2m - tot
    for kb in k:
        new = 0.5 * pmf[:hi + kb + 1]; new[kb:] += 0.5 * pmf[:hi + 1]
        hi += kb; pmf[:hi + 1] = new
    tail = np.append(np.cumsum(pmf[::-1])[::-1], 0.0)
    m = np.ceil(((t / h - n / 2 - 1e-3) + tot) / 2).astype(int)
    return np.minimum(tail[np.clip(m, 0, tot + 1)], 1.0)

def decide(T, den, amps, alpha, min_den=0.0):
    """Accept the best centre only if N * p < alpha (Bonferroni over the N listed centres)."""
    N = len(T)
    sd = float(np.sqrt((amps ** 2).sum()) / den) if den > 0 and len(amps) else 1.0
    p = tail_prob(amps, T * den) if den > 0 else np.ones(N)
    order = np.argsort(-T)
    b = int(order[0]); s = int(order[1]) if N > 1 else b
    p_best = float(min(1.0, N * p[b]))
    return dict(best=b, second=s, T_best=float(T[b]), T_second=float(T[s]), z_best=float(T[b] / sd),
                margin_z=float((T[b] - T[s]) / sd), p_best=p_best, accept=bool(p_best < alpha and den >= min_den),
                sigma_null=sd, candidates=[int(i) for i in order[:6] if N * p[i] < alpha])

def odds_text(p):
    """Plain wording of the family-wise p-value.  Capped: beyond one in a million the model, not the arithmetic, is the limit."""
    if p <= 1e-6:
        return "less than 1 in 1,000,000"
    if p > 0.1:
        return "more than 1 in 10"
    return f"less than 1 in {int(1 / p):,}"

# ---- copies mixed line by line ------------------------------------------------------------------
def line_sources(bank, r_gap, q_gap, accepted, alpha, rounds=4, explained_at=0.8, claim_at=0.6):
    """Look for further source copies after `accepted` centres (indices) have been established, using the gap channel only.

    Lines already explained by a found centre are set aside and every centre is tested again on the remaining lines.  Which lines
    remain depends only on the photo and on the found centres' signs, and these are independent of an uninvolved centre's signs, so
    the exact p-value stays valid for it.  Each extra round uses alpha / rounds.
    -> (indices of all sources, {index: number of text lines that fit it best})"""
    m = np.nonzero(bank.gap_pair >= 0)[0]
    nb = int(bank.gap_pair.max()) + 1 if len(m) else 0
    A = np.bincount(bank.gap_pair[m], weights=(bank.gap_sgn * q_gap * r_gap)[m], minlength=nb)
    first = np.full(nb, -1); first[bank.gap_pair[m][::-1]] = m[::-1]          # first position of each bit carries its sign
    live = np.nonzero(np.abs(A) > 1e-12)[0]; found = list(accepted)
    if not len(live): return found, {}
    A = A[live]; B = bank.S_gap[:, first[live]].astype(np.float32)
    _, line = np.unique([bank.gap_ids[j][0] * 10000 + bank.gap_ids[j][1] for j in first[live]], return_inverse=True)
    weight = np.bincount(line, weights=np.abs(A))
    fit = lambda c: np.bincount(line, weights=B[c] * A) / weight
    for _ in range(rounds):
        rest = ~np.any([fit(c) >= explained_at for c in found], axis=0)[line]
        a = A * rest
        if not rest.any(): break
        p = tail_prob(np.abs(a[rest]), B @ a.astype(np.float32)); p[found] = 1.0
        c = int(np.argmin(p))
        if len(p) * p[c] >= alpha / rounds: break
        found.append(c)
    F = np.array([fit(c) for c in found]); win = F.argmax(0); good = F.max(0) >= claim_at
    return found, {c: int((good & (win == i)).sum()) for i, c in enumerate(found)}
