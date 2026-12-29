#!/usr/bin/env python3
"""Does naming ORDER2_TIME_SCHEME change the order-2 study results?
Runs thacker-planar-2d at order 2 on the three coarsest levels, once with the
study deck as generated (ORDER2_TIME_SCHEME HANCOCK) and once with RK2, and
compares the L1 depth error at the final compare time with the value stored in
reports/convergence_2d_4eb5ff84/errors.csv (decks that named no scheme).
Run from suites/analytical/swashes with OPENSWMM_EXE / OPENSWMM_ENGINE_DIR set
to the build under test. Writes results.csv and keeps deck + per-level
errors.csv here; one run at a time, THREADS 3."""
import csv, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
SUITE = HERE.parents[3]
sys.path[:0] = [str(SUITE), str(SUITE.parents[2])]
from swasheslib import convergence2d as cv                 # noqa: E402

CID, LEVELS = "thacker-planar-2d", (40, 80, 160)
KEY = ("h", "all", "L1")


def final_l1(path, nx):
    """L1 depth error over all cells at the last compare time."""
    with open(path, newline="", encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f)
                if (r["case"], r["scheme"], int(r["nx"])) == (CID, "o2", nx)
                and (r["variable"], r["mask"], r["norm"]) == KEY]
    return float(max(rows, key=lambda r: float(r["t_cmp_s"]))["value"])


stored = SUITE / "reports" / "convergence_2d_4eb5ff84" / "errors.csv"
out = []
for name, extra in (("hancock", None), ("rk2", {"ORDER2_TIME_SCHEME": "RK2"})):
    for nx in LEVELS:
        d = HERE / f"o2_{name}_nx{nx}"
        d.mkdir(exist_ok=True)
        case_n, text = cv.build_level(CID, "o2", nx, extra)
        (d / "model.inp").write_text(text, encoding="utf-8")
        res = cv.run_engine(d)
        assert res["returncode"] == 0, res["stderr_tail"]
        cv.analyse_h5(case_n, d / "surface.h5", d)
        for junk in ("surface.h5", "model.out", "extract.npz"):
            (d / junk).unlink(missing_ok=True)
        e, ref = final_l1(d / "errors.csv", nx), final_l1(stored, nx)
        out.append([cv._engine_commit(), name, nx, f"{e:.12e}", f"{ref:.12e}",
                    f"{e / ref - 1.0:+.6f}", res["wall_s"]])
        print(out[-1], flush=True)
with open(HERE / "results.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(["engine_commit", "time_scheme", "nx", "L1_h_final",
                "L1_h_final_stored_4eb5ff84", "rel_diff_vs_stored", "wall_s"])
    w.writerows(out)
