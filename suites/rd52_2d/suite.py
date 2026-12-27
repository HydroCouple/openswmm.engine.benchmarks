#!/usr/bin/env python3
"""Two 2D cases of the HEC-RAS verification report whose data are fetched: run-up and Malpasset.

    python run_regression.py --suite rd52_2d [--only run-up,malpasset] [--data-dir DIR] [--exe PATH]

``run-up`` is graded against the published solution. ``malpasset`` PASS means that the run finished
and conserved mass; its fit to the surveyed and model levels is reported and never graded.
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Lock

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from harness import engines, readers, runner, scoring  # noqa: E402
from suites.rd52_2d import cases as C  # noqa: E402

SUITE = "rd52_2d"
SOLVERS = {f"swmm2d-cpu-full-swe-o{k}": {"RECONSTRUCTION_ORDER": k} for k in (1, 2)}
#: RD-52's roughness: the field event against the survey, the physical model against its gauges.
MALPASSET = {"malpasset-field": 0.035, "malpasset-model": 0.025}
RUNUP_TOL_PCT = 5.0     # RMSE of each water-level profile, as a share of the reference's range
ARRIVE = 0.05   # m
FETCH = Lock()


def options(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--tier", choices=("pr", "nightly", "weekly"), default="nightly")
    ap.add_argument("--only", help="run-up, malpasset")
    ap.add_argument("--exe", type=Path, default=engines.REFACT_EXE)
    ap.add_argument("--data-dir", type=Path, help="folder with the fetched files (default: OUTPUT/data)")
    ap.add_argument("--output-dir", type=Path, default=ROOT / "results" / SUITE)
    ap.add_argument("--max-wall", type=float, default=3600)
    ap.add_argument("--jobs", type=int, default=2)
    args, _ = ap.parse_known_args(argv or [])
    args.cases = args.only.split(",") if args.only else (["run-up"] if args.tier == "pr" else list(C.NEEDS))
    if set(args.cases) - set(C.NEEDS):
        ap.error("cases are " + ", ".join(C.NEEDS))
    args.data = args.data_dir or args.output_dir / "data"
    return args


def errors(sim, ref) -> dict:
    e = np.asarray(sim, float) - np.asarray(ref, float)
    return {"n": int(e.size), "bias": float(e.mean()), "rmse": float(np.sqrt((e ** 2).mean())), "max_abs": float(abs(e).max())}


def frames(work, n):
    with readers.Surface2DOutput(work / "surface.h5") as s:
        x, y, z, d = s.face_x, s.face_y, s.face_z, s.face_series("depth")
        balance = 100 * s.mass_balance()["continuity_error"]
    if d.shape[0] != n or not np.isfinite(d).all():
        raise ValueError("missing or non-finite output frames")
    return x, y, z, d, balance


def grade_runup(work, data) -> dict:
    x, y, z, d, balance = frames(work, 360)
    mid = np.nonzero((y > 10) & (y < 20))[0]
    mid = mid[np.argsort(x[mid])]
    x, z, d = x[mid], z[mid], d[:, mid]
    prof = {}
    for t in C.TIMES:
        rx, re = C.table(data / f"t{t}.csv")[:2]
        wet = d[t - 1] > C.WET                   # frame 0 is t = 1 s
        m = (rx < 800) & (rx >= x[wet].min())
        prof[t] = errors(np.interp(rx[m], x[wet], (z + d[t - 1])[wet]), re[m])
        prof[t]["rmse_pct"] = 100 * prof[t]["rmse"] / float(np.ptp(re[m]))
    ts, xs = C.table(data / "Shoreline.csv")[:2]
    shore = np.interp(ts, np.arange(1, 361), [x[f > C.WET].min() for f in d])
    checks = {"mass_balance": abs(balance) < 1e-6, "profiles": all(p["rmse_pct"] < RUNUP_TOL_PCT for p in prof.values())}
    return {"checks": checks, "verdict": "PASS" if all(checks.values()) else "FAIL", "tolerance_pct": RUNUP_TOL_PCT,
            "continuity_pct": balance, "profiles_m": {str(k): v for k, v in prof.items()}, "shoreline_m": errors(shore, xs)}


def grade_malpasset(work, data) -> dict:
    fx, fy, fz, d, balance = frames(work, 800)
    x, y, _, t, h0, area = C.malpasset_mesh(data)
    peak, rows = d.max(0), []
    for r in C.measured():
        px, py = float(r["x_m"]), float(r["y_m"])
        c, dist = C.locate(x, y, t, px, py), 0.0
        if peak[c] <= ARRIVE:                    # a mark on ground that stayed dry: nearest flooded cell
            far = np.where(peak > ARRIVE, np.hypot(fx - px, fy - py), np.inf)
            c = int(far.argmin())
            dist = float(far[c])
        first = np.nonzero(d[:, c] > ARRIVE)[0]
        rows.append({"kind": r["kind"], "station": r["station"], "level_m": float(fz[c] + peak[c]),
                     "arrival_s": 5.0 * (int(first[0]) + 1), "distance_m": dist,
                     "measured_level_m": float(r["level_m"]) if r["level_m"] else None,
                     "measured_arrival_s": float(r["arrival_s"]) if r["arrival_s"] else None})
    fit = {}
    for kind in ("police", "transformer", "model"):
        for q in ("level_m", "arrival_s"):
            sel = [r for r in rows if r["kind"] == kind and r["measured_" + q] is not None]
            if sel:
                fit[f"{kind}_{q}"] = errors([r[q] for r in sel], [r["measured_" + q] for r in sel])
    change = 100 * float((d[-1] * area).sum() / (h0 * area).sum() - 1)
    checks = {"mass_balance": abs(balance) < 1e-6, "volume_kept": abs(change) < 1e-4}
    return {"checks": checks, "verdict": "PASS" if all(checks.values()) else "FAIL", "continuity_pct": balance,
            "volume_change_pct": change, "reference_fit": fit, "stations": rows}


def execute(job, args) -> dict:
    case, solver = job
    group = "run-up" if case == "run-up" else "malpasset"
    cell = {"case": case, "solver": solver, "reference_class": "analytic" if group == "run-up" else "self_consistency"}
    if group == "malpasset":
        cell["independent_reference_class"] = "observed"
    if not engines.available(args.exe):
        return {**cell, "verdict": "UNAVAILABLE", "note": "Engine executable missing"}
    try:
        with FETCH:
            C.fetch(group, args.data)
    except OSError as exc:
        return {**cell, "verdict": "UNAVAILABLE", "note": f"Data could not be fetched: {exc}"}
    except ValueError as exc:
        return {**cell, "verdict": "ERROR", "note": str(exc)}
    work = args.output_dir.resolve() / case / solver
    work.mkdir(parents=True, exist_ok=True)
    (work / "surface.h5").unlink(missing_ok=True)
    text = (C.runup_input(args.data, SOLVERS[solver]) if group == "run-up"
            else C.malpasset_input(args.data, SOLVERS[solver], MALPASSET[case]))
    (work / "model.inp").write_text(text, encoding="utf-8")
    exe = args.exe.resolve()
    try:
        res = runner.run(exe, work / "model.inp", work / "model.rpt", work / "model.out", cwd=work,
                         timeout=args.max_wall, dylib_dirs=[str(exe.parent), str(exe.parent.parent / "engine"),
                                                            str(exe.parent.parent / "lib")],
                         extra_env={"OPENSWMM_2D_BACKEND": "cpu"})
        if not res["ok"]:
            raise RuntimeError(res["stderr"] or res["stdout"][-500:])
        cell.update(grade_runup(work, args.data) if group == "run-up" else grade_malpasset(work, args.data),
                    wall_s=res["wall"])
    except Exception as exc:
        cell.update(verdict="ERROR", note=f"{type(exc).__name__}: {exc}")
    return cell


def run(argv=None):
    args = options(argv)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    env = scoring.new_envelope(SUITE, engines.engine_sha())
    env["interpretation"] = ("Run-up is graded against the published solution. Malpasset PASS denotes execution and mass "
                             "balance; the fit to the measurements is reported and not graded.")
    names = [n for c in args.cases for n in (["run-up"] if c == "run-up" else MALPASSET)]
    jobs = [(c, s) for c in names for s in SOLVERS]
    with ThreadPoolExecutor(max(1, args.jobs)) as pool:
        for cell in pool.map(lambda j: execute(j, args), jobs):
            print(cell["case"], cell["solver"], cell["verdict"], cell.get("note", ""), flush=True)
            scoring.save_cell(args.output_dir / "scores.json", env, cell)
    report(argv)
    return env


def report(argv=None):
    out = options(argv).output_dir
    env = json.loads((out / "scores.json").read_text(encoding="utf-8"))
    rows = ["# RD-52 run-up and Malpasset", "", env.get("interpretation", ""), "",
            "| Case | Solver | Verdict | Measure | n | Mean error | RMSE | Largest |", "|---|---|---|---|---|---|---|---|"]
    for c in env["cells"]:
        m = {f"level at {t} s (m)": v for t, v in c.get("profiles_m", {}).items()}
        m.update({"shoreline position (m)": c["shoreline_m"]} if "shoreline_m" in c else {}, **c.get("reference_fit", {}))
        rows += [f"| {c['case']} | {c['solver']} | {c['verdict']} | {k} | {v['n']} | {v['bias']:+.3g} | {v['rmse']:.3g} | {v['max_abs']:.3g} |"
                 for k, v in m.items()] or [f"| {c['case']} | {c['solver']} | {c['verdict']} | {c.get('note', '')} | | | | |"]
    path = out / "report.md"
    path.write_text("\n".join(rows) + "\n", encoding="utf-8")
    return [path]


if __name__ == "__main__":
    envelope = run(sys.argv[1:])
    print(scoring.summary(envelope))
    sys.exit(scoring.exit_code(envelope))
