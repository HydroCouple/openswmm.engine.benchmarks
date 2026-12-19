#!/usr/bin/env python3
"""Before/after grades for the two suite Thacker 2D cells when gen2d._step
stops writing a bare decimal REPORT_STEP (read by the engine as hours).

  python regrade_thacker.py before   # old token ("0.25"), existing baselines
  python regrade_thacker.py after    # fixed token ("0:00:00.25"), existing baselines
  python regrade_thacker.py pinned   # fixed token, after `pin-baseline`

Each mode runs the suite's own cell (runcase.run_cell, solver 2d-explicit),
appends one row per case to regrade.csv and keeps the deck, engine report and
extracted profiles under regrade/<mode>/<case>/. Run from anywhere with
OPENSWMM_EXE set (see results/y0-bench/env.sh).
"""
from __future__ import annotations

import csv
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SUITE = HERE.parents[3]
sys.path[:0] = [str(SUITE), str(SUITE.parents[2])]

from swasheslib import config, gen2d, runcase  # noqa: E402
from swasheslib.genrefs import case_by_id  # noqa: E402
from swasheslib.solvers import SOLVERS  # noqa: E402
from harness.readers import Surface2DOutput  # noqa: E402

CASES = ("thacker-radial-2d", "thacker-planar-2d")
SOLVER = next(s for s in SOLVERS if s.id == "2d-explicit")
COLS = ["mode", "case", "report_step_token", "frames", "first_frame_s",
        "last_frame_s", "extracted_times_s", "verdict", "analytic_l1_h",
        "analytic_linf_h", "baseline_l1_h", "baseline_linf_h", "mass_pct",
        "wall_s", "reasons"]


def _old_step(seconds: float) -> str:
    """gen2d._step as it was before the fix."""
    if abs(seconds - round(seconds)) < 1e-9:
        return gen2d._hms(seconds)
    return f"{seconds:g}"


def main(mode: str) -> int:
    if mode == "before":
        gen2d._step = _old_step
    rows = []
    for cid in CASES:
        case = case_by_id(cid)
        cell = runcase.run_cell(case, SOLVER, force=True)
        d = config.RUNS_DIR / cid / SOLVER.id
        with Surface2DOutput(d / "surface.h5") as srf:
            days = [float(t) for t in srf.times]
        step = (days[1] - days[0]) * 86400.0 if len(days) > 1 else 0.0
        elapsed = [(t - days[0]) * 86400.0 + step for t in days]
        ext = sorted({ln.split(",")[0] for ln in
                      (d / "extracted.csv").read_text(encoding="utf-8")
                      .splitlines()[1:] if ln and not ln.startswith("#")})
        keep = HERE / "regrade" / mode / cid
        keep.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(d / "model.inp", keep / "model.inp")
        shutil.copyfile(d / "model.rpt", keep / "model_rpt.txt")
        shutil.copyfile(d / "extracted.csv", keep / "extracted.csv")
        (d / "surface.h5").unlink()
        am = cell.get("metrics") or {}
        bm = cell.get("baseline_metrics") or {}
        rows.append({
            "mode": mode, "case": cid,
            "report_step_token": gen2d._step(case.report_step),
            "frames": len(days),
            "first_frame_s": round(elapsed[0], 6),
            "last_frame_s": round(elapsed[-1], 6),
            "extracted_times_s": " ".join(ext),
            "verdict": cell.get("verdict"),
            "analytic_l1_h": am.get("l1_h"), "analytic_linf_h": am.get("linf_h"),
            "baseline_l1_h": bm.get("l1_h"), "baseline_linf_h": bm.get("linf_h"),
            "mass_pct": cell.get("mass_pct"), "wall_s": cell.get("wall"),
            "reasons": "; ".join(cell.get("reasons", [])) or cell.get("reason", ""),
        })
        print(rows[-1])
    out = HERE / "regrade.csv"
    new = not out.exists()
    with out.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLS, lineterminator="\n")
        if new:
            w.writeheader()
        w.writerows(rows)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1]))
