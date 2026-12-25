"""Engine-run side of the reactions suite, checked without an engine.

Deck generation is deterministic and carries the sections each case needs;
every grader passes on output built from the reference and fails on output
that is wrong, so none can pass vacuously; a missing executable gives
UNAVAILABLE for every cell and never a PASS.

Files these tests write go under ``results/_tests/analytical_reactions``
(ignored by git, open to review). The one test that runs an engine is
skipped unless OPENSWMM_EXE points at one.
"""
from __future__ import annotations

import math
import os
import re
import sys
from pathlib import Path

import numpy as np
import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from harness import engines, scoring, suites as registry                 # noqa: E402
from suites.analytical import refkit                                     # noqa: E402
from suites.analytical.reactions import cases as C, decks as D           # noqa: E402
from suites.analytical.reactions import engine_runs as E, references as R  # noqa: E402

SUITE = "analytical/reactions"
WORK = REPO_ROOT / "results" / "_tests" / "analytical_reactions"
HOUR = 3600.0


def _variant(case: str, label: str) -> dict:
    return next(v for v in E.CASE_VARIANTS[case] if v["label"] == label)


# ═══ decks ══════════════════════════════════════════════════════════════════
def _section(text: str, name: str) -> list[str]:
    """Data rows of one [SECTION] of a deck or component file."""
    rows, inside = [], False
    for line in text.splitlines():
        if line.startswith("["):
            inside = line.strip().upper() == f"[{name}]"
        elif inside and line.strip() and not line.startswith(";"):
            rows.append(line.strip())
    return rows


def _option(inp: str, key: str) -> str:
    return next(r.split(None, 1)[1] for r in _section(inp, "OPTIONS") if r.split()[0] == key)


DECK_CALLS = [
    lambda: D.chain_deck(1.0, 5.0, "LEGACY"),
    lambda: D.chain_deck(0.5, 0.1, "EULERIAN_ARD", 1, 50.0),
    lambda: D.chain_deck(5.0, 25.0, "LAGRANGIAN", 5, options=("MAX_SEGMENTS_PER_LINK 500",)),
    lambda: D.reversible_deck(1e-2, "EUL", "LEGACY"),
    lambda: D.reversible_deck(1e6, "BDF2", "LAGRANGIAN"),
    lambda: D.reversible_deck(10.0, "RK5", "EULERIAN_ARD", "equil"),
    lambda: D.age_tank_deck(4.0, 0.0, "LEGACY"),
    lambda: D.age_conduit_deck(1.0, "EULERIAN_ARD", 4, 12.5),
    lambda: D.age_conduit_deck(0.0, "LEGACY", 20),
]


@pytest.mark.parametrize("call", DECK_CALLS)
def test_decks_are_deterministic_and_complete(call):
    first, second = call(), call()
    assert first == second
    inp = next(text for name, text in first.items() if name.endswith(".inp"))
    for section in ("TITLE", "OPTIONS", "OUTFALLS", "PROCESS_COMPONENTS", "REPORT"):
        assert f"[{section}]" in inp, section
    assert _option(inp, "FLOW_UNITS") == "CMS"
    assert _option(inp, "VARIABLE_STEP") == "0"
    assert _option(inp, "QUALITY_SOLVER") in C.SOLVERS
    # every component file the deck names is in the set, and nothing else is
    named = set(re.findall(r'config="([^"]+)"', inp))
    assert named == {n for n in first if not n.endswith(".inp")}
    for text in first.values():
        assert "\r" not in text and text.isascii()


def test_writing_a_deck_gives_the_same_bytes_each_time():
    files = D.chain_deck(2.0, 0.4, "EULERIAN_ARD", 1, 10.0)
    for run in ("a", "b"):
        D.write(WORK / "deck_bytes" / run, files)
    for name, text in files.items():
        a, b = ((WORK / "deck_bytes" / run / name).read_bytes() for run in ("a", "b"))
        assert a == b == text.encode("utf-8")


def test_channel_is_in_uniform_flow_at_the_case_velocity():
    g = D.channel_geometry(C.CH_L, C.CH_U)
    radius = g["area_m2"] / (g["width_m"] + 2 * g["depth_m"])
    manning_velocity = radius ** (2 / 3) * math.sqrt(g["slope"]) / D.CHANNEL_MANNING_N
    assert manning_velocity == pytest.approx(C.CH_U, rel=1e-12)
    assert g["flow_cms"] == pytest.approx(C.CH_U * g["area_m2"])
    for n in (1, 4, 20):
        inp = D.age_conduit_deck(0.0, "LEGACY", n)["conduit.inp"]
        conduits = [r.split() for r in _section(inp, "CONDUITS")]
        junctions = [r.split() for r in _section(inp, "JUNCTIONS")]
        outfall = _section(inp, "OUTFALLS")[0].split()
        assert len(conduits) == n and len(junctions) == n
        assert sum(float(c[3]) for c in conduits) == pytest.approx(C.AC_L)
        assert all(float(c[7]) == pytest.approx(g["flow_cms"]) for c in conduits)
        assert all(float(j[3]) == g["depth_m"] for j in junctions)
        # the bed falls by slope x length, and the outfall holds the uniform depth
        assert float(junctions[0][1]) - float(outfall[1]) == pytest.approx(g["slope"] * C.AC_L)
        assert outfall[2] == "FIXED"
        assert float(outfall[3]) - float(outfall[1]) == pytest.approx(g["depth_m"])
        assert D.channel_nodes(n)[-1] == outfall[0]
        flow = [r.split() for r in _section(inp, "INFLOWS")]
        assert flow == [["N0", "FLOW", '""', "FLOW", "1.0", "1.0", "1"]]


def test_chain_deck_carries_the_case_rates_and_the_inlet():
    files = D.chain_deck(2.0, 10.0, "EULERIAN_ARD", 1, 50.0)
    assert set(files) == {"chain.inp", "chain.rxn", "chain.ard"}
    rxn = files["chain.rxn"]
    coeff = {r.split()[1]: float(r.split()[2]) for r in _section(rxn, "REACTION_COEFFICIENTS")}
    assert coeff == {"k1": pytest.approx(2.0 / C.CH_TAU), "k2": pytest.approx(10.0 / C.CH_TAU)}
    assert _section(rxn, "REACTION_SPECIES") == ["BULK A MG", "BULK B MG", "BULK C MG"]
    assert _section(rxn, "REACTION_PIPES") == ["RATE A -k1*A", "RATE B k1*A - k2*B",
                                               "RATE C k2*B"]
    assert "RATE_UNITS SEC" in _section(rxn, "REACTION_OPTIONS")
    assert 'N0 A "" CONCEN 1.0 1.0 1.0' in _section(files["chain.inp"], "INFLOWS")
    assert _section(files["chain.ard"], "TRANSPORT_OPTIONS") == ["DISPERSION OFF",
                                                                 "TARGET_DX 50"]
    assert _option(files["chain.inp"], "ROUTING_STEP") == "5"
    # the run is long enough for the slowest model to settle, and reports
    # often enough to see an outlet that does not
    assert D.CHAIN_END_S >= 15 * C.CH_TAU and D.CHAIN_REPORT_S <= C.CH_TAU / 10
    assert set(D.chain_deck(1.0, 1.0, "LAGRANGIAN")) == {"chain.inp", "chain.rxn"}
    assert "MAX_SEGMENTS_PER_LINK 500" in _section(
        D.chain_deck(1.0, 1.0, "LAGRANGIAN", options=("MAX_SEGMENTS_PER_LINK 500",))["chain.inp"],
        "OPTIONS")


@pytest.mark.parametrize("s", C.RV_LADDER)
def test_reversible_deck_carries_the_rung(s):
    files = D.reversible_deck(s, "ROS2", "LEGACY")
    rxn, inp = files["reversible.rxn"], files["reversible.inp"]
    k = {r.split()[1]: float(r.split()[2]) for r in _section(rxn, "REACTION_COEFFICIENTS")}
    assert (k["kf"] + k["kr"]) * C.RV_DT == pytest.approx(s, rel=1e-12)
    assert k["kf"] / k["kr"] == pytest.approx(C.RV_K, rel=1e-12)
    row = next(r for r in E.reference("reversible-equilibrium-stiff")
               if r["rate_times_step"] == s)
    assert k["kf"] == pytest.approx(row["kf_per_s"], rel=1e-9)
    assert "SOLVER ROS2" in _section(rxn, "REACTION_OPTIONS")
    laws = ["RATE A -kf*A + kr*B", "RATE B kf*A - kr*B"]
    assert _section(rxn, "REACTION_PIPES") == laws == _section(rxn, "REACTION_TANKS")
    assert _section(rxn, "REACTION_QUALITY") == ["GLOBAL A 1", "GLOBAL B 0"]
    assert float(_option(inp, "ROUTING_STEP")) == C.RV_DT
    assert _option(inp, "REPORT_STEP") == "00:01:00" and _option(inp, "END_TIME") == "01:40:00"
    assert not _section(inp, "INFLOWS")          # a closed volume


def test_reversible_equilibrium_form_deck():
    rxn = D.reversible_deck(100.0, "RK5", "LEGACY", "equil")["reversible.rxn"]
    assert _section(rxn, "REACTION_SPECIES") == ["BULK A MG", "BULK B MG", "BULK TOT MG"]
    laws = ["EQUIL A kf*A - kr*(TOT - A)", "FORMULA B TOT - A"]
    assert _section(rxn, "REACTION_PIPES") == laws == _section(rxn, "REACTION_TANKS")
    assert "GLOBAL TOT 1" in _section(rxn, "REACTION_QUALITY")


def test_age_decks_carry_the_sources_and_the_residence_time():
    files = D.age_tank_deck(4.0, 10.0, "LAGRANGIAN")
    inp = files["tank.inp"]
    assert _option(inp, "WATER_AGE") == "ON"
    assert _section(files["tank.age"], "WATER_AGE_SOURCES") == [
        "EXTERNAL_INFLOW GLOBAL 4", "INITIAL_STATE GLOBAL 10"]
    area = float(_section(inp, "STORAGE")[0].split()[7])
    depth = float(_section(inp, "STORAGE")[0].split()[3])
    inflow = float(_section(inp, "INFLOWS")[0].split()[-1])
    drain = float(_section(inp, "OUTLETS")[0].split()[5])
    assert area * depth / inflow == pytest.approx(C.AT_TAU_H * HOUR)
    assert drain == inflow                      # constant volume
    conduit = D.age_conduit_deck(C.AC_AIN_H, "LEGACY")
    assert _section(conduit["conduit.age"], "WATER_AGE_SOURCES") == [
        "EXTERNAL_INFLOW GLOBAL 1", "INITIAL_STATE GLOBAL 0"]
    assert _option(conduit["conduit.inp"], "END_TIME") == "02:46:40"       # 10000 s
    assert _option(conduit["conduit.inp"], "REPORT_STEP") == "00:04:10"    # 250 s
    assert all(t % D.AGE_CONDUIT_REPORT_S == 0 for t in C.AC_TIMES)


def test_decks_refuse_what_the_engine_would_not_mean():
    with pytest.raises(AssertionError):
        D.chain_deck(1.0, 1.0, "KINEMATIC")
    with pytest.raises(AssertionError):
        D.chain_deck(1.0, 1.0, "LEGACY", 1, 50.0)        # TARGET_DX is an ARD option
    with pytest.raises(AssertionError):
        D.reversible_deck(1.0, "RK5", "LEGACY", "formula")


# ═══ variants ═══════════════════════════════════════════════════════════════
@pytest.mark.parametrize("case", C.CASES, ids=lambda c: c.id)
def test_variants_cover_every_solver_the_case_names(case):
    variants = E.CASE_VARIANTS[case.id]
    labels = [v["label"] for v in variants]
    assert len(set(labels)) == len(labels)
    assert {v["solver"] for v in variants if not v["extra"]} == set(case.solvers)
    header = set(E.reference(case.id)[0])
    tol = E.tolerance(case.id)
    for v in variants:
        assert v["label"].split("/")[0] == v["solver"]
        if "columns" in v:
            assert {f"{s}_{v['columns']}" for s in "abc"} <= header
            assert isinstance(tol[v["limit"]], float)
        if "column" in v:
            assert v["column"] in header
        if "set" in v:
            assert f"age_{v['set']}_h" in header
        assert not v["extra"] or v["note"].startswith("extra:")


def test_every_integrator_runs_on_every_transport_solver():
    rate = {(v["solver"], v["integrator"]) for v in E.REVERSIBLE_VARIANTS if v["form"] == "rate"}
    assert rate == {(s, i) for s in C.SOLVERS for i in C.INTEGRATORS}
    assert {v["solver"] for v in E.REVERSIBLE_VARIANTS if v["form"] == "equil"} == set(C.SOLVERS)


def test_tolerances_and_reference_are_read_not_restated():
    for case in C.CASES:
        assert E.tolerance(case.id) == case.tolerance
        text = (C.CASES_DIR / case.id / "reference.csv").read_text(encoding="utf-8")
        rows = E.reference(case.id)
        assert len(rows) == len(case.table().rows)
        last = [float(x) for x in text.strip().splitlines()[-1].split(",")]
        assert list(rows[-1].values()) == last


# ═══ synthetic engine output ════════════════════════════════════════════════
class SyntheticOut:
    """Stands in for harness.readers.Out: series by (element, variable)."""
    err_code = 0
    flow_units = "CMS"

    def __init__(self, species, step_s: float, n_periods: int):
        self.pollut_ids, self.step, self.n_periods = list(species), step_s, n_periods
        self.node, self.link = {}, {}

    @property
    def t(self) -> np.ndarray:
        return self.step * np.arange(1, self.n_periods + 1)

    def datetimes(self) -> np.ndarray:
        return 46023.0 + self.t / 86400.0

    def _full(self, values) -> np.ndarray:
        a = np.asarray(values, dtype=float)
        return np.full(self.n_periods, float(a)) if a.ndim == 0 else a

    def node_series(self, name, var):
        return self._full(self.node[(name, var)])

    def link_series(self, name, var):
        return self._full(self.link[(name, var)])


def _f32(x):
    """What the .out file would hold: single precision."""
    return np.asarray(x, dtype=np.float32).astype(float)


# ── chain ───────────────────────────────────────────────────────────────────
CHAIN_REF = E.reference("chain-plug-flow")
CHAIN_TOL = E.tolerance("chain-plug-flow")


def _chain_out(row: dict, columns: str, n: int = 1, edit=None) -> SyntheticOut:
    out = SyntheticOut(["A", "B", "C"], D.CHAIN_REPORT_S, int(D.CHAIN_END_S / D.CHAIN_REPORT_S))
    for i, s in enumerate("abc"):
        out.node[(f"N{n}", 6 + i)] = _f32(np.full(out.n_periods, row[f"{s}_{columns}"]))
    for k in range(n):
        out.link[(f"C{k + 1}", 2)] = C.CH_U
    if edit:
        edit(out)
    return out


def _grade_chain(built_from: str, graded_against: str, limit: str = "c_frac_of_inlet",
                 edit=None, n: int = 1) -> dict:
    measured = []
    for r in CHAIN_REF:
        m = E.measure_chain(_chain_out(r, built_from, n, edit), n)
        assert m.pop("velocity_dev") == 0.0
        measured.append({"k1_tau": r["k1_tau"], "k2_tau": r["k2_tau"], **m})
    return E.grade_chain(measured, CHAIN_REF, graded_against, CHAIN_TOL[limit],
                         CHAIN_TOL["mass_sum_frac"])


@pytest.mark.parametrize("columns", ["plug", "1_tank", "5_tanks", "20_tanks"])
def test_chain_grader_passes_on_the_reference(columns):
    cell = _grade_chain(columns, columns)
    assert cell["verdict"] == "PASS" and len(cell["rows"]) == len(CHAIN_REF)
    assert cell["max_abs_error"] < 1e-7 and cell["max_mass_sum_error"] < 2e-7
    assert cell["max_outlet_range"] == 0.0


@pytest.mark.parametrize("built,graded", [("1_tank", "plug"), ("plug", "1_tank"),
                                          ("5_tanks", "20_tanks"), ("5_tanks", "plug")])
def test_chain_grader_tells_the_representations_apart(built, graded):
    for limit in ("c_frac_of_inlet", "c_frac_of_inlet_eulerian"):
        cell = _grade_chain(built, graded, limit)
        assert cell["verdict"] == "FAIL" and not cell["concentration_ok"]


def test_twenty_tanks_differ_from_plug_flow_by_less_than_the_eulerian_limit():
    # a property of the reference and its limits, not of an engine: the
    # 20-tank outlet is within 0.02 of plug flow, so the wider Eulerian limit
    # cannot tell them apart; the 0.01 limit can
    assert _grade_chain("20_tanks", "plug", "c_frac_of_inlet")["verdict"] == "FAIL"
    wide = _grade_chain("20_tanks", "plug", "c_frac_of_inlet_eulerian")
    assert wide["verdict"] == "PASS" and 0.01 < wide["max_abs_error"] < 0.02


def test_chain_grader_fails_on_no_reaction_and_on_zero_output():
    def unreacted(out):
        out.node[("N1", 6)], out.node[("N1", 7)], out.node[("N1", 8)] = 1.0, 0.0, 0.0

    def nothing(out):
        for i in range(3):
            out.node[("N1", 6 + i)] = 0.0
    assert _grade_chain("plug", "plug", edit=unreacted)["verdict"] == "FAIL"
    cell = _grade_chain("plug", "plug", edit=nothing)
    assert cell["verdict"] == "FAIL" and not cell["mass_sum_ok"]


def test_chain_grader_fails_on_an_outlet_that_ends_on_the_reference_but_never_settles():
    # a sawtooth around the reference whose last report is exactly on it
    def sawtooth(out):
        a = out.node[("N1", 6)].copy()
        phase = (np.arange(out.n_periods) % 20) / 20.0
        swing = 0.1 * (phase - 0.5)
        swing[-1] = 0.0
        out.node[("N1", 6)] = a + swing
        out.node[("N1", 8)] = out.node[("N1", 8)] - swing      # the sum stays 1
    cell = _grade_chain("plug", "plug", edit=sawtooth)
    assert cell["verdict"] == "FAIL" and cell["mass_sum_ok"]
    assert cell["max_outlet_range"] > 0.09
    assert all(abs(r["final_a"] - ref["a_plug"]) < 1e-7 for r, ref in zip(cell["rows"], CHAIN_REF))


def test_chain_grader_fails_on_lost_mass_inside_the_concentration_limit():
    def leak(out):
        out.node[("N1", 8)] = out.node[("N1", 8)] - 1e-4
    cell = _grade_chain("plug", "plug", edit=leak)
    assert cell["concentration_ok"] and not cell["mass_sum_ok"] and cell["verdict"] == "FAIL"


def test_chain_measurement_reads_the_outfall_and_checks_the_output():
    row = CHAIN_REF[4]
    out = _chain_out(row, "20_tanks", n=20)
    m = E.measure_chain(out, 20)
    assert len(m["a"]) == E.CHAIN_WINDOW_S / D.CHAIN_REPORT_S + 1
    assert m["a"][-1] == pytest.approx(row["a_20_tanks"], abs=1e-7)
    out.link[("C7", 2)] = 0.9 * C.CH_U
    assert E.measure_chain(out, 20)["velocity_dev"] == pytest.approx(0.1)
    out.pollut_ids = ["A", "B"]
    with pytest.raises(ValueError, match="species"):
        E.measure_chain(out, 20)
    wrong_units = _chain_out(row, "plug")
    wrong_units.flow_units = "CFS"
    with pytest.raises(ValueError, match="CMS"):
        E.measure_chain(wrong_units, 1)


def test_non_uniform_hydraulics_is_an_error_not_a_result():
    assert E._hydraulics({"verdict": "PASS"}, 0.001)["verdict"] == "PASS"
    cell = E._hydraulics({"verdict": "PASS"}, 0.02)
    assert cell["verdict"] == "ERROR" and "hydraulics" in cell["note"]


# ── reversible ──────────────────────────────────────────────────────────────
RV_REF = E.reference("reversible-equilibrium-stiff")
RV_TOL = E.tolerance("reversible-equilibrium-stiff")


def _rv_out(row: dict, form: str = "rate", a_of_n=None) -> SyntheticOut:
    """Output of one rung: the exact relaxation unless ``a_of_n`` gives A after n steps."""
    species = ["A", "B"] if form == "rate" else ["A", "B", "TOT"]
    out = SyntheticOut(species, C.RV_DT, D.REVERSIBLE_STEPS)
    n = np.arange(1, out.n_periods + 1)
    if a_of_n is None:
        a = np.array([R.reversible(k * C.RV_DT, C.RV_A0, C.RV_B0, row["kf_per_s"],
                                   row["kr_per_s"])[0] for k in n])
    else:
        a = np.array([a_of_n(int(k)) for k in n], dtype=float)
    for kind, store, name, base in (("node", out.node, "Tank", 6), ("link", out.link, "Pipe", 5)):
        store[(name, base)] = _f32(a)
        store[(name, base + 1)] = _f32(C.RV_A0 + C.RV_B0 - a)
    out.link[("Pipe", 0)] = 0.0
    return out


def _grade_rv(integrator: str, form: str = "rate", per_rung=None, errors=()) -> dict:
    measured = {}
    for r in RV_REF:
        s = r["rate_times_step"]
        if s in errors:
            measured[s] = {"error": "engine exit code 1"}
            continue
        a_of_n = per_rung(r) if per_rung else None
        if form == "equil" and a_of_n is None:
            a_of_n = (lambda n, eq=r["a_equilibrium"]: eq)
        measured[s] = E.measure_reversible(_rv_out(r, form, a_of_n), form)
    return E.grade_reversible(measured, RV_REF, form, integrator, RV_TOL)


@pytest.mark.parametrize("integrator", ["RK5", "ROS2", "BDF2"])
def test_reversible_grader_passes_on_the_reference(integrator):
    cell = _grade_rv(integrator)
    assert cell["verdict"] == "PASS" and cell["graded_rungs"] == len(RV_REF)
    assert cell["highest_rung_met"] == max(C.RV_LADDER)
    assert cell["max_abs_error"] < 1e-7 and cell["max_sum_error"] <= cell["sum_limit_applied"]


def test_reversible_measurement_takes_steps_1_10_and_100():
    row = RV_REF[0]
    m = E.measure_reversible(_rv_out(row), "rate")
    assert set(m) == set(E.REVERSIBLE_ELEMENTS)
    for element in m.values():
        assert element["a"] == pytest.approx(
            [row["a_after_1_step"], row["a_after_10_steps"], row["a_after_100_steps"]], abs=1e-7)


def test_reversible_grader_fails_when_the_stiffest_rung_is_left_unreacted():
    # what an integrator that gives up does: the state is left as it was
    top = max(C.RV_LADDER)
    cell = _grade_rv("ROS2", per_rung=lambda r: (lambda n: C.RV_A0) if r["rate_times_step"] == top
                     else None)
    assert cell["verdict"] == "FAIL" and cell["highest_rung_met"] == 1e5
    assert cell["max_abs_error"] == pytest.approx(0.75)
    assert [r["ok"] for r in cell["rungs"]] == [True] * 8 + [False]


def test_reversible_grader_fails_on_a_small_error_at_one_step():
    def off(r):
        if r["rate_times_step"] != 1.0:
            return None
        exact = lambda n: R.reversible(n * C.RV_DT, 1.0, 0.0, r["kf_per_s"], r["kr_per_s"])[0]
        return lambda n: exact(n) + (0.002 if n == 10 else 0.0)
    cell = _grade_rv("BDF2", per_rung=off)
    assert cell["verdict"] == "FAIL" and cell["highest_rung_met"] == 0.1
    assert cell["max_abs_error"] == pytest.approx(0.002, abs=1e-6)


def _euler_on_slow_rungs(above):
    """Explicit Euler on the graded rungs, ``above(s, n)`` on the others."""
    def per_rung(r):
        s, eq = r["rate_times_step"], r["a_equilibrium"]
        if s <= E.EULER_GRADED_MAX:
            return lambda n: R.reversible_explicit_euler(n, s, C.RV_A0, eq)
        return lambda n: above(s, n)
    return per_rung


def test_explicit_euler_is_graded_only_on_the_slow_rungs():
    euler = _euler_on_slow_rungs(lambda s, n: float("inf") if s > 2 else 0.9)   # anything above
    cell = _grade_rv("EUL", per_rung=euler)
    assert cell["verdict"] == "PASS" and cell["graded_rungs"] == 2
    assert [r["graded"] for r in cell["rungs"]] == [True, True] + [False] * 7
    assert [r["reference"] for r in cell["rungs"]] == \
        ["explicit Euler"] * 2 + ["exact (recorded only)"] * 7
    assert cell["highest_rung_met"] == 0.1 and cell["tolerance"] == 1.0e-6
    # the same values under an error-controlled integrator are a failure
    assert _grade_rv("RK5", per_rung=euler)["verdict"] == "FAIL"


def test_explicit_euler_is_graded_against_its_recurrence_and_reports_the_exact_gap():
    def euler(r):
        s, eq = r["rate_times_step"], r["a_equilibrium"]
        return lambda n: R.reversible_explicit_euler(n, s, C.RV_A0, eq) if s <= 1 else 0.25
    cell = _grade_rv("EUL", per_rung=euler)
    assert cell["verdict"] == "PASS"
    assert cell["max_abs_error"] < 1e-7 and cell["max_deviation_from_explicit_euler"] < 1e-7
    slow, next_rung = cell["rungs"][0], cell["rungs"][1]
    assert slow["rate_times_step"] == 0.01 and 0.001 < slow["abs_error_vs_exact"] < 0.002
    assert 0.01 < next_rung["abs_error_vs_exact"] < 0.02
    assert cell["max_abs_error_vs_exact"] == next_rung["abs_error_vs_exact"]
    assert "max_deviation_from_explicit_euler" not in _grade_rv("RK5")
    assert "abs_error_vs_exact" not in _grade_rv("RK5")["rungs"][0]


def test_explicit_euler_cell_fails_when_the_engine_is_not_that_method():
    # the exact solution is 0.14 % from one Euler step at the slowest rung: if EUL
    # came to substep, the cell would fail and its reference would have to change
    assert _grade_rv("EUL")["verdict"] == "FAIL"
    off = _euler_on_slow_rungs(lambda s, n: 0.25)
    shifted = lambda r: (lambda n, f=off(r): f(n) + 5e-6)
    assert _grade_rv("EUL", per_rung=shifted)["verdict"] == "FAIL"


def _chain_cell(concentration_ok, mass_sum_ok):
    ok = concentration_ok and mass_sum_ok
    return {"verdict": "PASS" if ok else "FAIL", "concentration_ok": concentration_ok,
            "mass_sum_ok": mass_sum_ok}


def test_expected_failure_marks_are_the_nineteen_minus_three_of_the_first_run():
    marked = [(case, v["label"]) for case, vs in E.CASE_VARIANTS.items() for v in vs if v["xfail"]]
    assert len(marked) == 16
    assert sum(1 for c, _ in marked if c == "chain-plug-flow") == 5
    assert sum(1 for c, _ in marked if c == "reversible-equilibrium-stiff") == 9
    assert sorted(label for c, label in marked if c == "water-age-conduit") == \
        ["EULERIAN_ARD/aged-inflow", "LEGACY/20-conduits/fresh-inflow"]
    assert not any(c == "water-age-tank" or "/EUL" in label for c, label in marked)
    for case, vs in E.CASE_VARIANTS.items():
        for v in vs:
            if v["xfail"]:
                kinds, reason = v["xfail"]
                assert kinds and len(reason) > 60, (case, v["label"])


def test_an_expected_failure_is_xfail_only_when_it_fails_in_the_documented_way():
    v = _variant("chain-plug-flow", "LAGRANGIAN")                 # marked: concentration
    cell = E.apply_expected_failure("chain-plug-flow", v, _chain_cell(False, True))
    assert cell["verdict"] == "XFAIL" and cell["note"].startswith("XFAIL: at the default cap")
    # it also lost mass: that is not the documented failure, so it gates
    cell = E.apply_expected_failure("chain-plug-flow", v, _chain_cell(False, False))
    assert cell["verdict"] == "FAIL" and "not an expected failure" in cell["note"]
    # it passed: XPASS, which gates until the mark is taken out
    cell = E.apply_expected_failure("chain-plug-flow", v, _chain_cell(True, True))
    assert cell["verdict"] == "XPASS"
    # an unmarked variant is graded plainly, and an ERROR is never softened
    plain = _variant("chain-plug-flow", "LEGACY")
    assert E.apply_expected_failure("chain-plug-flow", plain,
                                    _chain_cell(False, True))["verdict"] == "FAIL"
    assert E.apply_expected_failure("chain-plug-flow", v, {"verdict": "ERROR"})["verdict"] == "ERROR"


def test_stiffest_rung_mark_covers_only_the_stiffest_rung():
    top = max(C.RV_LADDER)
    v = _variant("reversible-equilibrium-stiff", "LEGACY/ROS2")
    gives_up = _grade_rv("ROS2", per_rung=lambda r: (lambda n: C.RV_A0)
                         if r["rate_times_step"] == top else None)
    assert E.apply_expected_failure("reversible-equilibrium-stiff", v, gives_up)["verdict"] == "XFAIL"
    lower = _grade_rv("ROS2", per_rung=lambda r: (lambda n: C.RV_A0)
                      if r["rate_times_step"] >= 1e5 else None)
    assert E.apply_expected_failure("reversible-equilibrium-stiff", v, lower)["verdict"] == "FAIL"
    assert E.apply_expected_failure("reversible-equilibrium-stiff", v,
                                    _grade_rv("ROS2"))["verdict"] == "XPASS"
    assert _variant("reversible-equilibrium-stiff", "LEGACY/EUL")["xfail"] is None


def test_age_marks_separate_the_transient_from_the_steady_profile():
    def cell(age, steady):
        return {"verdict": "FAIL", "max_abs_error": age, "tolerance": 0.02,
                "steady_error": steady, "steady_tolerance": 0.02}
    coarse = _variant("water-age-conduit", "EULERIAN_ARD/aged-inflow")       # marked: age
    assert E.apply_expected_failure("water-age-conduit", coarse, cell(0.12, 0.003))["verdict"] == "XFAIL"
    assert E.apply_expected_failure("water-age-conduit", coarse, cell(0.12, 0.05))["verdict"] == "FAIL"
    step = _variant("water-age-conduit", "LEGACY/20-conduits/fresh-inflow")  # marked: age, steady
    assert E.apply_expected_failure("water-age-conduit", step, cell(0.028, 0.028))["verdict"] == "XFAIL"
    assert _variant("water-age-conduit", "EULERIAN_ARD/fresh-inflow")["xfail"] is None


def test_an_engine_failure_counts_only_on_a_graded_rung():
    assert _grade_rv("ROS2", errors=(1e6,))["verdict"] == "ERROR"
    cell = _grade_rv("EUL", per_rung=_euler_on_slow_rungs(lambda s, n: 0.25), errors=(1e6,))
    assert cell["verdict"] == "PASS"
    assert cell["rungs"][-1]["engine_error"] == "engine exit code 1"


def test_reversible_grader_fails_on_a_broken_sum_and_on_a_negative_value():
    row = dict(RV_REF[3])
    exact = [row["a_after_1_step"], row["a_after_10_steps"], row["a_after_100_steps"]]
    good = {e: {"a": np.array(exact), "b": 1.0 - np.array(exact)} for e in E.REVERSIBLE_ELEMENTS}
    s = row["rate_times_step"]
    assert E.grade_reversible({s: good}, [row], "rate", "RK5", RV_TOL)["verdict"] == "PASS"
    leak = {e: {"a": v["a"], "b": v["b"] - 1e-5} for e, v in good.items()}
    cell = E.grade_reversible({s: leak}, [row], "rate", "RK5", RV_TOL)
    assert cell["verdict"] == "FAIL" and cell["max_abs_error"] < 1e-12
    # a reference this close to zero lets a negative value sit inside the limit on A
    tiny = dict(row, a_after_1_step=5e-4, a_after_10_steps=5e-4, a_after_100_steps=5e-4)
    below = {e: {"a": np.full(3, -1e-4), "b": np.full(3, 1.0001)} for e in E.REVERSIBLE_ELEMENTS}
    cell = E.grade_reversible({s: below}, [tiny], "rate", "RK5", RV_TOL)
    assert cell["verdict"] == "FAIL" and cell["rungs"][0]["a_abs_error"] < RV_TOL["a_abs"]
    assert cell["rungs"][0]["lowest_concentration"] < 0
    # a sum limit below single precision is graded at single precision, and says so
    assert cell["sum_tolerance"] == RV_TOL["sum_frac"] < cell["sum_limit_applied"] < 2e-7


def test_equilibrium_form_is_graded_against_the_equilibrium_at_its_own_limit():
    assert _grade_rv("RK5", "equil")["verdict"] == "PASS"
    cell = _grade_rv("RK5", "equil")
    assert cell["tolerance"] == RV_TOL["equil_form_abs"]
    off = _grade_rv("RK5", "equil", per_rung=lambda r: (lambda n: r["a_equilibrium"] + 1e-5))
    assert off["verdict"] == "FAIL"
    # the rate form's exact history is not the equilibrium on the slow rungs
    slow = _grade_rv("RK5", "equil", per_rung=lambda r: (
        lambda n: R.reversible(n * C.RV_DT, 1.0, 0.0, r["kf_per_s"], r["kr_per_s"])[0]))
    assert slow["verdict"] == "FAIL" and slow["highest_rung_met"] is None


def test_reversible_measurement_refuses_moving_water_and_wrong_species():
    out = _rv_out(RV_REF[0])
    out.link[("Pipe", 0)] = 1e-3
    with pytest.raises(ValueError, match="still"):
        E.measure_reversible(out, "rate")
    with pytest.raises(ValueError, match="species"):
        E.measure_reversible(_rv_out(RV_REF[0]), "equil")
    short = _rv_out(RV_REF[0])
    short.n_periods = 99
    with pytest.raises(ValueError, match="periods"):
        E.measure_reversible(short, "rate")


# ── water age in a tank ─────────────────────────────────────────────────────
AT_REF = E.reference("water-age-tank")
AT_TOL = E.tolerance("water-age-tank")


def _tank_out(a_in: float, a0: float, edit=None) -> SyntheticOut:
    out = SyntheticOut(["__WATER_AGE__"], D.TANK_REPORT_S,
                       int(E.AGE_TANK_END_S / D.TANK_REPORT_S))
    out.node[("Tank", 6)] = _f32([R.age_tank(t / HOUR, a0, a_in, C.AT_TAU_H) for t in out.t])
    out.node[("Tank", 2)] = D.TANK_VOLUME_M3
    if edit:
        edit(out)
    return out


def _grade_tank(name: str, a_in: float, a0: float, edit=None, column: str | None = None) -> dict:
    m = E.measure_age_tank(_tank_out(a_in, a0, edit))
    return E.grade_age_tank(m["t_h"], m["age_h"], AT_REF, column or f"age_{name}_h",
                            m["steady_h"], a_in + C.AT_TAU_H, AT_TOL)


@pytest.mark.parametrize("name,a_in,a0", C.AT_SETS)
def test_age_tank_grader_passes_on_the_reference(name, a_in, a0):
    cell = _grade_tank(name, a_in, a0)
    assert cell["verdict"] == "PASS" and cell["points"] == len(AT_REF) - 1
    assert cell["max_abs_error"] < 1e-6 and cell["steady_error"] < 1e-6


def test_age_tank_grader_fails_on_the_wrong_set_a_shift_and_no_aging():
    assert _grade_tank("fresh_inflow", 0.0, 0.0, column="age_aged_inflow_h")["verdict"] == "FAIL"

    def shift(out):
        out.node[("Tank", 6)] = out.node[("Tank", 6)] + 0.03

    def no_aging(out):
        out.node[("Tank", 6)] = 0.0
    assert _grade_tank("fresh_inflow", 0.0, 0.0, shift)["verdict"] == "FAIL"
    cell = _grade_tank("fresh_inflow", 0.0, 0.0, no_aging)
    assert cell["verdict"] == "FAIL" and cell["steady_error"] == pytest.approx(C.AT_TAU_H)


def test_age_tank_steady_value_is_graded_on_its_own():
    def late_drift(out):
        age = out.node[("Tank", 6)].copy()
        age[-1] += 0.05
        out.node[("Tank", 6)] = age
    cell = _grade_tank("standing_water", 0.0, 10.0, late_drift)
    assert cell["max_abs_error"] < 1e-6 and cell["steady_error"] == pytest.approx(0.05, abs=1e-6)
    assert cell["verdict"] == "FAIL"


def test_age_tank_measurement_needs_a_constant_volume_and_every_table_time():
    def draining(out):
        out.node[("Tank", 2)] = np.linspace(720.0, 700.0, out.n_periods)
    with pytest.raises(ValueError, match="volume"):
        E.measure_age_tank(_tank_out(0.0, 0.0, draining))
    m = E.measure_age_tank(_tank_out(0.0, 0.0))
    with pytest.raises(ValueError, match="no report"):
        E.grade_age_tank(m["t_h"][::2] + 0.25, m["age_h"][::2], AT_REF, "age_fresh_inflow_h",
                         2.0, 2.0, AT_TOL)


# ── water age along a conduit ───────────────────────────────────────────────
AC_REF = E.reference("water-age-conduit")
AC_TOL = E.tolerance("water-age-conduit")


def _conduit_out(model: str, a_in_h: float, n: int = 4, edit=None) -> SyntheticOut:
    """Node ages of one model: 'plug', or 'tanks' for n mixed tanks in series."""
    out = SyntheticOut(["__WATER_AGE__"], D.AGE_CONDUIT_REPORT_S,
                       int(D.AGE_CONDUIT_END_S / D.AGE_CONDUIT_REPORT_S))
    for j in range(1, n + 1):
        x = j * C.AC_L / n
        if model == "plug":
            age = [R.age_plug_flow(x, t, C.AC_U, a_in_h * HOUR) for t in out.t]
        else:
            age = [R.age_tanks_in_series(j, n, t, C.AC_TAU, a_in_h * HOUR) for t in out.t]
        out.node[(f"N{j}", 6)] = _f32(np.array(age) / HOUR)
        out.link[(f"C{j}", 2)] = C.AC_U
    if edit:
        edit(out)
    return out


def _grade_conduit(label: str, model: str, edit=None, exclusion="variant") -> dict:
    v = _variant("water-age-conduit", label)
    m = E.measure_age_conduit(_conduit_out(model, v["inflow_age_h"], v["n"], edit), v["n"])
    band = E.front_exclusion_m(v) if exclusion == "variant" else exclusion
    return E.grade_age_conduit(m["ages"], AC_REF, v["column"], band, v["inflow_age_h"], AC_TOL)


@pytest.mark.parametrize("label,model", [
    ("LEGACY/fresh-inflow", "tanks"), ("LEGACY/aged-inflow", "tanks"),
    ("LEGACY/20-conduits/fresh-inflow", "tanks"),
    ("EULERIAN_ARD/fresh-inflow", "plug"), ("EULERIAN_ARD/aged-inflow", "plug"),
    ("LAGRANGIAN/fresh-inflow", "plug"), ("LAGRANGIAN/aged-inflow", "plug")])
def test_age_conduit_grader_passes_on_the_reference(label, model):
    cell = _grade_conduit(label, model)
    assert cell["verdict"] == "PASS"
    assert cell["max_abs_error"] < 1e-6 and cell["steady_error"] < 1e-5
    assert cell["points_graded"] + cell["points_near_front_not_graded"] == len(AC_REF)


@pytest.mark.parametrize("label,model", [
    ("LEGACY/fresh-inflow", "plug"), ("LEGACY/aged-inflow", "plug"),
    ("EULERIAN_ARD/aged-inflow", "tanks"), ("LAGRANGIAN/fresh-inflow", "tanks"),
    ("LAGRANGIAN/aged-inflow", "tanks")])
def test_age_conduit_grader_tells_plug_flow_from_mixed_tanks(label, model):
    assert _grade_conduit(label, model)["verdict"] == "FAIL"


def test_age_conduit_front_band_is_not_graded_but_everything_else_is():
    v = _variant("water-age-conduit", "EULERIAN_ARD/aged-inflow")
    assert E.front_exclusion_m(v) == 125.0          # two 62.5 m cells
    assert E.front_exclusion_m(_variant("water-age-conduit", "LEGACY/fresh-inflow")) is None
    assert E.front_exclusion_m(_variant("water-age-conduit", "LAGRANGIAN/fresh-inflow")) == 5.0
    assert E.front_exclusion_m(
        _variant("water-age-conduit", "EULERIAN_ARD/dx=12.5m/aged-inflow")) == 25.0

    def smear(distance):
        def edit(out):
            for j in range(1, 5):
                x = j * 250.0
                age = out.node[(f"N{j}", 6)].copy()
                age[np.abs(x - C.AC_U * out.t) <= distance] += 0.2
                out.node[(f"N{j}", 6)] = age
        return edit
    near = _grade_conduit("EULERIAN_ARD/aged-inflow", "plug", smear(125.0))
    assert near["verdict"] == "PASS" and near["points_near_front_not_graded"] == 7
    assert near["max_error_near_front"] == pytest.approx(0.2, abs=1e-6)
    # the same smear is a failure where no band applies, or when it reaches past the band
    assert _grade_conduit("EULERIAN_ARD/aged-inflow", "plug", smear(125.0),
                          exclusion=None)["verdict"] == "FAIL"
    wide = _grade_conduit("EULERIAN_ARD/aged-inflow", "plug", smear(260.0))
    assert wide["verdict"] == "FAIL" and wide["max_abs_error"] == pytest.approx(0.2, abs=1e-6)


def test_age_conduit_grader_fails_on_no_aging_and_on_a_wrong_steady_profile():
    def no_aging(out):
        for j in range(1, 5):
            out.node[(f"N{j}", 6)] = 0.0

    def one_node_high_at_the_end(out):
        age = out.node[("N4", 6)].copy()
        age[-1] += 0.05
        out.node[("N4", 6)] = age
    assert _grade_conduit("LAGRANGIAN/fresh-inflow", "plug", no_aging)["verdict"] == "FAIL"
    cell = _grade_conduit("LAGRANGIAN/fresh-inflow", "plug", one_node_high_at_the_end)
    assert cell["verdict"] == "FAIL" and cell["steady_error"] == pytest.approx(0.05, abs=1e-6)
    assert cell["max_abs_error_at"] == [max(C.AC_TIMES), C.AC_L]


def test_age_conduit_measurement_reads_the_nodes_at_the_table_distances():
    out = _conduit_out("tanks", 0.0, 20)
    m = E.measure_age_conduit(out, 20)
    assert set(m["ages"]) == {(t, x) for t in C.AC_TIMES for x in C.AC_X}
    assert m["ages"][(2500.0, 500.0)] == pytest.approx(
        R.age_tanks_in_series(10, 20, 2500.0, C.AC_TAU) / HOUR, abs=1e-7)
    with pytest.raises(ValueError, match="no measurement"):
        E.grade_age_conduit({}, AC_REF, "age_plug_h", None, 0.0, AC_TOL)


# ═══ no engine ══════════════════════════════════════════════════════════════
@pytest.fixture
def suite(monkeypatch):
    mod = registry.discover([SUITE])[SUITE]
    monkeypatch.setattr(mod, "RESULTS", WORK / "no_engine")
    return mod


def _no_engine_checks(envelope: dict) -> None:
    cells = envelope["cells"]
    assert [(c["case"], c["solver"]) for c in cells] == E.cell_keys()
    assert {c["verdict"] for c in cells} == {"UNAVAILABLE"}
    assert all(c["reference_class"] == "analytic" and c["note"] for c in cells)
    assert not any("max_abs_error" in c for c in cells)
    assert scoring.exit_code(envelope) == 0
    assert envelope["engine_exe"] is None and envelope["engine_version"] is None


def test_a_missing_executable_makes_every_cell_unavailable(suite):
    envelope = suite.run(["--exe", str(WORK / "no-such-engine")])
    _no_engine_checks(envelope)
    assert len(envelope["cells"]) == 40
    saved = scoring.load(suite.RESULTS / "scores.json")
    assert [c["verdict"] for c in saved["cells"]] == ["UNAVAILABLE"] * 40
    assert suite.report([]) == [suite.RESULTS / "report.md"]
    assert "PASS" not in (suite.RESULTS / "report.md").read_text(encoding="utf-8")


def test_a_missing_engine_in_the_environment_makes_every_cell_unavailable(suite, monkeypatch):
    monkeypatch.setenv("OPENSWMM_EXE", str(WORK / "no-such-engine"))
    _no_engine_checks(suite.run([]))


def test_a_stale_reference_is_an_error_and_its_case_is_not_run(suite, monkeypatch):
    real = refkit.stale

    def stale(cases_dir, cases, suite_name, generator):
        if cases[0].id == "water-age-tank":
            return ["water-age-tank/reference.csv: differs from the generator"]
        return real(cases_dir, cases, suite_name, generator)
    monkeypatch.setattr(refkit, "stale", stale)
    envelope = suite.run(["--exe", str(WORK / "no-such-engine")])
    tank = [c for c in envelope["cells"] if c["case"] == "water-age-tank"]
    assert [(c["solver"], c["verdict"]) for c in tank] == [("reference-only", "ERROR")]
    assert scoring.exit_code(envelope) == 1
    others = [c for c in envelope["cells"] if c["case"] != "water-age-tank"]
    assert {c["verdict"] for c in others} == {"UNAVAILABLE"}


def test_a_cell_without_an_executable_is_unavailable():
    for case, variants in E.CASE_VARIANTS.items():
        cell = E.run_cell(None, WORK / "no_engine_cell", case, variants[0])
        assert cell["verdict"] == "UNAVAILABLE" and cell["case"] == case
    assert not (WORK / "no_engine_cell").exists()       # nothing was written or run


# ═══ with an engine (skipped without one) ═══════════════════════════════════
def test_with_an_engine_a_cell_is_graded_on_a_measured_error():
    exe = os.environ.get("OPENSWMM_EXE")
    if not exe or not engines.available(Path(exe)):
        pytest.skip("no engine: set OPENSWMM_EXE to run")
    v = _variant("water-age-tank", "LEGACY/fresh-inflow")
    cell = E.run_cell(Path(exe), WORK / "engine", "water-age-tank", v)
    assert cell["verdict"] in ("PASS", "FAIL"), cell
    assert math.isfinite(cell["max_abs_error"]) and cell["points"] == 24
