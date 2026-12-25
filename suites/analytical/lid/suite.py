#!/usr/bin/env python3
"""analytical/lid - closed-form references and planned datasets for LID units.

Storage-layer drawdown through an underdrain, the steady flux balance of a
unit under constant inflow, and a fill-and-drain event with its mass balance
by layer, each as a case folder with a definition, provenance and a reference
table generated from ``references.py``; plus four planned comparisons with
open monitoring datasets (definition and provenance only, no data stored).

No case here has been run against an engine. ``run`` therefore reports every
case as SKIP (unchecked), and ERROR if a committed file no longer matches
what the formulas produce.

    python run_regression.py --suite analytical/lid
    python -m suites.analytical.lid.suite --gen-refs     # rewrite case files
"""
from __future__ import annotations

import sys
from pathlib import Path

SUITE_DIR = Path(__file__).resolve().parent
REPO_ROOT = SUITE_DIR.parents[2]
sys.path.insert(0, str(REPO_ROOT))

SUITE = "analytical/lid"
REFERENCE_CLASS = "analytic"
RESULTS = REPO_ROOT / "results" / "analytical_lid"


def gen_refs(check: bool = False) -> list[str]:
    """Write every case's files; with ``check`` return the stale ones instead."""
    from suites.analytical.lid import cases
    return cases.gen_refs(check=check)


def run(argv: list[str] | None = None) -> dict | None:
    from harness import scoring
    from suites.analytical import refkit
    from suites.analytical.lid import cases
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
