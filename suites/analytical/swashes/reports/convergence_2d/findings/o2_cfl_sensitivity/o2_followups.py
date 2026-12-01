#!/usr/bin/env python3
"""Follow-up o2 lake-at-rest experiments with the corrected deck settings
(17-digit INIT_DEPTH/z, OUTPUT_PRECISION FLOAT64): MUSCL off (reconstruction
disabled, SSP-RK2 kept), CFL 0.4/0.25/0.1/0.5 on the bump bed, and flat-bed
CFL 0.1 to 1000 s. Run from suites/analytical/swashes with OPENSWMM_EXE set.
Sequential engine runs (caffeinate/nice, THREADS 3, cpu backend).
Output: results_followups.csv and fu_<name>/ folders."""
from __future__ import annotations

import csv
import dataclasses
import os
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[3]))
sys.path.insert(0, str(HERE.parents[5]))
from swasheslib import convergence2d as cv                  # noqa: E402
from swasheslib.genrefs import case_by_id                   # noqa: E402
from harness.readers import Surface2DOutput                 # noqa: E402

ETA0 = 0.5
# name, bed, nx, cfl, t_end, extra env
RUNS = [
    ("flat_cfl0.5_base", "flat", 25, 0.5, 200.0, {}),
    ("flat_cfl0.5_muscloff", "flat", 25, 0.5, 200.0,
     {"OPENSWMM_2D_MUSCL_OFF": "1"}),
    ("immersed_cfl0.5_base", "immersed", 25, 0.5, 200.0, {}),
    ("immersed_cfl0.5_muscloff", "immersed", 25, 0.5, 200.0,
     {"OPENSWMM_2D_MUSCL_OFF": "1"}),
    ("immersed_cfl0.4", "immersed", 25, 0.4, 200.0, {}),
    ("immersed_cfl0.25", "immersed", 25, 0.25, 200.0, {}),
    ("immersed_cfl0.1", "immersed", 25, 0.1, 200.0, {}),
    ("flat_cfl0.1_1000s", "flat", 25, 0.1, 1000.0, {}),
]


def main():
    rows = []
    for name, bed, nx, cfl, t_end, env in RUNS:
        case = case_by_id("lake-at-rest-immersed")
        if bed == "flat":
            case = dataclasses.replace(case, z=lambda x: np.zeros_like(x),
                                       h0=lambda x: ETA0 + 0.0 * x)
        case = dataclasses.replace(case, nx=nx, report_step=1.0, t_end=t_end)
        d = HERE / f"fu_{name}"
        d.mkdir(exist_ok=True)
        (d / "model.inp").write_text(
            cv.deck_text(case, "o2", {"CFL_NUMBER": f"{cfl:g}"}),
            encoding="utf-8")
        res = cv.run_engine(d, env)
        with Surface2DOutput(d / "surface.h5") as s:
            t = cv.elapsed_seconds(s.times)
            fz, dep = s.face_z, s.face_series("depth")
            vx, vy = s.face_series("vx"), s.face_series("vy")
        (d / "surface.h5").unlink()
        (d / "model.out").unlink()
        wet = dep > 0
        dev = np.where(wet, np.abs(fz + dep - ETA0), 0.0).max(axis=1)
        spd = np.where(wet, np.hypot(vx, vy), 0.0).max(axis=1)
        rpt = cv.parse_rpt(d / "model_rpt.txt")

        def first(th):
            i = np.nonzero(dev > th)[0]
            return float(t[i[0]]) if i.size else ""
        for tq in (10.0, 100.0, 200.0, 500.0, 1000.0):
            if tq > t_end:
                continue
            p = int(np.argmin(np.abs(t - tq)))
            rows.append([name, bed, nx, cfl, t_end, ",".join(env), tq,
                         float(dev[p]), float(spd[p]), first(1e-8), first(1e-3),
                         rpt.get("steps", ""), res["wall_s"],
                         res["stderr_notes"]])
        print(name, "done", flush=True)
    with open(HERE / "results_followups.csv", "w", newline="",
              encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["run", "bed", "nx", "cfl", "t_end_s", "env", "t_s",
                    "max_abs_eta_dev_m", "max_speed_ms", "first_t_dev_gt_1e-8",
                    "first_t_dev_gt_1e-3", "internal_steps", "wall_s",
                    "stderr_notes"])
        w.writerows(rows)
    for r in rows:
        print(*[("%.3g" % v if isinstance(v, float) else v) for v in r[:11]])


if __name__ == "__main__":
    main()
