"""Per-case solver-health verdict (harness/solver_health.py) and its pin tool.

Needs no engine: cells are plain dicts shaped like the parity suite's engine
run cells, and the pin files are written to tmp_path.
"""
from __future__ import annotations

import functools
import json
import sys
from types import SimpleNamespace

import pytest

from harness import scoring, solver_health as sh

sys.path.insert(0, str(sh.REPO_ROOT / "tools"))
import solver_health_pins as pin_tool  # noqa: E402

ENG = "openswmm-v6"


def cell(nc, ce, case="c", **extra):
    return {"case": case, "solver": ENG, "verdict": "PASS",
            "pct_not_converging": nc, "continuity_err": ce, **extra}


def case(tags=(), xfail=False, routing="DYNWAVE", engine="*"):
    meta = {"routing": routing}
    if xfail:
        meta["expected_failures"] = [{"engine": engine, "check": sh.CHECK,
                                      "issue": "org/repo#1", "reason": "known defect"}]
    return SimpleNamespace(meta=meta, tags=set(tags))


def graded(c, k, pins=None):
    sh.apply(c, k, pins)
    return c["verdict"], c.get("health")


PINS = {"c": (20.0, 5.0)}      # a case pinned at 20 % not converging, 5 % continuity


# ── tier 1: the ceiling ────────────────────────────────────────────────────

def test_at_the_ceiling_passes():
    assert graded(cell(1.0, -1.0), case(), {}) == ("PASS", "pass")


@pytest.mark.parametrize("nc, ce", [(1.01, 0.0), (0.0, 1.01), (0.0, -1.01)])
def test_just_over_the_ceiling_fails(nc, ce):
    assert graded(cell(nc, ce), case(), {}) == ("FAIL", "worse")


def test_a_new_case_over_the_ceiling_fails_even_with_other_pins():
    assert graded(cell(30.0, 0.1, case="new"), case(), PINS) == ("FAIL", "worse")


# ── tier 2: pins ───────────────────────────────────────────────────────────

def test_pinned_and_equal_is_a_baseline_pass():
    assert graded(cell(20.0, -5.0), case(), PINS) == ("BASELINE-PASS", "pinned")


def test_pinned_within_the_tolerance_passes_and_just_past_it_fails():
    assert graded(cell(20.0 + sh.TOL_NC, 5.0), case(), PINS)[0] == "BASELINE-PASS"
    assert graded(cell(20.0 + sh.TOL_NC + 0.01, 5.0), case(), PINS) == ("BASELINE-FAIL", "worse")
    assert graded(cell(20.0, 5.0 + sh.TOL_CE), case(), PINS)[0] == "BASELINE-PASS"
    assert graded(cell(20.0, -(5.0 + sh.TOL_CE + 0.01)), case(), PINS) == ("BASELINE-FAIL", "worse")


def test_pinned_and_improved_past_the_tolerance_is_xpass_which_gates():
    c = cell(19.0, 5.0)
    assert graded(c, case(), PINS) == ("XPASS", "improved")
    assert c["verdict"] in scoring.GATING
    assert graded(cell(20.0 - sh.TOL_NC, 5.0), case(), PINS)[0] == "BASELINE-PASS"


def test_a_half_under_its_ceiling_is_still_held_to_the_ceiling():
    """Pinned for continuity at 5 %; its non-convergence pin (0.4) is under the ceiling."""
    pins = {"c": (0.4, 5.0)}
    assert graded(cell(0.9, 5.0), case(), pins)[0] == "BASELINE-PASS"
    assert graded(cell(1.2, 5.0), case(), pins) == ("BASELINE-FAIL", "worse")


def test_no_pin_file_for_the_platform_is_unpinned_never_pass():
    c = cell(30.0, 0.1)
    assert graded(c, case(), None) == ("UNAVAILABLE", "unpinned")
    assert c["verdict"] not in scoring.GATING
    assert "30" in c["note"]


def test_no_pin_file_still_passes_a_healthy_case():
    assert graded(cell(0.5, 0.2), case(), None) == ("PASS", "pass")


# ── tags and known defects ─────────────────────────────────────────────────

def test_expected_not_converging_is_excluded_from_the_check():
    k = case(tags={sh.TAG_NC, sh.TAG_CE})
    assert graded(cell(99.9, 40.0), k, {}) == ("PASS", "tagged")


def test_expected_high_continuity_exempts_only_the_continuity_half():
    k = case(tags={sh.TAG_CE})
    assert graded(cell(0.5, 40.0), k, {}) == ("PASS", "pass")
    assert graded(cell(50.0, 40.0), k, {}) == ("FAIL", "worse")


def test_expected_fail_is_xfail_while_over_and_xpass_when_healthy():
    k = case(xfail=True)
    assert graded(cell(0.0, -26.8), k, {}) == ("XFAIL", "worse")
    assert graded(cell(0.0, -0.2), case(xfail=True), {}) == ("XPASS", "pass")


def test_an_engine_specific_expected_fail_applies_to_that_engine_only():
    k = case(xfail=True, engine=ENG)
    assert graded(cell(0.0, -26.8), k, {}) == ("XFAIL", "worse")
    legacy = cell(0.0, -26.8) | {"solver": "swmm-5.3.0"}
    assert graded(legacy, k, {}) == ("FAIL", "worse")
    healthy = cell(0.0, -0.2) | {"solver": "swmm-5.3.0"}
    assert graded(healthy, k, {}) == ("PASS", "pass")      # no XPASS on the other engine
    assert sh.health_xfail(k.meta, "swmm-5.3.0") is None
    assert sh.health_xfail(k.meta, ENG) is not None


def test_a_star_or_absent_engine_entry_applies_to_every_engine():
    for k in (case(xfail=True), case(xfail=True, engine="*")):
        assert sh.health_xfail(k.meta, "swmm-5.3.0") and sh.health_xfail(k.meta, ENG)
    k = case(xfail=True)
    del k.meta["expected_failures"][0]["engine"]
    assert sh.health_xfail(k.meta, "swmm-5.3.0")
    assert graded(cell(0.0, -26.8) | {"solver": "swmm-5.3.0"}, k, {}) == ("XFAIL", "worse")


def test_expected_fail_still_fails_when_worse_than_its_pin():
    assert graded(cell(20.0, 9.0), case(xfail=True), PINS) == ("BASELINE-FAIL", "worse")
    assert graded(cell(20.0, 5.0), case(xfail=True), PINS) == ("XFAIL", "pinned")


def test_expected_fail_is_not_hidden_by_the_continuity_tag():
    """extran3-noinflow: the tag would exempt the very figure that is the defect."""
    k = case(tags={sh.TAG_CE}, xfail=True)
    assert graded(cell(0.0, -26.8), k, {}) == ("XFAIL", "worse")


def test_expected_fail_note_names_the_issue():
    c = cell(0.0, -26.8)
    sh.apply(c, case(xfail=True), {})
    assert "org/repo#1" in c["note"]


def test_expected_fail_note_keeps_the_measured_value_when_the_reason_is_long():
    k = case(xfail=True)
    k.meta["expected_failures"][0]["reason"] = "long reason " * 40
    c = cell(0.0, -26.8)
    sh.apply(c, k, {})
    assert len(c["note"]) == 280
    assert c["note"].startswith("continuity 26.8 over ceiling 1")


# ── cells that cannot be graded ────────────────────────────────────────────

@pytest.mark.parametrize("nc, ce", [(None, 0.1), (0.1, None), (None, None),
                                    (float("nan"), 0.1)])
def test_a_missing_convergence_figure_is_reported_not_passed(nc, ce):
    c = cell(nc, ce)
    assert graded(c, case(), {}) == ("UNAVAILABLE", "no_data")
    assert "no " in c["note"]


def test_a_missing_figure_of_an_exempt_half_is_not_missing():
    k = case(tags={sh.TAG_CE})
    assert graded(cell(0.1, None), k, {}) == ("PASS", "pass")


def test_other_cells_are_left_alone():
    assert graded(cell(50.0, 50.0), case(routing="KINWAVE"), {}) == ("PASS", None)
    c = cell(50.0, 50.0)
    c["verdict"] = "ERROR"
    assert graded(c, case(), {}) == ("ERROR", None)


def test_a_trimmed_run_is_graded_like_any_other():
    assert graded(cell(50.0, 0.0, trimmed=True), case(), {}) == ("FAIL", "worse")


def test_the_dynamic_wave_tag_stands_in_when_routing_is_not_recorded():
    k = SimpleNamespace(meta={}, tags={"dynamic_wave"})
    assert graded(cell(50.0, 0.0), k, {}) == ("FAIL", "worse")


# ── exit policy and badge ──────────────────────────────────────────────────

@pytest.mark.parametrize("nc, ce, k, pins, gates", [
    (50.0, 0.0, case(), {}, True),                           # FAIL
    (30.0, 5.0, case(), PINS, True),                         # BASELINE-FAIL
    (10.0, 5.0, case(), PINS, True),                         # XPASS (improved)
    (50.0, 0.0, case(), None, False),                        # UNAVAILABLE (unpinned)
    (0.0, -26.8, case(xfail=True), {}, False),               # XFAIL
    (20.0, 5.0, case(), PINS, False),                        # BASELINE-PASS
])
def test_which_health_verdicts_fail_the_night(nc, ce, k, pins, gates):
    env = scoring.new_envelope("parity", "sha")
    c = cell(nc, ce)
    sh.apply(c, k, pins)
    env["cells"].append(c)
    assert (scoring.exit_code(env) == 1) is gates


def _stability(cells):
    env = scoring.new_envelope("parity", "sha")
    env["cells"] = cells
    return scoring.badges([env])["stability"]


def test_stability_badge_counts_by_design_cases_instead_of_grading_them():
    b = _stability([cell(0.1, 0.1, case="a"), cell(0.2, 0.1, case="b"),
                    cell(99.0, 0.1, case="x", expected_not_converging=True)])
    assert b["message"] == "100% stable · 1 by design"
    assert b["color"] == scoring.BADGE_GREEN


def test_stability_badge_without_exclusions_is_unchanged():
    assert _stability([cell(0.1, 0.1), cell(50.0, 0.1, case="b")])["message"] == "50% stable"


def test_stability_badge_with_everything_excluded_is_grey_not_green():
    b = _stability([cell(99.0, 0.1, expected_not_converging=True)])
    assert b["message"] == "none graded · 1 by design"
    assert b["color"] == scoring.BADGE_GREY


# ── pin files and the regeneration tool ────────────────────────────────────

def test_load_pins_reads_the_file_and_reports_a_missing_one(tmp_path):
    assert sh.load_pins("Linux", ENG, tmp_path) is None
    sh.pin_path("Linux", ENG, tmp_path).write_text(
        "# a comment\ncase,pct_not_converging,continuity_err\nc,12.5,-3.25\n", encoding="utf-8")
    assert sh.load_pins("Linux", ENG, tmp_path) == {"c": (12.5, 3.25)}


def test_a_missing_pin_file_is_an_error_on_a_pinned_platform_only(tmp_path):
    assert sh.require_pins("macOS", ENG, tmp_path) is None
    assert sh.load_pins("Darwin", ENG, tmp_path) is None
    for platform in sh.PINNED_PLATFORMS:
        with pytest.raises(FileNotFoundError):
            sh.require_pins(platform, ENG, tmp_path)
    sh.pin_path("Linux", ENG, tmp_path).write_text(
        "case,pct_not_converging,continuity_err\nc,12.5,-3.25\n", encoding="utf-8")
    assert sh.require_pins("Linux", ENG, tmp_path) == {"c": (12.5, 3.25)}


def _scores(tmp_path, name, cells, platform="Linux", sha="abc"):
    f = tmp_path / name / "scores_nightly.json"
    f.parent.mkdir(parents=True)
    f.write_text(json.dumps({"suite": "parity", "engine_sha": sha, "platform": platform,
                             "cells": cells}), encoding="utf-8")
    return f.parent


def _cells(case_id, v6, legacy):
    return [dict(cell(*v6, case=case_id)),
            dict(cell(*legacy, case=case_id), solver="swmm-5.3.0")]


def _cases(**by_id):
    return {k: v for k, v in by_id.items()}


def test_the_tool_pins_only_cases_over_a_ceiling_and_skips_exempt_halves(tmp_path):
    folder = _scores(tmp_path, "s", sum([
        _cells("healthy", (0.1, 0.1), (0.1, 0.1)),
        _cells("slow", (12.0, 0.2), (12.0, 0.2)),
        _cells("tagged", (90.0, 40.0), (90.0, 40.0)),
        _cells("ehc-only", (0.5, 40.0), (0.5, 40.0)),
    ], []))
    platform, sha, runs = pin_tool.collect([folder])
    pins = pin_tool.build(runs, _cases(
        healthy=case(), slow=case(), tagged=case(tags={sh.TAG_NC, sh.TAG_CE}),
        **{"ehc-only": case(tags={sh.TAG_CE})}))
    assert (platform, sha) == ("Linux", "abc")
    assert pins[ENG] == {"slow": (12.0, 0.2)}
    assert pins["swmm-5.3.0"] == {"slow": (12.0, 0.2)}


def test_the_tool_pins_both_engines_at_the_better_value_when_they_disagree(tmp_path):
    folder = _scores(tmp_path, "s", _cells("flume", (1.0, 30.0), (1.0, 2.0)))
    _p, _s, runs = pin_tool.collect([folder])
    pins = pin_tool.build(runs, _cases(flume=case()))
    assert pins[ENG]["flume"] == pins["swmm-5.3.0"]["flume"] == (1.0, 2.0)


def test_the_tool_pins_an_engine_with_its_own_expected_fail_at_its_own_value(tmp_path):
    folder = _scores(tmp_path, "s", _cells("flume", (1.0, 29.0), (0.2, 6.8)))
    _p, _s, runs = pin_tool.collect([folder])
    pins = pin_tool.build(runs, _cases(flume=case(xfail=True, engine=ENG)))
    assert pins[ENG]["flume"] == (1.0, 29.0)
    assert pins["swmm-5.3.0"]["flume"] == (0.2, 6.8)
    # an expected-fail for every engine does not change the better-engine rule
    pins = pin_tool.build(runs, _cases(flume=case(xfail=True)))
    assert pins[ENG]["flume"] == pins["swmm-5.3.0"]["flume"] == (0.2, 6.8)


def test_the_tool_refuses_mixed_platforms_and_commits(tmp_path):
    a = _scores(tmp_path, "a", _cells("c", (1, 1), (1, 1)))
    b = _scores(tmp_path, "b", _cells("c", (1, 1), (1, 1)), platform="Windows")
    with pytest.raises(SystemExit):
        pin_tool.collect([a, b])


def test_the_tool_reports_every_moved_pin():
    old = {"a": (10.0, 2.0), "b": (10.0, 2.0), "gone": (5.0, 0.1)}
    new = {"a": (8.0, 2.0), "b": (12.0, 2.0), "fresh": (3.0, 0.0)}
    kinds = {c: k for k, c, _t in pin_tool.diff(old, new)}
    assert kinds == {"a": "lowered", "b": "raised", "gone": "removed", "fresh": "added"}


def test_the_tool_refuses_to_raise_a_pin_without_an_issue(tmp_path, monkeypatch):
    k = case()
    k.id = "b"
    monkeypatch.setattr(pin_tool.corpus, "load", lambda: [k])
    folder = _scores(tmp_path, "s", _cells("b", (12.0, 2.0), (12.0, 2.0)))
    out = tmp_path / "pins"
    path = sh.pin_path("Linux", ENG, out)
    path.parent.mkdir()
    path.write_text("case,pct_not_converging,continuity_err\nb,10.0,2.0\n", encoding="utf-8")
    assert pin_tool.main([str(folder), "--out", str(out)]) == 1
    assert sh.load_pins("Linux", ENG, out) == {"b": (10.0, 2.0)}
    assert pin_tool.main([str(folder), "--out", str(out), "--allow-raise", "org/repo#9"]) == 0
    assert sh.load_pins("Linux", ENG, out) == {"b": (12.0, 2.0)}


def test_the_tool_needs_an_issue_to_add_a_pin_to_an_existing_file_and_records_it(tmp_path, monkeypatch):
    k = case()
    k.id = "new"
    monkeypatch.setattr(pin_tool.corpus, "load", lambda: [k])
    folder = _scores(tmp_path, "s", _cells("new", (40.0, 0.2), (40.0, 0.2)))
    out = tmp_path / "pins"
    path = sh.pin_path("Linux", ENG, out)
    path.parent.mkdir()
    path.write_text("# b: org/repo#1\ncase,pct_not_converging,continuity_err\nb,10.0,2.0\n", encoding="utf-8")
    assert pin_tool.main([str(folder), "--out", str(out)]) == 1
    assert "new" not in (sh.load_pins("Linux", ENG, out) or {})
    assert pin_tool.main([str(folder), "--out", str(out), "--allow-raise", "org/repo#9"]) == 0
    assert sh.load_pins("Linux", ENG, out) == {"new": (40.0, 0.2)}
    assert pin_tool.issue_notes(path) == {"new": "org/repo#9"}


def test_the_tool_keeps_the_pin_of_a_case_that_did_not_run(tmp_path, monkeypatch):
    ran, absent, reported = case(), case(), limited(2, "report")
    ran.id, absent.id, reported.id = "ran", "absent", "reported"
    monkeypatch.setattr(pin_tool.corpus, "load", lambda: [ran, absent, reported])
    folder = _scores(tmp_path, "s", _cells("ran", (0.0, 0.2), (0.0, 0.2)))
    out = tmp_path / "pins"
    path = sh.pin_path("Linux", ENG, out)
    path.parent.mkdir()
    path.write_text("case,pct_not_converging,continuity_err\nabsent,10.0,2.0\n"
                    "ran,10.0,2.0\nreported,10.0,5.0\n", encoding="utf-8")
    assert pin_tool.main([str(folder), "--out", str(out)]) == 0
    assert sh.load_pins("Linux", ENG, out) == {"absent": (10.0, 2.0)}


def test_the_tool_seeds_a_new_pin_file_without_an_issue(tmp_path, monkeypatch):
    k = case()
    k.id = "slow"
    monkeypatch.setattr(pin_tool.corpus, "load", lambda: [k])
    folder = _scores(tmp_path, "s", _cells("slow", (12.0, 0.2), (12.0, 0.2)))
    out = tmp_path / "pins"
    assert pin_tool.main([str(folder), "--out", str(out)]) == 0
    assert sh.load_pins("Linux", ENG, out) == {"slow": (12.0, 0.2)}


# ── the corpus cases this check was applied to ─────────────────────────────

@functools.lru_cache(maxsize=1)
def _corpus():
    from harness import corpus
    return corpus.load()


def _corpus_case(case_id):
    return next(c for c in _corpus() if c.id == case_id)


def test_still_water_slot_case_has_no_expected_fail_after_the_slot_ledger_fix():
    k = _corpus_case("still-slot-2p0")
    assert k.reference_class == "self_consistency"
    assert sh.health_xfail(k.meta) is None
    # measured 0.000 % at engine 7578da65 passes; the pre-fix -7.757 % would fail
    assert graded(cell(0.0, 0.0), k, {}) == ("PASS", "pass")
    assert graded(cell(0.0, -7.757), k, {})[0] == "FAIL"


def test_parity_pair_grading_ignores_health_entries():
    """`check: solver_health` entries must not turn a parity PASS into XPASS."""
    k = _corpus_case("extran3-noinflow")
    assert sh.health_xfail(k.meta)["issue"] == "HydroCouple/openswmm.engine#258"
    pair_entries = [x for x in k.meta["expected_failures"]
                    if not x.get("report_error") and not x.get("check")]
    assert pair_entries == []


def test_every_expected_not_converging_case_is_also_expected_high_continuity():
    tagged = [c for c in _corpus() if sh.TAG_NC in c.tags]
    assert len(tagged) == 20
    assert all(sh.TAG_CE in c.tags for c in tagged)


# ── a case's own tolerances ────────────────────────────────────────────────

def limited(limit=None, gate=None, **kw):
    k = case(**kw)
    k.meta["tolerances"] = {n: v for n, v in (("continuity_fail_pct", limit),
                                              ("gate", gate)) if v is not None}
    return k


@pytest.mark.parametrize("limit, ce, want", [
    (2, 1.34, ("PASS", "pass")), (2, -2.01, ("FAIL", "worse")),
    (0.5, 0.6, ("FAIL", "worse")), (None, 1.34, ("FAIL", "worse"))])
def test_a_declared_continuity_limit_replaces_the_ceiling(limit, ce, want):
    assert graded(cell(0.0, ce), limited(limit), {}) == want


@pytest.mark.parametrize("nc, ce, pins, health", [
    (50.0, 0.0, {}, "worse"), (0.0, 2.5, {}, "worse"),
    (30.0, 5.0, PINS, "worse"), (10.0, 5.0, PINS, "improved")])
def test_a_report_gate_case_is_noted_and_never_gates(nc, ce, pins, health):
    c = cell(nc, ce)
    assert graded(c, limited(2, "report"), pins) == ("PASS", health)
    assert "solver health: " in c["note"]


def test_the_tool_pins_against_a_declared_continuity_limit():
    runs = {ENG: {"in": [0.0, 1.34], "past": [0.0, 2.5]}}
    cases = {"in": limited(2), "past": limited(2)}
    assert pin_tool.build(runs, cases) == {ENG: {"past": (0.0, 2.5)}}


@pytest.mark.parametrize("suffix", ["s1", "s1-legacy-orifice", "s2", "s3", "s4"])
def test_rubinato_flume_decks_are_held_to_their_declared_limit(suffix):
    k = _corpus_case(f"rubinato-2017-flume-steady-{suffix}")
    assert sh.health_xfail(k.meta) is None
    assert graded(cell(0.0, 1.34, case=k.id), k, {}) == ("PASS", "pass")
    assert graded(cell(0.0, 21.457, case=k.id), k, {}) == ("PASS", "worse")
