"""Figures for the LeakTrace paper. Numbers are copied from docs/LeakTrace_report.pdf
(E3 exact-crop rerun, E6, E7b). Run: python paper/figs.py"""
from math import sqrt
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = Path(__file__).parent
plt.rcParams.update({"font.family": "serif", "font.size": 8, "axes.linewidth": .6,
                     "xtick.major.width": .6, "ytick.major.width": .6, "legend.frameon": False})


def wilson(k, n, z=1.96):
    p = k / n
    c = (p + z * z / (2 * n)) / (1 + z * z / n)
    h = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return p, p - c + h, c + h - p  # point, lower and upper error lengths (asymmetric)


def series(ax, x, ks, n, **kw):
    pts = [wilson(k, n) for k in ks]
    ax.errorbar(x, [100 * p for p, *_ in pts], yerr=[[100 * lo for _, lo, _ in pts], [100 * hi for *_, hi in pts]],
                capsize=1.5, lw=1, ms=3.5, elinewidth=.6, **kw)


# Fig. 2: partial leaks. (a) one crop vs visible lines, (b) several crops of one copy.
fig, (a, b) = plt.subplots(1, 2, figsize=(3.5, 1.75), constrained_layout=True)
lines = [1, 2, 3, 4, 6, 8, 12, 20]
series(a, lines, [0, 1, 24, 30, 30, 30, 30, 30], 30, marker="o", label="phone")
series(a, lines, [0, 0, 3, 16, 22, 26, 30, 30], 30, marker="s", ls="--", label="low-res.")
a.set(xscale="log", xticks=lines, xticklabels=lines, xlabel="visible text lines", ylabel="correct and accepted (%)",
      ylim=(-5, 105), title="(a) one crop", )
a.legend(loc="lower right", fontsize=6.5, handlelength=1.4, borderaxespad=.3)
k = [1, 2, 3, 4]
series(b, k, [1, 16, 23, 24], 24, marker="o", label="2 lines, phone")
series(b, k, [13, 24, 24, 24], 24, marker="^", label="3 lines, phone")
series(b, k, [8, 16, 18, 21], 24, marker="s", ls="--", label="4 lines, low-res.")
b.set(xticks=k, xlabel="crops combined", ylim=(-5, 105), title="(b) several crops")
b.legend(loc="lower right", fontsize=6.5, handlelength=1.6)
for ax in (a, b):
    ax.title.set_size(8)
    ax.grid(alpha=.25, lw=.4)
fig.savefig(OUT / "fig_partial.pdf")

# Fig. 3: false-match calibration on 99,425 innocent checks.
fig, ax = plt.subplots(figsize=(3.5, 1.9), constrained_layout=True)
allowed = [.05, .01, .001, .0001]
observed = [.045813, .009163, .000785, .000050]
ax.plot([5e-5, .1], [5e-5, .1], color="0.6", lw=.8, ls=":", label="observed = allowed")
ax.plot(allowed, observed, "o-", lw=1, ms=3.5, label="observed (99,425 checks)")
for x, y, n in zip(allowed, observed, [4555, 911, 78, 5]):
    ax.annotate(f"{n}", (x, y), textcoords="offset points", xytext=(4, -9), fontsize=6.5)
ax.set(xscale="log", yscale="log", xlabel=r"allowed family-wise rate $\alpha$", ylabel="observed false-match rate")
ax.grid(alpha=.25, lw=.4, which="both")
ax.legend(loc="upper left", fontsize=6.5)
fig.savefig(OUT / "fig_calibration.pdf")
print("wrote", *sorted(p.name for p in OUT.glob("fig_*.pdf")))
