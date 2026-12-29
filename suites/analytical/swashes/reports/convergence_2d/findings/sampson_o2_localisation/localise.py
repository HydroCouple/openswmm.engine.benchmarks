#!/usr/bin/env python3
"""Where does the Sampson o2 error sit? o2 nx=180, FLOAT64, output every 10 s.
For each frame: the cell of max |hv| and the cell of max |eta error|
(numerical eta - analytic eta; analytic eta = bed where analytically dry):
its depth, its distance to the nearer ANALYTIC shoreline (in dx) and its
depth relative to 10*DRY_DEPTH (engine default DRY_DEPTH 1e-3 m).
Run from suites/analytical/swashes with OPENSWMM_EXE set. surface.h5 is kept
until analysed, then deleted."""
from __future__ import annotations

import csv
import dataclasses
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[3]))
sys.path.insert(0, str(HERE.parents[5]))
from swasheslib import analytic as an                       # noqa: E402
from swasheslib import convergence2d as cv                  # noqa: E402
from swasheslib.genrefs import case_by_id                   # noqa: E402
from harness.readers import Surface2DOutput                 # noqa: E402

DRY = 1.0e-3


def main():
    case = dataclasses.replace(case_by_id("sampson-canal-2d"), nx=180,
                               report_step=10.0)
    d = HERE / "o2_nx180"
    d.mkdir(exist_ok=True)
    (d / "model.inp").write_text(cv.deck_text(case, "o2"), encoding="utf-8")
    res = cv.run_engine(d)
    with Surface2DOutput(d / "surface.h5") as s:
        t = cv.elapsed_seconds(s.times)
        fx, fy, fz = s.face_x, s.face_y, s.face_z
        dep, vx, vy = (s.face_series(k) for k in ("depth", "vx", "vy"))
    dx = case.L / case.nx
    rows = []
    for p, tp in enumerate(t):
        h_an, u_an, _, z_an = cv.analytic_at(case, fx, fy, float(tp))
        wet_an = h_an > 0
        eta_an = np.where(wet_an, h_an + z_an - fz + fz, fz)
        eta_err = np.abs(fz + dep[p] - eta_an)
        hv = np.abs(dep[p] * vy[p])
        xl, xr = an.sampson_shore(float(tp), tau=0.0)
        dist = np.minimum(np.abs(fx - xl), np.abs(fx - xr)) / dx
        row = [float(tp), float(np.abs(u_an[wet_an]).max()) if wet_an.any() else 0.0]
        for arr in (hv, eta_err):
            i = int(np.argmax(arr))
            row += [float(arr[i]), float(dep[p, i]), float(dep[p, i] / (10 * DRY)),
                    float(fx[i]), float(dist[i]), bool(wet_an[i])]
        rows.append(row)
    (d / "surface.h5").unlink()
    (d / "model.out").unlink()
    hdr = ["t_s", "max_abs_u_analytic_ms"]
    for nm in ("hv", "eta_err"):
        hdr += [f"max_{nm}", f"{nm}_cell_depth_m", f"{nm}_cell_depth_over_10DRY",
                f"{nm}_cell_x_m", f"{nm}_cell_dist_to_analytic_shore_dx",
                f"{nm}_cell_analytic_wet"]
    with open(HERE / "localisation.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(hdr)
        w.writerows(rows)
    def col(n): return np.array([r[hdr.index(n)] for r in rows], dtype=float)
    for nm in ("hv", "eta_err"):
        dd = col(f"{nm}_cell_depth_over_10DRY")
        di = col(f"{nm}_cell_dist_to_analytic_shore_dx")
        mx = col(f"max_{nm}")
        big = mx >= 0.1 * mx.max()
        print(nm, "frames", len(rows), "| argmax cell depth < 10*DRY in",
              int((dd < 1).sum()), "frames; <100*DRY in", int((dd < 10).sum()),
              "| frames in the top decade of the peak value:", int(big.sum()),
              "of which depth<10DRY:", int((dd[big] < 1).sum()),
              "| median dist to analytic shoreline (dx):", float(np.median(di)),
              "| median dist in top-decade frames:", float(np.median(di[big])))
    print("wall", res["wall_s"])


if __name__ == "__main__":
    main()
