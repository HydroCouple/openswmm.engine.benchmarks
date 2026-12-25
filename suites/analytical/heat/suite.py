#!/usr/bin/env python3
"""analytical/heat - references for heat transport, and their engine runs.

The equilibrium temperature of a still water body under the engine's surface
energy balance and the approach to it, the exact relaxation of a water body
and its bed zone, the bed zone's response to a daily temperature cycle, and
the damped temperature wave in deep ground, each as a case folder with a
definition, provenance and a reference table generated from
``references.py``; plus one planned monitoring-dataset case.

``run`` builds an engine deck for each variant of the four reference cases
(``decks.py``), runs it and grades the output against the committed reference
table (``grade.py``). With no engine every such cell is UNAVAILABLE; a variant
that no input file can express, and the planned case, are SKIP. A committed
case file that no longer matches what the formulas produce is ERROR.
``ENGINE_RUN_REPORT.md`` records the first graded run.

    python run_regression.py --suite analytical/heat
    python run_regression.py --suite analytical/heat --exe /path/to/openswmm
    python -m suites.analytical.heat.suite --gen-refs     # rewrite case files
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

SUITE_DIR = Path(__file__).resolve().parent
REPO_ROOT = SUITE_DIR.parents[2]
sys.path.insert(0, str(REPO_ROOT))

SUITE = "analytical/heat"
REFERENCE_CLASS = "analytic"
RESULTS = REPO_ROOT / "results" / "analytical_heat"


def gen_refs(check: bool = False) -> list[str]:
    """Write every case's files; with ``check`` return the stale ones instead."""
    from suites.analytical.heat import cases
    return cases.gen_refs(check=check)


def _exe(argv) -> Path | None:
    from harness import engines
    parser = argparse.ArgumentParser(prog=SUITE)
    parser.add_argument("--exe", type=Path, help="OpenSWMM 6 executable override")
    args, _ = parser.parse_known_args(argv or [])
    if args.exe:
        return args.exe.resolve()
    engine = engines.load().engines[engines.REFACT_ENGINE_ID]
    return engines.resolve(engine).exe


def _version(exe: Path | None) -> str:
    """What the executable says it is; empty when there is none to ask."""
    import subprocess
    if exe is None or not exe.is_file():
        return ""
    try:
        done = subprocess.run([str(exe), "--version"], capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=30)
    except (OSError, subprocess.SubprocessError):
        return ""
    return (done.stdout.strip().splitlines() or [""])[0]


def run(argv: list[str] | None = None) -> dict | None:
    from harness import engines, scoring
    from suites.analytical import refkit
    from suites.analytical.heat import cases, enginerun
    RESULTS.mkdir(parents=True, exist_ok=True)
    scores = RESULTS / "scores.json"
    exe = _exe(argv)
    envelope = scoring.new_envelope(SUITE, engines.engine_sha())
    envelope["engine_version"] = _version(exe)

    def save(cell: dict) -> None:
        scoring.save_cell(scores, envelope, cell)

    # The reference files first: a stale one is an ERROR and blocks the
    # engine runs of its case; the planned case stays SKIP.
    engine_cases = {v.case_id for v in enginerun.variants()}
    blocked = {}
    for cell in refkit.cells(cases.CASES_DIR, cases.CASES, SUITE, cases.GENERATOR):
        if cell["verdict"] == "ERROR":
            blocked[cell["case"]] = cell["note"]
            save(cell)
        elif cell["case"] not in engine_cases:
            save(cell)
    enginerun.run_cells(exe, RESULTS, save, blocked)
    return envelope


def report(argv: list[str] | None = None) -> list[Path]:
    """Write the tables of the last run to ``results/analytical_heat/report.md``."""
    from harness import scoring
    from suites.analytical.heat import enginerun
    envelope = scoring.load(RESULTS / "scores.json")
    if envelope is None:
        return []
    path = RESULTS / "report.md"
    engine = " ".join(x for x in (envelope.get("engine_version"), envelope.get("engine_sha"))
                      if x) or "none"
    path.write_text(f"# {SUITE}: engine runs\n\nEngine: {engine}. Run at "
                    f"{envelope['timestamp']}.\n\n" + enginerun.tables(envelope["cells"])
                    + "\n", encoding="utf-8")
    return [path]


if __name__ == "__main__":
    if "--gen-refs" in sys.argv[1:]:
        print(f"wrote {len(gen_refs())} files")
        sys.exit(0)
    from harness import scoring
    env = run(sys.argv[1:])
    report()
    print(scoring.summary(env))
    sys.exit(scoring.exit_code(env) if env else 0)
