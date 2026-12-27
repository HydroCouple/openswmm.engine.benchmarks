#!/usr/bin/env python3
"""Flow through a bridge opening: nine measured flume runs, and a backwater check of the 1D solvers.

    python run_regression.py --suite bridge_flume [--tier pr|nightly|weekly] [--only 1,5] [--exe PATH]

Two kinds of cell:

* ``run<k>`` (2D shallow water): PASS means that the run finished, its mass balance closed and its
  mean levels are repeatable between the two halves of the averaging window. The fit to the
  measured levels is reported beside it and never graded.
* ``no-bridge-run<k>`` (1D): the same flume without the bridge, graded against a standard-step
  backwater profile computed here.
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from harness import engines, readers, runner, scoring  # noqa: E402
from suites.bridge_flume import flume as F  # noqa: E402

SUITE = "bridge_flume"
#: The source turned turbulence on for every run, because the jet spreads by mixing as it leaves the opening.
MIXING = {"TURBULENCE_MODEL": "MIXING_LENGTH", "LTS_TIERS": 1}
SOLVERS_2D = {"swmm2d-cpu-full-swe-o2-mixing": {"MOMENTUM_EQUATION": "FULL_SWE", "RECONSTRUCTION_ORDER": 2, **MIXING},
              "swmm2d-cpu-full-swe-o1": {"MOMENTUM_EQUATION": "FULL_SWE", "RECONSTRUCTION_ORDER": 1}}
SOLVERS_1D = {"1d-fv": {"FLOW_ROUTING": "FV", "FV_ORDER": 1}, "1d-dynwave": {}}
TIERS = {"pr": (1,), "nightly": (1, 5, 9), "weekly": tuple(range(1, 10))}
BACKWATER_TOL_FT = 0.1              # 0.6 % of the depth
HALF_WINDOW_TOL_FT = 0.25
#: Known failures: the dynamic wave of SWMM 5.2.4 behaves the same way on these inputs.
XFAIL = {"1d-dynwave": "Dynamic wave does not settle in this compound section and stands 1.3 to 6.7 ft too high; "
                       "SWMM 5.2.4 gives the same levels. Cause not traced."}


def options(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--tier", choices=list(TIERS), default="nightly")
    ap.add_argument("--only", help="run numbers, e.g. 1,5")
    ap.add_argument("--exe", type=Path, default=engines.REFACT_EXE)
    ap.add_argument("--output-dir", type=Path, default=ROOT / "results" / SUITE)
    ap.add_argument("--max-wall", type=float, default=3600)
    ap.add_argument("--jobs", type=int, default=2)
    args, _ = ap.parse_known_args(argv or [])
    args.runs = [int(k) for k in args.only.split(",")] if args.only else list(TIERS[args.tier])
    if set(args.runs) - set(F.Q):
        ap.error("runs are 1 to 9")
    return args


def fit(run, level) -> dict:
    """Computed against measured levels; the station that sets the outlet level is left out."""
    e = np.asarray(level)[:-1] - F.LAB[run][:-1]
    return {"n": e.size, "bias_ft": float(e.mean()), "rmse_ft": float(np.sqrt((e ** 2).mean())),
            "max_abs_ft": float(abs(e).max()), "rise_ft": float(level[0] - level[-1]),
            "rise_measured_ft": float(F.LAB[run][0] - F.LAB[run][-1]),
            "discounted_by_source": run == 6}


def grade_2d(run, work) -> dict:
    with readers.Surface2DOutput(work / "surface.h5") as s:
        x, y, z = s.face_x / F.FT, s.face_y / F.FT, s.face_z
        depth = s.face_series("depth")
        balance = 100 * s.mass_balance()["continuity_error"]
    k = F.WINDOW // F.REPORT
    if depth.shape[0] != F.T_END // F.REPORT or not np.isfinite(depth).all():
        raise ValueError("missing or non-finite output frames")
    level = (z + depth[-k:]) / F.FT
    wall = (y > F.Y_TOE_L) & (y < F.Y_BED_L)            # cells along the channel side, where the piezometers are
    ux = np.unique(np.round(x[wall], 4))
    prof = np.array([[e[wall][abs(x[wall] - u) < 1e-3].mean() for u in ux] for e in level])
    at = np.array([np.interp(F.L - F.STN, ux, p) for p in prof])
    half = float(abs(at[:k // 2].mean(0) - at[k // 2:].mean(0)).max())
    checks = {"mass_balance": abs(balance) < 1e-6, "repeatable_mean": half < HALF_WINDOW_TOL_FT}
    return {"checks": checks, "verdict": "PASS" if all(checks.values()) else "FAIL", "continuity_pct": balance,
            "half_window_ft": half, "range_ft": float(np.ptp(at, 0).max()), "reference_fit": fit(run, at.mean(0)),
            "level_ft": at.mean(0).round(4).tolist()}


def grade_1d(run, solver, work) -> dict:
    o = readers.Out(work / "model.out")
    k = F.WINDOW // F.REPORT
    h = np.array([o.node_series(F.nid(i), readers.NODE_DEPTH)[-k:].mean() for i in range(49)])[::-1]
    d, ref = F.backwater(run)
    err = h - np.interp(np.arange(49) * 10.0, d, ref)
    ok = bool(abs(err).max() < BACKWATER_TOL_FT)
    cell = {"max_abs_error_ft": float(abs(err).max()), "inlet_error_ft": float(err[-1]), "tolerance_ft": BACKWATER_TOL_FT}
    if solver in XFAIL:
        return {**cell, "verdict": "XPASS" if ok else "XFAIL", "note": XFAIL[solver]}
    return {**cell, "verdict": "PASS" if ok else "FAIL"}


def execute(job, args) -> dict:
    run, solver = job
    two_d = solver in SOLVERS_2D
    case = f"run{run}" if two_d else f"no-bridge-run{run}"
    cell = {"case": case, "solver": solver, "reference_class": "self_consistency" if two_d else "analytic"}
    if two_d:
        cell["independent_reference_class"] = "observed"
    if not engines.available(args.exe):
        return {**cell, "verdict": "UNAVAILABLE", "note": "Engine executable missing"}
    work = args.output_dir.resolve() / case / solver
    work.mkdir(parents=True, exist_ok=True)
    (work / "surface.h5").unlink(missing_ok=True)
    text = F.deck2d(run, SOLVERS_2D[solver]) if two_d else F.deck1d(run, SOLVERS_1D[solver], bridge=False)
    (work / "model.inp").write_text(text, encoding="utf-8")
    exe = args.exe.resolve()
    try:
        res = runner.run(exe, work / "model.inp", work / "model.rpt", work / "model.out", cwd=work,
                         timeout=args.max_wall, dylib_dirs=[str(exe.parent), str(exe.parent.parent / "engine"),
                                                            str(exe.parent.parent / "lib")],
                         extra_env={"OPENSWMM_2D_BACKEND": "cpu"})
        if not res["ok"]:
            raise RuntimeError(res["stderr"] or res["stdout"][-500:])
        cell.update(grade_2d(run, work) if two_d else grade_1d(run, solver, work), wall_s=res["wall"])
    except Exception as exc:
        cell.update(verdict="ERROR", note=f"{type(exc).__name__}: {exc}")
    return cell


def run(argv=None):
    args = options(argv)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    env = scoring.new_envelope(SUITE, engines.engine_sha())
    env["interpretation"] = ("PASS on a measured run denotes execution, mass balance and a repeatable mean; "
                             "the fit to the measurements is reported and not graded.")
    jobs = [(r, s) for s in (*SOLVERS_1D, *SOLVERS_2D) for r in args.runs]
    with ThreadPoolExecutor(max(1, args.jobs)) as pool:
        for cell in pool.map(lambda j: execute(j, args), jobs):
            print(cell["case"], cell["solver"], cell["verdict"], cell.get("reference_fit", cell.get("inlet_error_ft", "")),
                  flush=True)
            scoring.save_cell(args.output_dir / "scores.json", env, cell)
    report(argv)
    return env


def report(argv=None):
    out = options(argv).output_dir
    env = json.loads((out / "scores.json").read_text(encoding="utf-8"))
    rows = ["# Bridge flume", "", env.get("interpretation", ""), "", "## Measured runs (ft, at 20:1 scale)", "",
            "| Run | Solver | Verdict | Mean error | RMSE | Largest | Rise computed | Rise measured |",
            "|---|---|---|---|---|---|---|---|"]
    for c in env["cells"]:
        if "reference_fit" in c:
            f = c["reference_fit"]
            rows.append(f"| {c['case']}{' (discounted by the source)' if f['discounted_by_source'] else ''} | {c['solver']} "
                        f"| {c['verdict']} | {f['bias_ft']:+.2f} | {f['rmse_ft']:.2f} | {f['max_abs_ft']:.2f} "
                        f"| {f['rise_ft']:.2f} | {f['rise_measured_ft']:.2f} |")
    rows += ["", "## Flume without the bridge, against the standard-step profile", "",
             "| Case | Solver | Verdict | Largest error (ft) | Error at the inlet (ft) |", "|---|---|---|---|---|"]
    rows += [f"| {c['case']} | {c['solver']} | {c['verdict']} | {c['max_abs_error_ft']:.3f} | {c['inlet_error_ft']:+.3f} |"
             for c in env["cells"] if "max_abs_error_ft" in c]
    rows += ["", *(f"- {c['case']} {c['solver']}: {c['verdict']} {c.get('note', '')}" for c in env["cells"]
                   if c["verdict"] in ("ERROR", "UNAVAILABLE"))]
    path = out / "report.md"
    path.write_text("\n".join(rows) + "\n", encoding="utf-8")
    return [path]


if __name__ == "__main__":
    envelope = run(sys.argv[1:])
    print(scoring.summary(envelope))
    sys.exit(scoring.exit_code(envelope))
