#!/usr/bin/env python3
"""Does the order-2 lake-at-rest growth depend on CFL or strip width?
Run from suites/analytical/swashes with OPENSWMM_EXE set. Sequential runs,
caffeinate/nice, THREADS 3, cpu backend. Usage: [bed] [scheme] [nx] [cfl] [W2d]
tuples are listed in RUNS."""
from __future__ import annotations

import csv
import dataclasses
import os
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[3]))
sys.path.insert(0, str(HERE.parents[5]))
from swasheslib import convergence2d as cv, gen2d          # noqa: E402
from swasheslib.casespec import SolverSpec                 # noqa: E402
from swasheslib.genrefs import case_by_id                  # noqa: E402
from harness.readers import Surface2DOutput                # noqa: E402

ETA0 = 0.5
# (bed, scheme, nx, cfl, W2d)
RUNS = [("flat", "o2", 25, 0.4, 2.0), ("flat", "o2", 25, 0.25, 2.0),
        ("flat", "o2", 25, 0.1, 2.0), ("flat", "o2", 25, 0.5, 10.0)]
if len(sys.argv) > 1 and sys.argv[1] == "extra":
    cfl = float(sys.argv[2])
    RUNS = [("immersed", "o2", 25, cfl, 2.0), ("immersed", "o2", 100, cfl, 2.0)]


def deck(bed, scheme, nx, cfl, w):
    case = case_by_id("lake-at-rest-immersed")
    if bed == "flat":
        case = dataclasses.replace(case, z=lambda x: np.zeros_like(x),
                                   h0=lambda x: ETA0 + 0.0 * x)
    case = dataclasses.replace(case, nx=nx, report_step=1.0, W2d=w)
    o = dict(cv.SCHEMES[scheme]); o["CFL_NUMBER"] = f"{cfl:g}"
    sol = SolverSpec(id="c", dim=2, exe="refact", opts_2d=o)
    t = gen2d.build_inp(case, sol, "surface.h5")
    return re.sub(r"(?m)^THREADS\s+\d+\s*$", "THREADS              3", t)


def main():
    out = HERE / ("results_extra.csv" if RUNS[0][0] == "immersed"
                  else "results.csv")
    rows = []
    for bed, sch, nx, cfl, w in RUNS:
        d = HERE / f"{bed}_{sch}_nx{nx}_cfl{cfl:g}_W{w:g}"
        d.mkdir(exist_ok=True)
        (d / "model.inp").write_text(deck(bed, sch, nx, cfl, w),
                                     encoding="utf-8")
        subprocess.run(["caffeinate", "-i", "nice", "-n", "10",
                        os.environ["OPENSWMM_EXE"], "model.inp", "model.rpt",
                        "model.out"], cwd=d, capture_output=True, check=True,
                       env=dict(os.environ, OPENSWMM_2D_BACKEND="cpu"))
        with Surface2DOutput(d / "surface.h5") as s:
            t = cv.elapsed_seconds(s.times)
            fz, dep = s.face_z, s.face_series("depth")
            vx, vy = s.face_series("vx"), s.face_series("vy")
        (d / "surface.h5").unlink(); (d / "model.out").unlink()
        wet = dep > 0
        dev = np.where(wet, np.abs(fz + dep - ETA0), 0.0).max(axis=1)
        spd = np.where(wet, np.hypot(vx, vy), 0.0).max(axis=1)
        rpt = (d / "model.rpt").read_text(encoding="utf-8", errors="replace")
        steps = re.search(r"Internal Steps \.+\s+(\d+)", rpt)
        note = " | ".join(l.strip() for l in rpt.splitlines()
                          if re.search(r"CFL|reduced to 0\.5|fallback", l, re.I))
        for tq in (10.0, 100.0, 200.0):
            p = int(np.argmin(np.abs(t - tq)))
            rows.append([bed, sch, nx, cfl, w, tq, float(t[p]), float(dev[p]),
                         float(spd[p]), steps.group(1) if steps else "", note])
        print(bed, nx, cfl, w, "done", flush=True)
    with open(out, "w", newline="", encoding="utf-8") as f:
        wr = csv.writer(f)
        wr.writerow(["bed", "scheme", "nx", "cfl", "W2d_m", "t_req_s",
                     "t_out_s", "max_abs_eta_dev_m", "max_speed_ms",
                     "internal_steps", "rpt_cfl_notes"])
        wr.writerows(rows)
    for r in rows:
        print(*[("%.3g" % v if isinstance(v, float) else v) for v in r[:10]])


if __name__ == "__main__":
    main()
