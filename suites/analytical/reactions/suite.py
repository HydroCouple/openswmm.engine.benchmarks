#!/usr/bin/env python3
"""analytical/reactions - multi-species reactions and water age against closed forms.

A first-order reaction chain in plug flow and in mixed tanks in series, a
reversible reaction relaxing to equilibrium over a ladder of stiffness, and
water age in a mixed tank and along a conduit. Each case folder holds a
definition, provenance and a reference table generated from
``references.py``; ``decks.py`` writes the engine input for each case and
``engine_runs.py`` runs it for every variant (transport solver, conduit
count, cell size, reaction integrator) and grades the output against the
committed table.

``run`` writes one cell per case and variant: PASS or FAIL with the measured
error when an engine is available, UNAVAILABLE when it is not, and one ERROR
cell for a case whose committed files no longer match what the formulas
produce (that case is then not run: its reference cannot be trusted). The
tolerances are the proposals of each ``definition.md``.

    python run_regression.py --suite analytical/reactions
    OPENSWMM_EXE=<engine> python run_regression.py --suite analytical/reactions
    python -m suites.analytical.reactions.suite --exe <engine>
    python -m suites.analytical.reactions.suite --study        # resolution study
    python -m suites.analytical.reactions.suite --gen-refs     # rewrite case files
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

SUITE_DIR = Path(__file__).resolve().parent
REPO_ROOT = SUITE_DIR.parents[2]
sys.path.insert(0, str(REPO_ROOT))

SUITE = "analytical/reactions"
REFERENCE_CLASS = "analytic"
RESULTS = REPO_ROOT / "results" / "analytical_reactions"


def gen_refs(check: bool = False) -> list[str]:
    """Write every case's files; with ``check`` return the stale ones instead."""
    from suites.analytical.reactions import cases
    return cases.gen_refs(check=check)


def _exe(argv: list[str] | None) -> Path | None:
    """The engine under test: ``--exe``, else the registry's (OPENSWMM_EXE)."""
    from harness import engines
    parser = argparse.ArgumentParser(prog=SUITE, add_help=False)
    parser.add_argument("--exe", type=Path)
    args, _ = parser.parse_known_args(argv or [])
    if args.exe:
        return args.exe.resolve()
    engine = engines.load().engines["openswmm-v6"]
    engines.resolve(engine)
    return engine.exe


def run(argv: list[str] | None = None) -> dict | None:
    from harness import engines, scoring
    from suites.analytical import refkit
    from suites.analytical.reactions import cases, engine_runs
    exe = _exe(argv)
    RESULTS.mkdir(parents=True, exist_ok=True)
    scores = RESULTS / "scores.json"
    envelope = scoring.new_envelope(SUITE, engines.engine_sha())
    envelope["engine_exe"] = str(exe) if engines.available(exe) else None
    envelope["engine_version"] = engine_runs.engine_version(exe)
    for case in cases.CASES:
        stale = refkit.stale(cases.CASES_DIR, [case], SUITE, cases.GENERATOR)
        if stale:
            scoring.save_cell(scores, envelope, {
                "case": case.id, "solver": "reference-only",
                "reference_class": REFERENCE_CLASS, "verdict": "ERROR",
                "note": "; ".join(stale)[:300]})
            continue
        for variant in engine_runs.CASE_VARIANTS[case.id]:
            scoring.save_cell(scores, envelope,
                              engine_runs.run_cell(exe, RESULTS, case.id, variant))
    print(scoring.summary(envelope))
    return envelope


def _g(x) -> str:
    return "" if x is None else f"{x:.3g}" if isinstance(x, float) else str(x)


def report(argv: list[str] | None = None) -> list[Path]:
    """Markdown tables of the last run (results/, not committed)."""
    from harness import scoring
    envelope = scoring.load(RESULTS / "scores.json")
    if envelope is None:
        return []
    L = [f"# {SUITE}", "", f"Engine: `{envelope.get('engine_version')}` at "
         f"`{envelope.get('engine_exe')}`, {envelope['timestamp']}", ""]
    case = None
    for c in envelope["cells"]:
        if c["case"] != case:
            case = c["case"]
            L += ["", f"## {case}", "",
                  "| variant | verdict | max error | limit | other error | its limit | note |",
                  "|---|---|---|---|---|---|---|"]
        other = next(((c[k], c.get(t)) for k, t in (
            ("max_mass_sum_error", "mass_sum_tolerance"), ("steady_error", "steady_tolerance"),
            ("max_sum_error", "sum_limit_applied")) if k in c), (None, None))
        note = c.get("note") or (f"highest rung met {_g(c['highest_rung_met'])}"
                                 if "highest_rung_met" in c else "")
        L.append(f"| {c['solver']} | {c['verdict']} | {_g(c.get('max_abs_error'))} | "
                 f"{_g(c.get('tolerance'))} | {_g(other[0])} | {_g(other[1])} | {note} |")
    path = RESULTS / "report.md"
    path.write_text("\n".join(L) + "\n", encoding="utf-8")
    return [path]


if __name__ == "__main__":
    if "--gen-refs" in sys.argv[1:]:
        print(f"wrote {len(gen_refs())} files")
        sys.exit(0)
    from harness import scoring
    if "--study" in sys.argv[1:]:
        from harness import engines
        from suites.analytical.reactions import step_study
        exe = _exe(sys.argv[1:])
        if not engines.available(exe):
            sys.exit("no engine executable: set OPENSWMM_EXE or pass --exe")
        for path in step_study.write(exe, RESULTS):
            print(path)
        sys.exit(0)
    env = run(sys.argv[1:])
    for path in report(sys.argv[1:]):
        print(f"report: {path}")
    sys.exit(scoring.exit_code(env) if env else 0)
