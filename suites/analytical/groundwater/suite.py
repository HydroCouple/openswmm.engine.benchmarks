#!/usr/bin/env python3
"""analytical/groundwater - closed-form references for the 2D groundwater module.

Theis drawdown, the Dupuit recharge mound, Boussinesq drainage recession and
the erfc response to a step in boundary head, each as a case folder with a
definition, provenance and a reference table generated from
``references.py``; plus one planned laboratory case.

One case is run against the engine: ``sorbing-front-retarded`` (deck in
``decks.py``, runner and grader in ``sorbing.py``, findings in
``ENGINE_RUN_REPORT.md``). With an engine, ``run`` writes one graded cell per
retardation factor and mesh spacing for it; without one those cells are
UNAVAILABLE. Every other case is reported as SKIP (unchecked), and ERROR if a
committed file no longer matches what the formulas produce.

    python run_regression.py --suite analytical/groundwater
    python run_regression.py --suite analytical/groundwater --fine   # adds dx = 1.25 m
    python -m suites.analytical.groundwater.suite --gen-refs     # rewrite case files

The engine is the registry's ``openswmm-v6`` (environment variable
``OPENSWMM_EXE``) or ``--exe PATH``.
"""
from __future__ import annotations

import sys
from pathlib import Path

SUITE_DIR = Path(__file__).resolve().parent
REPO_ROOT = SUITE_DIR.parents[2]
sys.path.insert(0, str(REPO_ROOT))

SUITE = "analytical/groundwater"
REFERENCE_CLASS = "analytic"
RESULTS = REPO_ROOT / "results" / "analytical_groundwater"


def gen_refs(check: bool = False) -> list[str]:
    """Write every case's files; with ``check`` return the stale ones instead."""
    from suites.analytical.groundwater import cases
    return cases.gen_refs(check=check)


def run(argv: list[str] | None = None) -> dict | None:
    import argparse
    from harness import engines, scoring
    from suites.analytical import refkit
    from suites.analytical.groundwater import cases, sorbing
    parser = argparse.ArgumentParser(prog=SUITE)
    parser.add_argument("--exe", type=Path, help="OpenSWMM 6 executable override")
    parser.add_argument("--fine", action="store_true",
                        help="also run the sorbing front at dx = 1.25 m (minutes per run)")
    parser.add_argument("--jobs", type=int, default=3, help="engine runs at once")
    parser.add_argument("--max-wall", type=float)
    args, _ = parser.parse_known_args(argv or [])
    spacings = sorbing.DEFAULT_DX + (sorbing.FINE_DX if args.fine else ())
    RESULTS.mkdir(parents=True, exist_ok=True)
    envelope = scoring.new_envelope(SUITE, engines.engine_sha())
    scores = RESULTS / "scores.json"
    exe = args.exe.resolve() if args.exe else engines.exe_for(engines.REFACT_ENGINE_ID)
    for cell in refkit.cells(cases.CASES_DIR, cases.CASES, SUITE, cases.GENERATOR):
        # The sorbing front is the one case with a deck. A stale reference
        # stays an ERROR and is not run against.
        if cell["case"] != sorbing.CASE_ID or cell["verdict"] != "SKIP":
            scoring.save_cell(scores, envelope, cell)
            continue
        if engines.available(exe):
            graded = sorbing.run_cells(exe, RESULTS, spacings, jobs=args.jobs,
                                       max_wall=args.max_wall)
        else:
            graded = sorbing.unavailable_cells(spacings)
        for engine_cell in graded:
            scoring.save_cell(scores, envelope, engine_cell)
    print(scoring.summary(envelope))
    return envelope


def report(argv: list[str] | None = None) -> list[Path]:
    """Write the table of graded sorbing-front cells, if there are any."""
    from harness import scoring
    from suites.analytical.groundwater import sorbing
    envelope = scoring.load(RESULTS / "scores.json")
    if envelope is None:
        return []
    graded = [c for c in envelope["cells"] if "c_over_c0_rms" in c]
    if not graded:
        (RESULTS / "report.md").unlink(missing_ok=True)      # not this run's
        return []
    lines = ["# analytical/groundwater: sorbing-front-retarded against the engine", "",
             f"Engine: `{graded[0].get('engine_version', '')}`, run "
             f"{envelope.get('timestamp', '')}.", "",
             "Worst value over 20, 40 and 60 days; limits are the case's proposals.", "",
             sorbing.report_table(graded), "",
             "Per-time values are in `scores.json`; profiles are in each variant's "
             "`profiles.csv`.", ""]
    path = RESULTS / "report.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return [path]


if __name__ == "__main__":
    if "--gen-refs" in sys.argv[1:]:
        print(f"wrote {len(gen_refs())} files")
        sys.exit(0)
    from harness import scoring
    env = run(sys.argv[1:])
    sys.exit(scoring.exit_code(env) if env else 0)
