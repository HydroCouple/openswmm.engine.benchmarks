#!/usr/bin/env python3
"""Verdict taxonomy, reference classes, scores envelope, badges, exit policy.

A suite's sweep produces one envelope:
    {"suite": str, "engine_sha": str, "timestamp": iso8601,
     "platform": str, "machine": str, "cells": [cell...]}
where each cell minimally carries {"case", "solver", "verdict", ...metrics}.
Envelopes are written incrementally (rewrite-after-each-cell) so interrupted
sweeps resume; `save_cell` implements that convention.

Verdicts (per matrix cell):
  PASS / FAIL                — graded against analytic tolerances
  BASELINE-PASS / BASELINE-FAIL — graded against a pinned baseline profile
  XFAIL                      — expected-fail ran and failed (documented reason)
  XPASS                      — expected-fail PASSED analytic tols: loud promotion candidate
  ERROR                      — nonzero exit / NaN / missing output
  SKIP                       — physics not applicable to this solver
  UNAVAILABLE                — solver/exe not present in this environment

CI gate: nonzero iff any {FAIL, BASELINE-FAIL, ERROR, XPASS}.

Engine run cells of dynamic-wave cases also carry a solver-health verdict
(harness/solver_health.py); it reuses the verdicts above, and `UNAVAILABLE`
there means no pin (over a ceiling) or no convergence figure.
"""
from __future__ import annotations

import datetime
import json
import platform
from pathlib import Path

VERDICTS = ("PASS", "FAIL", "BASELINE-PASS", "BASELINE-FAIL",
            "XFAIL", "XPASS", "ERROR", "SKIP", "UNAVAILABLE")
GATING = {"FAIL", "BASELINE-FAIL", "ERROR", "XPASS"}

# ── reference classes ──────────────────────────────────────────────────────
# What "truth" a case is graded against determines what may be computed from
# it and what a failure means. See the plan's "Reference classes" section.
#
#   analytic          closed-form exact solution      -> engine is wrong
#   manufactured      exact by construction (MMS)     -> engine is wrong
#   external_reference another tool's results         -> engines disagree
#   observed          field measurements              -> goodness of fit
#   blessed_baseline  pinned prior output @ SHA       -> behavior changed
#   self_consistency  none; invariants + parity only  -> engines differ
REFERENCE_CLASSES = ("analytic", "manufactured", "external_reference",
                     "observed", "blessed_baseline", "self_consistency")

#: Classes whose reference IS ground truth — the only ones for which error
#: norms and convergence order are meaningful, and the only ones that may be
#: reported as an accuracy (verification) claim.
TRUTH_CLASSES = {"analytic", "manufactured"}

#: Default gating policy per reference class (a case's metadata may override).
DEFAULT_GATE = {
    "analytic": "fail",
    "manufactured": "fail",
    "external_reference": "report",
    "observed": "report",
    "blessed_baseline": "fail",       # fail on drift from the pinned baseline
    "self_consistency": "parity",     # graded only by parity + invariants
}


def is_truth(reference_class: str) -> bool:
    """May accuracy metrics (L1/L2/Linf, observed order) be computed/reported?"""
    return reference_class in TRUTH_CLASSES


def check_accuracy_allowed(reference_class: str) -> None:
    """Guard: refuse to compute accuracy metrics against a non-truth reference.

    Reporting an error norm against a baseline or another engine would imply
    an accuracy claim the reference cannot support.
    """
    if not is_truth(reference_class):
        raise ValueError(
            f"accuracy metrics are not meaningful for reference class "
            f"{reference_class!r}; only {sorted(TRUTH_CLASSES)} are ground truth")


def new_envelope(suite: str, engine_sha: str) -> dict:
    # platform and machine ride on every envelope: the Nightly sweeps Linux and
    # Windows with the same suites, and a cell's timings and verdicts mean
    # nothing without the OS and architecture that produced them.
    return {"suite": suite, "engine_sha": engine_sha,
            "timestamp": datetime.datetime.now().isoformat(timespec="seconds"),
            "platform": platform.system(), "machine": platform.machine(),
            "cells": []}


def load(path: Path) -> dict | None:
    path = Path(path)
    if not path.exists():
        return None
    try:
        env = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None
    if not isinstance(env, dict):
        return None
    for cell in env.get("cells", []):
        classify_analytical_cell(env.get("suite", ""), cell)
    return env


def classify_analytical_cell(suite: str, cell: dict) -> None:
    """Resolve the reference used by legacy SWASHES and transition score files."""
    if suite not in {"swashes", "analytical/swashes", "transitions", "analytical/transitions"}:
        return
    if cell.get("mode") in {"baseline", "ci-baseline"}:
        cell["reference_class"] = "blessed_baseline"
    elif cell.get("mode") in {"analytic", "xfail"} or (
            cell.get("mode") is None and cell.get("verdict") in {"SKIP", "UNAVAILABLE"}):
        cell.setdefault("reference_class", "analytic")


def save_cell(path: Path, envelope: dict, cell: dict) -> None:
    """Replace any prior cell for the same (case, solver) and rewrite the file."""
    classify_analytical_cell(envelope.get("suite", ""), cell)
    key = (cell.get("case"), cell.get("solver"))
    envelope["cells"] = [c for c in envelope["cells"]
                         if (c.get("case"), c.get("solver")) != key]
    envelope["cells"].append(cell)
    Path(path).write_text(json.dumps(envelope, indent=2, default=str), encoding="utf-8")


def exit_code(envelope: dict) -> int:
    return 1 if any(c.get("verdict") in GATING for c in envelope["cells"]) else 0


def summary(envelope: dict) -> str:
    counts: dict[str, int] = {}
    for c in envelope["cells"]:
        v = c.get("verdict", "?")
        counts[v] = counts.get(v, 0) + 1
    parts = [f"{v}:{counts[v]}" for v in VERDICTS if v in counts]
    return f"[{envelope.get('suite', '?')}] " + " ".join(parts) if parts else "no cells"


# ── badges ─────────────────────────────────────────────────────────────────
# shields.io endpoint JSON: https://shields.io/badges/endpoint-badge
# Published with the Pages site; consumable by this repo, the engine repo, and
# any registered engine's README.

BADGE_GREEN, BADGE_YELLOW, BADGE_RED, BADGE_GREY = (
    "brightgreen", "yellow", "red", "lightgrey")


def badge(label: str, message: str, color: str) -> dict:
    return {"schemaVersion": 1, "label": label, "message": message,
            "color": color}


def _cells(envelopes: list[dict], predicate) -> list[dict]:
    return [c for env in envelopes for c in env.get("cells", []) if predicate(c)]


def badges(envelopes: list[dict], *, corpus_count: int | None = None) -> dict[str, dict]:
    """Build the badge set from one or more suite envelopes.

    `verification` counts ONLY truth-class cases (analytic + manufactured) —
    it is the sole accuracy claim. `regression` covers everything else, so a
    large corpus pass rate is never presented as an accuracy figure.
    """
    out: dict[str, dict] = {}

    ver = _cells(envelopes, lambda c: is_truth(c.get("reference_class", "")))
    if ver:
        # A skipped case is NOT a verified case. Counting SKIP toward the
        # numerator would report "17/17" for a suite that actually checked 6 —
        # the exact overclaim the verification/regression split exists to
        # prevent. Skips are excluded from the ratio and disclosed alongside it.
        unchecked = [c for c in ver
                     if c.get("verdict") in ("SKIP", "UNAVAILABLE")]
        checked = [c for c in ver if c not in unchecked]
        ok = sum(1 for c in checked
                 if c.get("verdict") in ("PASS", "BASELINE-PASS"))
        msg = f"{ok}/{len(checked)} checked" if checked else "none checked"
        if unchecked:
            msg += f" · {len(unchecked)} unchecked"
        if not checked:
            color = BADGE_GREY
        elif any(c.get("verdict") in GATING for c in checked):
            color = BADGE_RED
        elif unchecked or ok < len(checked):
            color = BADGE_YELLOW      # partial coverage or expected failures
        else:
            color = BADGE_GREEN
        out["verification"] = badge("verification", msg, color)

    reg = _cells(envelopes, lambda c: not is_truth(c.get("reference_class", "")))
    if reg:
        bad = sum(1 for c in reg if c.get("verdict") in GATING)
        out["regression"] = badge(
            "regression", "passing" if not bad else f"{bad} failing",
            BADGE_GREEN if not bad else BADGE_RED)

    par = [c for c in _cells(envelopes, lambda c: "max_rel" in c)]
    if par:
        worst = max(float(c.get("max_rel") or 0.0) for c in par)
        failed = any(c.get("verdict") in GATING for c in par)
        out["parity"] = badge(
            "parity", "fail" if failed else f"max rel {worst:.1e}",
            BADGE_RED if failed else BADGE_GREEN)

    mb = [c for c in _cells(envelopes, lambda c: "continuity_err" in c)]
    if mb:
        # This badge reports the WORST continuity error in the corpus, so it is
        # set by whichever model is most pathological — and some models are
        # pathological on purpose. A case tagged `expected_high_continuity` has
        # a committed legacy report, written by an earlier engine, already
        # showing >10% error: its mass balance is a property of the model and
        # says nothing about this engine. Those are excluded and the count is
        # DISCLOSED, never silently dropped.
        excluded = [c for c in mb if c.get("expected_high_continuity")]
        graded = [c for c in mb if not c.get("expected_high_continuity")]
        if graded:
            worst = max(abs(float(c.get("continuity_err") or 0.0)) for c in graded)
            msg = f"worst {worst:.2f}%"
            color = (BADGE_GREEN if worst <= 1
                     else BADGE_YELLOW if worst <= 5 else BADGE_RED)
        else:
            worst, msg, color = 0.0, "none graded", BADGE_GREY
        if excluded:
            msg += f" · {len(excluded)} by design"
        out["mass-balance"] = badge("mass balance", msg, color)

    st = [c for c in _cells(envelopes, lambda c: "pct_not_converging" in c)]
    if st:
        # Same rule as the mass-balance badge: a case tagged
        # `expected_not_converging` is excluded and the count disclosed.
        excluded = [c for c in st if c.get("expected_not_converging")]
        graded = [c for c in st if not c.get("expected_not_converging")]
        if graded:
            stable = sum(1 for c in graded
                         if float(c.get("pct_not_converging") or 0.0) <= 1.0)
            pct = 100.0 * stable / len(graded)
            msg = f"{pct:.0f}% stable"
            color = BADGE_GREEN if pct >= 99 else BADGE_YELLOW if pct >= 90 else BADGE_RED
        else:
            msg, color = "none graded", BADGE_GREY
        if excluded:
            msg += f" · {len(excluded)} by design"
        out["stability"] = badge("stability", msg, color)

    from . import metrics                  # metrics imports this module
    ex = metrics.excess_over_legacy(metrics.cells_of(envelopes))
    if any(x["pairs"] for x in ex.values()):
        worse = {(w["case"], w["platform"]) for x in ex.values() for w in x["worse"]}
        out["excess-over-legacy"] = badge(
            "v6 worse than legacy", f"{len(worse)} run{'s' if len(worse) != 1 else ''}" if worse else "none",
            BADGE_YELLOW if worse else BADGE_GREEN)

    if corpus_count is not None:
        out["models"] = badge("models", f"{corpus_count:,}", "blue")

    uk = [env for env in envelopes if env.get("suite") == "uk_2d" and env.get("coverage")]
    if uk:
        coverage = uk[-1]["coverage"]
        executed = coverage.get("executed", 0)
        requested = coverage.get("requested", 0)
        out["uk-2d-coverage"] = badge(
            "UK 2D coverage", f"{executed}/{requested} requested · validation pending",
            BADGE_YELLOW if executed else BADGE_GREY)

    river = [env for env in envelopes if env.get("suite") == "uk_river" and env.get("coverage")]
    if river:
        coverage = river[-1]["coverage"]
        executed = coverage.get("executed", 0)
        requested = coverage.get("requested", 0)
        out["uk-river-coverage"] = badge(
            "UK river coverage", f"{executed}/{requested} requested · validation pending",
            BADGE_YELLOW if executed else BADGE_GREY)

    # A run that graded nothing must say so. Without this the only badge left
    # is a cheerful corpus count, which reads as health for a run that never
    # happened.
    total_cells = sum(len(env.get("cells", [])) for env in envelopes)
    if not total_cells:
        out["status"] = badge("status", "no results", BADGE_RED)

    return out


def write_badges(dest: Path, badge_map: dict[str, dict]) -> list[Path]:
    """Write one endpoint-JSON file per badge; returns the paths written."""
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    written = []
    for name, payload in badge_map.items():
        p = dest / f"{name}.json"
        p.write_text(json.dumps(payload), encoding="utf-8")
        written.append(p)
    return written
