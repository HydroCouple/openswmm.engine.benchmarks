#!/usr/bin/env python3
"""Does the engine still read a bare decimal REPORT_STEP as hours?
Builds the suite's thacker-radial-2d deck (solver 2d-explicit) with the old
token ("0.25") and the fixed one ("0:00:00.25"), runs each once, counts output
frames. Run from suites/analytical/swashes with OPENSWMM_EXE / OPENSWMM_ENGINE_DIR
set to the build under test. Writes frames.csv and keeps deck + report here."""
import csv, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
SUITE = HERE.parents[4]
sys.path[:0] = [str(SUITE), str(SUITE.parents[2])]
from swasheslib import gen2d, convergence2d as cv          # noqa: E402
from swasheslib.genrefs import case_by_id                  # noqa: E402
from swasheslib.solvers import SOLVERS                     # noqa: E402
from harness.readers import Surface2DOutput                # noqa: E402

case = case_by_id("thacker-radial-2d")
solver = next(s for s in SOLVERS if s.id == "2d-explicit")
fixed = gen2d._step
def old(seconds):
    return gen2d._hms(seconds) if abs(seconds - round(seconds)) < 1e-9 else f"{seconds:g}"
rows = []
for name, fn in (("old_token", old), ("fixed_token", fixed)):
    gen2d._step = fn
    d = HERE / name
    d.mkdir(exist_ok=True)
    (d / "model.inp").write_text(gen2d.build_inp(case, solver, "surface.h5"), encoding="utf-8")
    res = cv.run_engine(d)
    with Surface2DOutput(d / "surface.h5") as s:
        t = cv.elapsed_seconds(s.times)
    (d / "surface.h5").unlink(); (d / "model.out").unlink(missing_ok=True)
    rows.append([cv._engine_commit(), name, fn(case.report_step), len(t), float(t[0]), float(t[-1]), res["wall_s"]])
    print(rows[-1], flush=True)
with open(HERE / "frames.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(["engine_commit", "deck", "report_step_token", "frames", "first_frame_s", "last_frame_s", "wall_s"])
    w.writerows(rows)
