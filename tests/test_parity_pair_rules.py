"""Rules the parity suite applies to a case before or after comparing engines.

* A pair compares engines, never observations, so its cells are
  self_consistency; legacy engines ignore [2D_*] sections, so on a 2D deck
  only v6 runs and the rest is SKIP (#14).
* A case's declared continuity_fail_pct grades its runs: FAIL past it under
  gate: fail, a non-gating note under gate: report (#13).
"""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from harness import scoring  # noqa: E402
from suites.parity import suite  # noqa: E402

DECK = """[OPTIONS]
FLOW_ROUTING         DYNWAVE
[OUTFALLS]
;;Name  Elevation  Type   Stage
O1      0          FIXED  2.0
O2      0          FREE
"""


class FakeCase:
    def __init__(self, d: Path, inp: str, meta=None, reference_class="self_consistency"):
        d.mkdir(parents=True, exist_ok=True)
        (d / "model.inp").write_text(inp, encoding="utf-8")
        self.dir, self.id, self.tags = d, "c1", set()
        self.meta = meta or {}
        self.reference_class = reference_class

    @property
    def inp(self):
        return self.dir / "model.inp"

    def tolerances(self, rtol, atol):
        return rtol, atol


# ── deck sections ──────────────────────────────────────────────────────────

def test_sections_of_a_missing_deck_are_empty(tmp_path):
    assert suite._inp_sections(tmp_path / "none.inp") == {}


# ── one case through the sweep ─────────────────────────────────────────────

def _sweep(tmp_path, monkeypatch, inp, over, pair_ids=("swmm-5.3.0", suite.V6),
           meta=None, routing_err=None, reference_class="self_consistency"):
    """One case, one pair, a comparison whose over-tolerance series are `over`.

    Returns the pair cell, the envelope and the engines that were run."""
    case = FakeCase(tmp_path / "corpus" / "c1", inp, meta, reference_class)
    monkeypatch.setattr(suite, "RESULTS", tmp_path / "runs")
    ran = []

    def fake_run(case, engine, out_dir, *args):
        ran.append(engine.id)
        out_dir.mkdir(parents=True, exist_ok=True)
        return {"ok": True, "launched": True, "produced_output": True,
                "out": out_dir / "model.out", "routing_err": routing_err}

    per_var = {k: {"n_over_tol": n, "max_abs": float(n)} for k, n in over.items()}
    per_var["node.DEPTH"] = {"n_over_tol": 0, "max_abs": 0.0}
    offenders = sorted(({"var": k, "element": "E", "max_abs": float(n), "max_rel": 1.0,
                         "first_div_period": 0, "n_over_tol": n}
                        for k, n in over.items() if n), key=lambda o: -o["n_over_tol"])
    result = {"verdict": "FAIL" if offenders else "PASS", "per_var": per_var,
              "worst_offenders": offenders, "total_cells": 100,
              "total_over_tol": sum(over.values()), "dialects": {}, "fault": []}
    monkeypatch.setattr(suite, "_run_case", fake_run)
    monkeypatch.setattr(suite.compare, "compare_full", lambda *a, **k: result)
    pair = SimpleNamespace(a=pair_ids[0], b=pair_ids[1], rtol=1e-9, atol=1e-12,
                           gate="fail")
    reg = SimpleNamespace(active_comparisons=lambda: [pair])
    resolved = {eid: SimpleNamespace(id=eid) for eid in pair_ids}
    envelope = scoring.new_envelope("parity", "sha")
    suite._sweep_case(case, resolved, reg, tmp_path / "scores.json", envelope,
                      10, suite._Reclaimer(keep="none"))
    return next(c for c in envelope["cells"] if "pair" in c), envelope, ran


# ── pair labels and 2D decks (#14) ─────────────────────────────────────────

TWO_D = DECK + "[2D_OPTIONS]\nMESH_FILE mesh.2dm\n"


def test_a_pair_cell_is_self_consistency_whatever_the_case(tmp_path, monkeypatch):
    cell, envelope, _ = _sweep(tmp_path, monkeypatch, DECK, {},
                               reference_class="observed")
    assert cell["reference_class"] == "self_consistency"
    runs = [c for c in envelope["cells"] if "solver" in c]
    assert {c["reference_class"] for c in runs} == {"observed"}


def test_a_2d_deck_runs_v6_alone(tmp_path, monkeypatch):
    cell, envelope, ran = _sweep(tmp_path, monkeypatch, TWO_D, {"node.DEPTH": 9})
    assert ran == [suite.V6]
    legacy = next(c for c in envelope["cells"] if c.get("solver") == "swmm-5.3.0")
    assert legacy["verdict"] == "SKIP" and "[2D_*]" in legacy["note"]
    assert cell["verdict"] == "SKIP" and cell["reference_class"] == "self_consistency"
    assert scoring.exit_code(envelope) == 0


# ── declared continuity limit (#13) ────────────────────────────────────────

def _run_cell(envelope, eid=suite.V6):
    return next(c for c in envelope["cells"] if c.get("solver") == eid)


@pytest.mark.parametrize("gate, verdict, code", [("report", "PASS", 0),
                                                 ("fail", "FAIL", 1),
                                                 (None, "FAIL", 1)])
def test_a_run_past_its_declared_limit(tmp_path, monkeypatch, gate, verdict, code):
    tol = {"continuity_fail_pct": 2}
    if gate:
        tol["gate"] = gate
    _, envelope, _ = _sweep(tmp_path, monkeypatch, DECK, {},
                            meta={"tolerances": tol}, routing_err=-2.5)
    cell = _run_cell(envelope)
    assert cell["verdict"] == verdict
    assert "continuity_fail_pct of 2 %" in cell["note"]
    assert scoring.exit_code(envelope) == code


@pytest.mark.parametrize("meta, err", [({"tolerances": {"continuity_fail_pct": 2}}, 1.9),
                                       ({}, 50.0),
                                       ({"tolerances": {"continuity_fail_pct": 2}}, None)])
def test_a_run_inside_its_limit_or_with_none_passes(tmp_path, monkeypatch, meta, err):
    _, envelope, _ = _sweep(tmp_path, monkeypatch, DECK, {}, meta=meta,
                            routing_err=err)
    cell = _run_cell(envelope)
    assert cell["verdict"] == "PASS" and cell["note"] == ""
