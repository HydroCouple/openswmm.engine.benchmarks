#!/usr/bin/env python3
"""analytical/transport - closed-form references for pollutant transport.

Eulerian cases (mixed reactor, Ogata-Banks, finite pulse, pure advection,
plug-flow decay, tanks in series, 2D point source, rotating hill) and
Lagrangian particle cases (cloud moments, the well-mixed condition, sampling
error, paths in solid-body rotation), each as a case folder with a
definition, provenance and a reference table generated from
``references.py`` and ``particles.py``.

No case here has been run against an engine. ``run`` therefore reports every
case as SKIP (unchecked), and ERROR if a committed file no longer matches
what the formulas produce.

    python run_regression.py --suite analytical/transport
    python -m suites.analytical.transport.suite --gen-refs     # rewrite case files
"""
from __future__ import annotations

import sys
from pathlib import Path

SUITE_DIR = Path(__file__).resolve().parent
REPO_ROOT = SUITE_DIR.parents[2]
sys.path.insert(0, str(REPO_ROOT))

SUITE = "analytical/transport"
REFERENCE_CLASS = "analytic"
RESULTS = REPO_ROOT / "results" / "analytical_transport"


def gen_refs(check: bool = False) -> list[str]:
    """Write every case's files; with ``check`` return the stale ones instead."""
    from suites.analytical.transport import cases
    return cases.gen_refs(check=check)


def run(argv: list[str] | None = None) -> dict | None:
    from harness import scoring
    from suites.analytical import refkit
    from suites.analytical.transport import cases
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
