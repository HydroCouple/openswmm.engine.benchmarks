#!/usr/bin/env python3
"""Plain-language picture of the leftover emerged-bump case (issue 228).
Reads the kept 200 s fields of the 57ca5975 rerun; writes emerged_explainer.png here.
Run from suites/analytical/swashes."""
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
LV = HERE.parents[3] / "convergence_2d_57ca5975" / "levels" / "lake-at-rest-emerged"
ETA0 = 0.1

def load(lv):
    z = np.load(LV / lv / "extract.npz")
    x, bed, d = z["face_x"], z["face_z"], z["depth"][-1]
    spd = np.hypot(z["vx"][-1], z["vy"][-1])
    wet = d > 1e-6
    return x, bed, d, spd, wet

fig, ax = plt.subplots(3, 1, figsize=(8, 8.5), sharex=True)
xs = np.linspace(0, 25, 1001)
bed = np.where((xs > 8) & (xs < 12), 0.2 - 0.05 * (xs - 10) ** 2, 0.0)
ax[0].fill_between(xs, 0, bed, color="#b9a58a", label="bed (bump)")
ax[0].fill_between(xs, bed, np.maximum(bed, ETA0), color="#9cc4e4", label="still water, level 0.1 m")
x, b, d, s, w = load("o2_nx50")
ax[0].plot(x[w], (b + d)[w], ".", ms=3, color="#c0392b", label="simulated surface at 200 s (refined setting, 0.5 m cells)")
ax[0].set_ylabel("height (m)"); ax[0].set_ylim(0, 0.25)
ax[0].set_title("Side view: a pond with an island; nothing should ever move")
ax[0].legend(loc="upper right", fontsize=8)
for lv, c, lab in (("o2_nx25", "#7f8c8d", "1 m cells"), ("o2_nx50", "#c0392b", "0.5 m cells"),
                   ("o2_nx100", "#2471a3", "0.25 m cells")):
    x, b, d, s, w = load(lv)
    ax[1].plot(x[w], 1000 * (b + d - ETA0)[w], ".", ms=3, color=c, label=lab)
    ax[2].plot(x[w], s[w], ".", ms=3, color=c, label=lab)
ax[1].set_ylabel("surface error (mm)"); ax[1].axhline(0, color="k", lw=0.5)
ax[1].set_title("Water-surface error at 200 s, refined setting (should be 0)")
ax[1].legend(fontsize=8)
ax[2].set_ylabel("water speed (m/s)"); ax[2].set_xlabel("distance along the strip (m)")
ax[2].set_title("Water speed at 200 s, refined setting (should be 0)")
fig.tight_layout(); fig.savefig(HERE / "emerged_explainer.png", dpi=130)
for lv in ("o2_nx25", "o2_nx50", "o2_nx100"):
    x, b, d, s, w = load(lv)
    i = np.argmax(np.abs(b + d - ETA0) * w); j = np.argmax(s * w)
    print(lv, "max dev %.3g m at x=%.2f" % (abs(b + d - ETA0)[i], x[i]), "max speed %.3g at x=%.2f" % (s[j], x[j]), "wet", w.sum())
