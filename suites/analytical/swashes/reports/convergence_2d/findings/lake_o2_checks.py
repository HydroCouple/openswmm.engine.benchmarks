#!/usr/bin/env python3
"""Discriminating checks for the order-2 lake-at-rest imbalance.
(a) flat-bed lake (z = 0, eta = 0.5) under o1/o2; (b) lake-at-rest-immersed
under o1/o2 sampled every 1 s (so t = 1, 10, 200 s are all present).
Run from suites/analytical/swashes with OPENSWMM_EXE set:
    python reports/convergence_2d/findings/lake_o2_checks.py
Engine runs are sequential, caffeinate/nice, THREADS 3, cpu backend."""
from __future__ import annotations

import csv
import dataclasses
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from swasheslib import convergence2d as cv                  # noqa: E402
from swasheslib.genrefs import case_by_id                  # noqa: E402
from harness.readers import Surface2DOutput                # noqa: E402

ETA0 = 0.5
OUT = HERE / "lake_o2_checks.csv"


def deck(kind, scheme, nx):
    case = case_by_id("lake-at-rest-immersed")
    if kind == "flat":
        case = dataclasses.replace(
            case, z=lambda x: np.zeros_like(x),
            h0=lambda x: ETA0 + 0.0 * x)
    case = dataclasses.replace(case, nx=nx, report_step=1.0)
    # 17-digit INIT_DEPTH / vertex z and FLOAT64 output (convergence2d.deck_text)
    return cv.deck_text(case, scheme)


def main():
    rows = []
    for kind in ("flat", "immersed"):
        for scheme in ("o1", "o2"):
            for nx in (25, 100):
                d = HERE / f"lake_{kind}_{scheme}_nx{nx}"
                d.mkdir(exist_ok=True)
                (d / "model.inp").write_text(deck(kind, scheme, nx),
                                             encoding="utf-8")
                cv.run_engine(d)
                with Surface2DOutput(d / "surface.h5") as s:
                    t = cv.elapsed_seconds(s.times)
                    fz, dep = s.face_z, s.face_series("depth")
                    vx, vy = s.face_series("vx"), s.face_series("vy")
                (d / "surface.h5").unlink()
                (d / "model.out").unlink()
                wet = dep > 0
                dev = np.where(wet, np.abs(fz + dep - ETA0), 0.0).max(axis=1)
                spd = np.where(wet, np.hypot(vx, vy), 0.0).max(axis=1)
                for tq in (1.0, 10.0, 100.0, 200.0):
                    p = int(np.argmin(np.abs(t - tq)))
                    rows.append([kind, scheme, nx, tq, float(t[p]),
                                 float(dev[p]), float(spd[p])])
                print(kind, scheme, nx, "done", flush=True)
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["bed", "scheme", "nx", "t_req_s", "t_out_s",
                    "max_abs_eta_dev_m", "max_speed_ms"])
        w.writerows(rows)
    for r in rows:
        print(*[("%.3g" % v if isinstance(v, float) else v) for v in r])


if __name__ == "__main__":
    main()
