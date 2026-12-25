#!/usr/bin/env python3
"""analytical/hydrology - closed-form references for runoff and infiltration.

The kinematic-wave hydrograph of a plane, SWMM's nonlinear reservoir under
constant rainfall, and Green-Ampt infiltration with the Mein-Larson ponding
time, each as a case folder with a definition, provenance and a reference
table generated from ``references.py``.

No case here has been run against an engine. ``run`` therefore reports every
case as SKIP (unchecked), and ERROR if a committed file no longer matches
what the formulas produce.

    python run_regression.py --suite analytical/hydrology
    python -m suites.analytical.hydrology.suite --gen-refs     # rewrite case files
"""
from __future__ import annotations

import sys
from pathlib import Path

SUITE_DIR = Path(__file__).resolve().parent
REPO_ROOT = SUITE_DIR.parents[2]
sys.path.insert(0, str(REPO_ROOT))

SUITE = "analytical/hydrology"
REFERENCE_CLASS = "analytic"
RESULTS = REPO_ROOT / "results" / "analytical_hydrology"


def gen_refs(check: bool = False) -> list[str]:
    """Write every case's files; with ``check`` return the stale ones instead."""
    from suites.analytical.hydrology import cases
    return cases.gen_refs(check=check)


def run(argv: list[str] | None = None) -> dict | None:
    from harness import scoring
    from suites.analytical import refkit
    from suites.analytical.hydrology import cases
    envelope = refkit.run_suite(SUITE, cases.CASES_DIR, cases.CASES,
                                cases.GENERATOR, RESULTS)
    print(scoring.summary(envelope))
    return envelope


def report(argv: list[str] | None = None) -> list[Path]:
    return []


if __name__ == "__main__":
    if "--gen-refs" in sys.argv[1:]:
        print(f"wrote {len(gen_refs())} files")
        sys.exit(0)
    from harness import scoring
    env = run(sys.argv[1:])
    sys.exit(scoring.exit_code(env) if env else 0)
