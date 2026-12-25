"""Scratch runs behind two findings of suites/analytical/heat/ENGINE_RUN_REPORT.md.

1. The reported temperature is the state half a second after its time stamp
   when the routing step is variable (the engine's default), and on the time
   stamp with VARIABLE_STEP 0.
2. With that offset removed (fixed step), the pond's approach converges at
   second order in the routing step and its equilibrium does not move.

    OPENSWMM_EXE=<engine> python tests/_work/vv_literature/engine_runs_heat/supplement.py
"""
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO))
from harness.readers import Out                                   # noqa: E402
from suites.analytical.heat import cases as C, decks, enginerun as E, grade  # noqa: E402
from suites.analytical.heat import references as R                # noqa: E402

EXE = os.environ["OPENSWMM_EXE"]
HERE = Path(__file__).resolve().parent / "supplement"
FIXED = "HEAT_TRANSPORT ON\nVARIABLE_STEP 0\n"


def run(deck, folder, fixed):
    files = dict(deck.files)
    if fixed:
        key = f"{deck.name}.inp"
        files[key] = files[key].replace("HEAT_TRANSPORT ON\n", FIXED)
    inp = decks.Deck(deck.name, files, deck.meta).write(folder)
    done = subprocess.run([EXE, inp.name, f"{deck.name}.rpt", f"{deck.name}.out"], cwd=folder,
                          capture_output=True, text=True, timeout=600)
    assert done.returncode == 0, done.stdout[-400:]
    return Out(folder / f"{deck.name}.out")


def offset():
    print("two-body water temperature, v_hyp = 0, 60 s step: max |engine - exact(t + shift)| "
          "over the first 400 reports")
    args = C._bed_args(0.0)
    for fixed in (False, True):
        out = run(decks.two_body(0.0), HERE / f"bed-{'fixed' if fixed else 'variable'}", fixed)
        t, temp = E._seconds(out.datetimes())[:400], out.link_series("Reach", 5)[:400]
        row = []
        for shift in (0.0, 0.5):
            ref = np.array([R.two_body(s + shift, C.BED_TW0, C.BED_TB0, C.BED_TGR, *args)[0]
                            for s in t])
            row.append(f"shift {shift:g} s: {np.abs(temp - ref).max():.2e}")
        print(f"  {'VARIABLE_STEP 0' if fixed else 'default (variable)':20s} " + ", ".join(row))


def convergence():
    print("pond, fixed routing step: final T error, series max error, time-constant error")
    for forcing in C.POND_SETS:
        last = None
        for step in (14400.0, 7200.0, 3600.0, 1800.0, 900.0):
            out = run(decks.pond(forcing, "LEGACY", step), HERE / f"pond-{forcing}-{step:g}", True)
            g = grade.grade_pond(E._seconds(out.datetimes()) / 3600.0,
                                 out.node_series("Pond", 6), forcing)
            ratio = "" if last is None else f"  ratio to the step above {last / g['series_max_abs_err_c']:.1f}"
            last = g["series_max_abs_err_c"]
            print(f"  {forcing:14s} {step:6g} s  {g['equilibrium_abs_err_c']:.1e}  "
                  f"{g['series_max_abs_err_c']:.2e}  {g['time_constant_frac_err']:.1e}{ratio}")


if __name__ == "__main__":
    offset()
    convergence()
