#!/usr/bin/env python3
"""Y3 runner: the A Coruña facility tests (Sañudo et al. 2024) through the engine.

One engine process at a time, niced, three threads, CPU backend. Each run gets its own
folder under results/coupling/y3_coruna/<stage>/<run>/ holding the deck, the forcing, the
worker's series and result, and the log; <stage>/runs.csv records wall time, threads, CPU
model and engine commit. A run whose result.json exists is skipped, so a stage can be
resumed. This module only runs and records; coruna/report.py scores.

  python suites/coupling/coruna/run.py --stage coarse|step|calib|scored|scored-fine|mesh|sens
                                       [--lid F] [--step S] [--only T02,T04] [--wait-for-idle]

Stages follow reports/y3_coruna/scoring_rules.md. `calib` takes --lid values one call at a
time (the search is done by hand and logged in the report); everything after `step` needs
--step, everything after `calib` needs --lid.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import platform
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[2]
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(HERE))

import model  # noqa: E402
from harness import engines  # noqa: E402
from suites.coupling.suite import find_engine_libraries  # noqa: E402

RESULTS = REPO_ROOT / "results" / "coupling" / "y3_coruna"
ALL = sorted(model.TESTS)


def runs_for(stage: str, lid: float | None, step: float | None, only: list[str] | None):
    """[(name, build kwargs)]"""
    def r(test, h, dt, f, tag="", **kw):
        return (f"{test}_h{h:g}_dt{dt:g}_lid{f:g}{tag}", dict(test=test, h=h, routing_step=dt, lid_fraction=f, **kw))

    if stage == "coarse":
        return [r("T02", 0.1, 1.0, 1.0)]
    if stage == "step":
        return [r(t, 0.05, dt, 1.0) for t in ("T02", "T04") for dt in (1.0, 0.5, 0.25, 0.125)]
    if stage == "calib":
        return [r("T02", 0.05, step, lid)]
    if stage == "calib-ends":
        return [r(t, 0.05, step, 1.0) for t in ("T02", "T05")] + [r(t, 0.05, step, 1.0, "_nomh", manholes=False) for t in ("T02", "T05")]
    tests = only or ALL
    if stage == "scored":
        return [r(t, 0.05, step, lid) for t in tests]
    if stage == "scored-fine":
        return [r(t, 0.025, step, lid) for t in tests]
    if stage == "mesh":          # mesh series and the step half of the convergence check
        return ([r(t, h, step, lid) for t in ("T02", "T04") for h in (0.1, 0.05, 0.025)]
                + [r(t, 0.05, step / 2, lid) for t in tests]
                + [r(t, h, step, lid, "_single", single_cell=True) for t in ("T02", "T04") for h in (0.1, 0.05, 0.025)])
    if stage == "sens":
        out = []
        for t in ("T02", "T04"):
            out += [r(t, 0.05, step, lid, "_orifice", law="ORIFICE"), r(t, 0.05, step, lid, "_heps", h_eps=0.02 / 6),
                    r(t, 0.05, step, lid, "_chamber", pond="CHAMBER"), r(t, 0.05, step, lid, "_li", momentum="LOCAL_INERTIAL"),
                    r(t, 0.05, step, lid, "_dw", momentum="DIFFUSIVE_WAVE"),
                    r(t, 0.05, step, lid, "_wetdry", dry_depth=0.001, h_move=0.003),
                    r(t, 0.05, step, lid, "_gage", gage_rain=True), r(t, 0.05, step, lid, "_n005", pipe_n=0.005),
                    r(t, 0.05, step, lid, "_storage", storage_nodes=True)]
        # Set 2: each runoff generator at half the outfall flow measured before the rain
        with (HERE / "reference" / "zero_offset.csv").open(encoding="utf-8") as f:
            pre = {row["test"]: float(row["mean_0_100s_lps"]) for row in csv.DictReader(f) if row["channel"] == "Outfall"}
        out += [r(t, 0.05, step, lid, "_sdmeas", sd_lps=round(pre[t] / 2, 4)) for t in ("T08", "T10")]
        return out
    raise SystemExit(f"unknown stage {stage}")


def wait_for_idle(limit: float | None):
    """Hold while another engine or build is running or (limit given) the 1-minute load is high."""
    while True:
        busy = subprocess.run(["pgrep", "-f", "bin/Release/openswmm|coruna/probe.py|steady_probe.py|icmcal.calibrate|ninja|pytest|clang -cc1"],
                              capture_output=True, text=True).stdout.split()
        busy = [p for p in busy if int(p) != os.getpid()]
        load1 = os.getloadavg()[0]
        if not busy and (limit is None or load1 < limit):
            return
        print(f"waiting: {len(busy)} other heavy process(es), load {load1:.1f}", flush=True)
        time.sleep(60)


def cpu_model() -> str:
    try:
        return subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"], capture_output=True,
                              text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return platform.processor()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--stage", required=True)
    ap.add_argument("--lid", type=float)
    ap.add_argument("--step", type=float)
    ap.add_argument("--only")
    ap.add_argument("--sources", type=Path, default=RESULTS / "sources" / "x")
    ap.add_argument("--output-dir", type=Path, default=RESULTS)
    ap.add_argument("--threads", type=int, default=3)
    ap.add_argument("--library", type=Path)
    ap.add_argument("--max-wall", type=float, default=3600, help="stop a run after this many seconds (the brief's budget)")
    ap.add_argument("--wait-for-idle", action="store_true")
    ap.add_argument("--max-load", type=float, default=4.0)
    args = ap.parse_args(argv)
    library = args.library or next(iter(find_engine_libraries(engines.BIN)), None)
    if library is None:
        print("engine shared library not found", file=sys.stderr)
        return 2
    env = engines.env(threads=args.threads, dylib_dirs=[str(Path(library).parent)])
    env["OPENSWMM_2D_BACKEND"] = "cpu"
    sha, cpu = engines.engine_sha(), cpu_model()
    out = args.output_dir.resolve() / args.stage
    out.mkdir(parents=True, exist_ok=True)
    log_path = out / "runs.csv"
    fields = ["run", "status", "wall_s", "threads", "cpu_model", "engine_commit", "cells", "marcher_steps",
              "face_evals", "duration_s", "routing_continuity_pct", "surface_continuity_pct", "loadavg_1m_before", "note"]
    if not log_path.exists():
        with log_path.open("w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow(fields)
    failures = 0
    for name, kw in runs_for(args.stage, args.lid, args.step, args.only.split(",") if args.only else None):
        work = out / name
        if (work / "result.json").exists():
            continue
        work.mkdir(exist_ok=True)
        built = model.build(args.sources, threads=args.threads, **kw)
        (work / "model.inp").write_text(built["deck"], encoding="utf-8")
        (work / "forcing.json").write_text(json.dumps(built["forcing"]), encoding="utf-8")
        (work / "info.json").write_text(json.dumps(dict(built["info"], build=kw)), encoding="utf-8")
        if args.wait_for_idle:
            wait_for_idle(args.max_load)
        load1 = os.getloadavg()[0]
        cmd = ["caffeinate", "-i", "nice", "-n", "10"] if sys.platform == "darwin" else []
        cmd += [sys.executable, str(HERE / "probe.py"), str(library), str(work / "model.inp"),
                str(work / "result.json"), str(work / "forcing.json"), str(work / "info.json")]
        t0 = time.perf_counter()
        row = dict(run=name, threads=args.threads, cpu_model=cpu, engine_commit=sha, loadavg_1m_before=f"{load1:.2f}")
        try:
            with (work / "run.log").open("w", encoding="utf-8") as log:
                code = subprocess.run(cmd, env=env, stdout=log, stderr=subprocess.STDOUT, timeout=args.max_wall).returncode
            if code:
                raise RuntimeError(f"worker exit {code}; see {work.name}/run.log")
            res = json.loads((work / "result.json").read_text(encoding="utf-8"))
            c = res["continuity_pct"]
            row.update(status="ok", wall_s=f"{res['wall_s']:.2f}", cells=res["cells"], marcher_steps=res["marcher_steps"],
                       face_evals=res["face_evals"], duration_s=res["duration_s"],
                       routing_continuity_pct=c["routing"], surface_continuity_pct=c["surface2d"])
        except (subprocess.TimeoutExpired, RuntimeError) as exc:
            failures += 1
            row.update(status="error", wall_s=f"{time.perf_counter() - t0:.2f}", note=str(exc)[:200])
        with log_path.open("a", newline="", encoding="utf-8") as f:
            csv.DictWriter(f, fieldnames=fields).writerow(row)
        print(name, row["status"], row.get("wall_s"), flush=True)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
