#!/usr/bin/env python3
"""Recheck of Finding 2 (order-2 lake at rest) on another engine build.

Same decks as ../lake_o2_checks.py (flat / immersed bump, o1 / o2, nx 25 and
100, CFL 0.5, 200 s, 1 s output) plus the two order-2 nx 25 decks rerun with
OPENSWMM_2D_MUSCL_OFF=1. Point OPENSWMM_EXE and OPENSWMM_ENGINE_DIR at the
build under test, then from suites/analytical/swashes:
    python reports/convergence_2d/findings/tip_recheck/tip_recheck.py [out_dir_name]
(out_dir_name: a sibling folder of this one, default this folder.)
Runs are sequential, caffeinate/nice, THREADS 3, cpu backend. Writes
results.csv here and keeps deck, engine report and stderr per run.
"""
from __future__ import annotations

import csv
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[3]))
sys.path.insert(0, str(HERE.parent))
from swasheslib import convergence2d as cv                  # noqa: E402
from harness.readers import Surface2DOutput                # noqa: E402
import lake_o2_checks as lk                                 # noqa: E402

RUNS = [(kind, scheme, nx, {}) for kind in ("flat", "immersed")
        for scheme in ("o1", "o2") for nx in (25, 100)]
RUNS += [(kind, "o2", 25, {"OPENSWMM_2D_MUSCL_OFF": "1"})
         for kind in ("flat", "immersed")]
TIMES = (1.0, 10.0, 100.0, 200.0)


def main() -> int:
    global HERE
    if len(sys.argv) > 1:
        HERE = HERE.parent / sys.argv[1]
        HERE.mkdir(exist_ok=True)
    commit = cv._engine_commit()
    rows = []
    for kind, scheme, nx, env in RUNS:
        name = f"lake_{kind}_{scheme}_nx{nx}" + ("_muscloff" if env else "")
        d = HERE / name
        d.mkdir(exist_ok=True)
        (d / "model.inp").write_text(lk.deck(kind, scheme, nx), encoding="utf-8")
        res = cv.run_engine(d, env_extra=env)
        if res["returncode"] != 0 or not (d / "surface.h5").exists():
            rows.append([commit, name, kind, scheme, nx, bool(env), "", "", "",
                         "", res["wall_s"], f"FAILED rc={res['returncode']}"])
            print(name, "FAILED", res["stderr_tail"], flush=True)
            continue
        with Surface2DOutput(d / "surface.h5") as s:
            t = cv.elapsed_seconds(s.times)
            fz, dep = s.face_z, s.face_series("depth")
            vx, vy = s.face_series("vx"), s.face_series("vy")
        (d / "surface.h5").unlink()
        (d / "model.out").unlink(missing_ok=True)
        wet = dep > 0
        dev = np.where(wet, np.abs(fz + dep - lk.ETA0), 0.0).max(axis=1)
        spd = np.where(wet, np.hypot(vx, vy), 0.0).max(axis=1)
        for tq in TIMES:
            p = int(np.argmin(np.abs(t - tq)))
            rows.append([commit, name, kind, scheme, nx, bool(env), tq,
                         float(t[p]), float(dev[p]), float(spd[p]),
                         res["wall_s"], "ok"])
        print(name, "ok", "dev(200s)=%.3g" % dev[-1], flush=True)
        time.sleep(10)
    with open(HERE / "results.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["engine_commit", "run", "bed", "scheme", "nx", "muscl_off",
                    "t_req_s", "t_out_s", "max_abs_eta_dev_m", "max_speed_ms",
                    "wall_s", "status"])
        w.writerows(rows)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
