"""The deck, grader and suite wiring of the groundwater ``sorbing-front-retarded`` run.

None of these needs an engine: the deck is text, the grader is fed profiles
built from closed forms, and a missing executable must give UNAVAILABLE. One
opt-in test at the end runs the engine when ``GW_SORBING_ENGINE_TEST=1``.

Files the tests write go under ``tests/_work/vv_literature/engine_runs_groundwater``
so they can be read afterwards.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import numpy as np
import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from suites.analytical.groundwater import cases as C            # noqa: E402
from suites.analytical.groundwater import decks, sorbing as S   # noqa: E402
from suites.analytical.groundwater import references as R       # noqa: E402

WORK = REPO_ROOT / "tests" / "_work" / "vv_literature" / "engine_runs_groundwater"
SPACINGS = (5.0, 2.5, 1.25)
VARIANTS = [(r, dx) for dx in SPACINGS for r in C.SF_R]


def _sections(text: str) -> list[str]:
    return [ln.strip() for ln in text.splitlines() if ln.startswith("[")]


def _rows(text: str, section: str) -> list[list[str]]:
    out, inside = [], False
    for ln in text.splitlines():
        if ln.startswith("["):
            inside = ln.strip() == section
        elif inside and ln.strip() and not ln.startswith(";"):
            out.append(ln.split())
    return out


# ── the deck ────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("r,dx", VARIANTS)
def test_deck_is_deterministic_and_has_the_sections_the_case_needs(r, dx):
    strip = decks.Strip(r, dx)
    text = decks.build(strip)
    assert text == decks.build(decks.Strip(r, dx))
    assert text.isascii()
    sections = _sections(text)
    assert len(sections) == len(set(sections))
    for needed in ("[OPTIONS]", "[POLLUTANTS]", "[2D_OPTIONS]", "[2D_VERTICES]",
                   "[2D_QUADS]", "[2D_AQUIFER_OPTIONS]", "[2D_AQUIFER]",
                   "[2D_AQUIFER_BOUNDARIES]", "[GW_TRANSPORT_OPTIONS]",
                   "[GW_TRANSPORT_PARAMS]", "[GW_SORPTION]", "[GW_INITIAL_QUALITY]",
                   "[GW_BOUNDARY_QUALITY]"):
        assert needed in sections, needed
    n = strip.n_cells
    assert n == round(C.SF_L / dx)
    assert len(_rows(text, "[2D_QUADS]")) == n
    assert len(_rows(text, "[2D_VERTICES]")) == 2 * (n + 1)
    assert len(_rows(text, "[2D_AQUIFER]")) == n


def test_deck_differs_between_variants_only_where_it_should():
    a = decks.build(decks.Strip(1.0, 2.5)).splitlines()
    b = decks.build(decks.Strip(5.0, 2.5)).splitlines()
    changed = [(x, y) for x, y in zip(a, b) if x != y]
    assert len(a) == len(b)
    assert [x.split()[0] for x, _ in changed] == [";;", "*"]     # title, [GW_SORPTION]
    assert decks.build(decks.Strip(1.0, 2.5)) != decks.build(decks.Strip(1.0, 5.0))


@pytest.mark.parametrize("r,kd_stated", zip(C.SF_R, (0.0, 0.161725, 0.6469)))
def test_deck_gives_the_cases_retardation_factor(r, kd_stated):
    """The engine takes grain density and Kd in L/kg; R must come out as stated."""
    strip = decks.Strip(r, 2.5)
    text = decks.build(strip)
    (params,) = _rows(text, "[GW_TRANSPORT_PARAMS]")
    (sorption,) = _rows(text, "[GW_SORPTION]")
    rho_s, kd = float(params[1]), float(sorption[2])
    assert sorption[1] == decks.SPECIES
    assert rho_s == pytest.approx(2650.0, rel=1e-12)
    assert kd == pytest.approx(kd_stated, rel=1e-5, abs=1e-12)
    # as the engine forms it: rho_b = rho_s (1 - theta_s), Kd L/kg -> m3/kg
    rho_b = rho_s * (1.0 - C.SF_N)
    assert rho_b == pytest.approx(C.SF_RHO_B, rel=1e-12)
    assert 1.0 + rho_b * (kd * 1.0e-3) / C.SF_N == pytest.approx(r, rel=1e-10)
    assert strip.engine_r == pytest.approx(r, rel=1e-12)


def test_deck_carries_the_stated_flow_and_dispersion_parameters():
    strip = decks.Strip(2.0, 2.5)
    text = decks.build(strip)
    aquifer = _rows(text, "[2D_AQUIFER]")
    assert {row[0] for row in aquifer} == {"CELL"}
    ks_mm_hr, zs, theta_s = (float(aquifer[0][k]) for k in (2, 3, 4))
    assert ks_mm_hr / 3.6e6 == pytest.approx(C.SF_K, rel=1e-12)       # mm/hr -> m/s
    assert theta_s == C.SF_N and zs > decks.boundary_heads()[0]
    (params,) = _rows(text, "[GW_TRANSPORT_PARAMS]")
    assert float(params[5]) == C.SF_ALPHA_L and float(params[6]) == 0.0
    assert float(params[7]) == 0.0                                    # no molecular diffusion
    heads = _rows(text, "[2D_AQUIFER_BOUNDARIES]")
    n = strip.n_cells
    assert heads == [["CELL", "1", "EDGE", "2", "HEAD", "CONST", "20.09"],
                     ["CELL", str(n), "EDGE", "0", "HEAD", "CONST", "19.91"]]
    quality = _rows(text, "[GW_BOUNDARY_QUALITY]")
    assert quality == [["1", "2", decks.SPECIES, "CONC", f"{decks.C0:g}"],
                       [str(n), "0", decks.SPECIES, "CONC", "0"]]
    options = dict(row[:2] for row in _rows(text, "[2D_OPTIONS]"))
    assert options["RAINFALL_MODE"] == "NONE" and options["INFILTRATION"] == "NO"
    assert options["EVAPORATION"] == "NO" and "GROUNDWATER" in text


def test_deck_quads_are_counter_clockwise_and_edge_numbers_face_the_ends():
    """Edge e joins local vertices (e+1)%4 and (e+2)%4: 2 is the left side, 0 the right."""
    strip = decks.Strip(1.0, 5.0)
    text = decks.build(strip)
    xy = [(float(r[0]), float(r[1])) for r in _rows(text, "[2D_VERTICES]")]
    quads = [[int(v) for v in r[:4]] for r in _rows(text, "[2D_QUADS]")]
    for i, q in enumerate(quads):
        pts = [xy[v] for v in q]
        area = 0.5 * sum(pts[k][0] * pts[(k + 1) % 4][1] - pts[(k + 1) % 4][0] * pts[k][1]
                         for k in range(4))
        assert area == pytest.approx(strip.dx * decks.WIDTH)          # positive: CCW
        left = {pts[3][0], pts[0][0]}                                 # edge 2: v3-v0
        right = {pts[1][0], pts[2][0]}                                # edge 0: v1-v2
        assert left == {i * strip.dx} and right == {(i + 1) * strip.dx}


def test_initial_water_table_is_the_steady_one_and_the_velocity_is_as_stated():
    h1, h2 = decks.boundary_heads()
    assert (h1 - h2) / C.SF_L == pytest.approx(C.SF_GRAD)
    assert 0.5 * (h1 + h2) == pytest.approx(C.SF_B)
    strip = decks.Strip(1.0, 2.5)
    rows = _rows(decks.build(strip), "[2D_AQUIFER]")
    for x, row in zip(strip.centres(), rows):
        assert row[-2] == "HG0"
        assert float(row[-1]) == pytest.approx(
            R.dupuit_head(x, h1, h2, C.SF_L, 0.0, C.SF_K), rel=1e-11)
        assert abs(decks.seepage_velocity(x) / C.SF_V - 1.0) < 0.005   # stated: under 1 %
    assert decks.seepage_velocity(60.0) == pytest.approx(C.SF_V, rel=1e-4)


def test_spacing_must_divide_the_strip():
    with pytest.raises(ValueError):
        decks.Strip(1.0, 7.0).n_cells


def test_report_times_cover_the_graded_days():
    days = decks.report_times_days()
    for d in set(C.SF_DAYS) | set(S.scaled_days()):
        assert d in days


# ── the reference the grader uses ───────────────────────────────────────────
def test_grader_reference_is_the_committed_table():
    S.check_reference_csv()
    rows = S.read_reference_csv()
    assert len(rows) == len(C.SF_DAYS) * (int(C.SF_L / C.SF_DX) + 1)
    for row in rows[::7]:
        for r in C.SF_R:
            assert S.reference(row["x_m"], row["t_days"], r) == pytest.approx(
                row[f"c_flux_inlet_over_c0_r{r:g}"], rel=1e-9, abs=1e-15)
            assert S.fixed_inlet(row["x_m"], row["t_days"], r) == pytest.approx(
                row[f"c_over_c0_r{r:g}"], rel=1e-9, abs=1e-15)


def test_grader_notices_a_changed_reference_table():
    WORK.mkdir(parents=True, exist_ok=True)
    lines = S.REFERENCE_CSV.read_text(encoding="utf-8").splitlines()
    k = next(i for i, ln in enumerate(lines) if ln.startswith("40,20,"))
    cols = lines[k].split(",")
    for col, name in ((3, "c_over_c0_r2"), (6, "c_flux_inlet_over_c0_r2")):
        changed = list(cols)
        changed[col] = repr(float(changed[col]) * 1.001)
        bad = WORK / f"reference_changed_{col}.csv"
        bad.write_text("\n".join(lines[:k] + [",".join(changed)] + lines[k + 1:]) + "\n",
                       encoding="utf-8")
        with pytest.raises(ValueError, match=name):
            S.check_reference_csv(bad)


def test_limits_are_the_registrys_proposals():
    assert S.limits() == {"c_over_c0_rms": 0.02, "c_over_c0_max": 0.05,
                          "front_position_frac": 0.03, "mass_balance_frac": 0.001,
                          "retardation_scaling_max": 0.001}
    assert S.limits() == {k: v for k, v in S.case().tolerance.items() if k != "basis"}


@pytest.mark.parametrize("r", C.SF_R)
def test_reference_front_is_where_the_reference_is_one_half(r):
    for d in C.SF_DAYS:
        x = S.reference_front(d, r)
        assert S.reference(x, d, r) == pytest.approx(0.5, abs=1e-9)
        # the flux inlet's front stays within a fraction of a dispersivity of v t / R
        assert abs(x - C.SF_V * d * C.DAY / r) < 0.3


# ── the flux-inlet diagnostic ───────────────────────────────────────────────
@pytest.mark.parametrize("r", C.SF_R)
def test_flux_inlet_form_satisfies_its_equation_inlet_condition_and_mass(r):
    v, D = C.SF_V, C.SF_D
    f = S.flux_inlet
    for d in C.SF_DAYS:
        h = 1e-3
        slope = (-3 * f(0.0, d, r) + 4 * f(h, d, r) - f(2 * h, d, r)) / (2 * h)
        assert (v * f(0.0, d, r) - D * slope) / v == pytest.approx(1.0, abs=1e-7)
        x = np.linspace(0.0, 400.0, 40001)
        c = np.array([f(float(xi), d, r) for xi in x])
        stored = float(np.sum(0.5 * (c[1:] + c[:-1]) * np.diff(x)))
        assert stored == pytest.approx(v * d * C.DAY / r, rel=1e-6)   # only v C0 t entered
        for xx in (2.0, 7.3, 15.0):
            k, dt = 1e-2, 1e-3
            ct = (f(xx, d + dt, r) - f(xx, d - dt, r)) / (2 * dt * C.DAY)
            cx = (f(xx + k, d, r) - f(xx - k, d, r)) / (2 * k)
            cxx = (f(xx + k, d, r) - 2 * f(xx, d, r) + f(xx - k, d, r)) / k ** 2
            assert abs(r * ct + v * cx - D * cxx) < 2e-4 * (abs(v * cx) + abs(D * cxx)) + 1e-16   # finite differences
        assert f(0.0, d, r) < 1.0 and all(np.diff(c) <= 1e-12)


def test_fixed_inlet_leads_the_reference_by_about_the_dispersivity():
    """The inlet types differ by a shift of about D / v = 1 m, at every time."""
    for r in C.SF_R:
        for d in C.SF_DAYS:
            x = np.array(decks.Strip(r, 0.25).centres())
            c = np.array([S.fixed_inlet(float(xi), d, r) for xi in x])
            lead = S.front_position(x, c) - S.reference_front(d, r)
            assert 0.75 < lead < 1.0, (r, d, lead)


# ── the grader ──────────────────────────────────────────────────────────────
def test_front_position_reads_an_exact_front_to_well_inside_the_limit():
    worst = 0.0
    for r, dx in VARIANTS:
        x = np.array(decks.Strip(r, dx).centres())
        for d in C.SF_DAYS:
            c = np.array([S.reference(float(xi), d, r) for xi in x])
            worst = max(worst, abs(S.front_position(x, c) / S.reference_front(d, r) - 1.0))
    assert worst < 0.025                     # R = 5 at 20 days on the 5 m mesh
    x = np.array([1.0, 3.0, 5.0])
    assert np.isnan(S.front_position(x, np.array([0.9, 0.8, 0.7])))
    assert S.front_position(x, np.array([0.5 + 1e-9, 0.5 - 1e-9, 0.1])) == pytest.approx(2.0)
    assert 0.0 <= S.front_position(x, np.array([0.4, 0.2, 0.1])) < 1.0


@pytest.mark.parametrize("r,dx", VARIANTS)
def test_output_built_from_the_reference_passes(r, dx):
    run = S.synthetic_run(decks.Strip(r, dx))
    r1 = S.synthetic_run(decks.Strip(1.0, dx))
    g = S.grade(run, None if r == 1.0 else r1)
    assert g["verdict"] == "PASS", g["failed"]
    assert g["failed"] == []
    assert g["c_over_c0_rms"] < 1e-12 and g["c_over_c0_max"] < 1e-12
    assert g["mass_balance_frac"] == 0.0
    assert g["front_position_frac"] < 0.03
    assert set(g["times"]) == {"20", "40", "60"}
    if r != 1.0:
        assert g["retardation_scaling_max"] < 1e-12


@pytest.mark.parametrize("dx", SPACINGS)
def test_an_unretarded_front_fails_for_r_2(dx):
    """The deliberately wrong output: the engine ignores sorption."""
    run = S.synthetic_run(decks.Strip(2.0, dx), r_actual=1.0)
    r1 = S.synthetic_run(decks.Strip(1.0, dx))
    g = S.grade(run, r1)
    assert g["verdict"] == "FAIL"
    assert {"c_over_c0_rms", "c_over_c0_max", "front_position_frac"} <= set(g["failed"])
    assert g["c_over_c0_max"] > 0.5
    m = g["times"]["60"]
    assert m["front_m"] == pytest.approx(2.0 * m["front_reference_m"], rel=0.05)
    assert m["front_ratio"] == pytest.approx(1.0, abs=1e-9)          # no retardation at all
    assert g["retardation_scaling_max"] > 0.5


@pytest.mark.parametrize("r", C.SF_R)
def test_a_wrong_retardation_factor_fails(r):
    """R off by 10 % (as a wrong density convention might give) is caught."""
    wrong = 1.0 + (r - 1.0) * 1.1 if r > 1.0 else 1.1
    run = S.synthetic_run(decks.Strip(r, 1.25), r_actual=wrong)
    g = S.grade(run, S.synthetic_run(decks.Strip(1.0, 1.25)))
    assert g["verdict"] == "FAIL"
    assert "front_position_frac" in g["failed"] or "c_over_c0_max" in g["failed"]


@pytest.mark.parametrize("r,dx", VARIANTS)
def test_an_exact_fixed_concentration_solution_fails_the_flux_inlet_limits(r, dx):
    """Why the case was regraded: with no numerical error at all, one inlet
    type does not meet the limits against the other, because the fronts are
    about one dispersivity apart. The engine has a flux inlet."""
    run = S.synthetic_run(decks.Strip(r, dx), profile=S.fixed_inlet)
    r1 = S.synthetic_run(decks.Strip(1.0, dx), profile=S.fixed_inlet)
    g = S.grade(run, None if r == 1.0 else r1)
    assert g["verdict"] == "FAIL"
    assert "front_position_frac" in g["failed"]
    assert g["max_vs_fixed_inlet"] < 1e-12
    assert g["inlet_type_gap_max"] == pytest.approx(g["c_over_c0_max"])


def _upwind(dx):
    """The flux-inlet front with first-order upwind's numerical dispersion."""
    return lambda x, d, r: S.flux_inlet(x, d, r, C.SF_D + 0.5 * C.SF_V * dx)


@pytest.mark.parametrize("r,dx", VARIANTS)
def test_numerical_dispersion_alone_is_an_expected_failure(r, dx):
    run = S.synthetic_run(decks.Strip(r, dx), profile=_upwind(dx))
    r1 = S.synthetic_run(decks.Strip(1.0, dx), profile=_upwind(dx))
    cell = S.grade(run, None if r == 1.0 else r1)
    assert cell["verdict"] == "FAIL" and set(cell["failed"]) <= S.XFAIL_KEYS
    if r != 1.0:
        assert cell["retardation_scaling_max"] < 1e-9
    S.apply_expected_failure(cell, dx)
    assert cell["verdict"] == "XFAIL" and cell["note"].startswith("XFAIL: first-order upwind")


@pytest.mark.parametrize("dx", SPACINGS)
def test_expected_failure_does_not_cover_sorption_mass_or_an_unmarked_mesh(dx):
    # a wrong retardation factor breaks the retardation clock: FAIL, not XFAIL
    wrong = S.synthetic_run(decks.Strip(2.0, dx), r_actual=1.6, profile=_upwind(dx))
    r1 = S.synthetic_run(decks.Strip(1.0, dx), profile=_upwind(dx))
    cell = S.apply_expected_failure(S.grade(wrong, r1), dx)
    assert cell["verdict"] == "FAIL" and "retardation_scaling_max" in cell["failed"]
    # a mass imbalance too
    run = S.synthetic_run(decks.Strip(1.0, dx), profile=_upwind(dx))
    for d in C.SF_DAYS:
        run.stored[d] *= 1.01
    cell = S.apply_expected_failure(S.grade(run), dx)
    assert cell["verdict"] == "FAIL" and "mass_balance_frac" in cell["failed"]
    # a marked mesh that passes is XPASS, which gates
    exact = S.apply_expected_failure(S.grade(S.synthetic_run(decks.Strip(1.0, dx))), dx)
    assert exact["verdict"] == "XPASS"
    # a mesh that is not marked is graded plainly
    assert S.apply_expected_failure({"verdict": "FAIL", "failed": ["c_over_c0_max"]},
                                    0.3125)["verdict"] == "FAIL"


def test_a_mass_imbalance_fails_and_a_wrong_velocity_is_an_error():
    strip = decks.Strip(1.0, 2.5)
    run = S.synthetic_run(strip)
    run.stored = {d: m * 1.002 for d, m in run.stored.items()}
    g = S.grade(run)
    assert g["verdict"] == "FAIL" and g["failed"] == ["mass_balance_frac"]
    run = S.synthetic_run(strip)
    run.velocity = {d: v * 1.02 for d, v in run.velocity.items()}
    g = S.grade(run)
    assert g["verdict"] == "ERROR" and "seepage velocity" in g["note"]


def test_a_sorbing_run_cannot_be_graded_without_the_unsorbed_one():
    with pytest.raises(ValueError):
        S.grade(S.synthetic_run(decks.Strip(2.0, 5.0)))


def test_a_profile_that_never_reaches_one_half_fails():
    run = S.synthetic_run(decks.Strip(1.0, 5.0))
    run.conc = {d: np.full_like(c, 0.9) for d, c in run.conc.items()}
    g = S.grade(run)
    assert g["verdict"] == "FAIL" and "front_position_frac" in g["failed"]


# ── reading engine output ───────────────────────────────────────────────────
def _write_output(path: Path, strip: decks.Strip, basis: str) -> None:
    """An HDF5 file with the datasets the reader uses, filled from the reference."""
    h5py = pytest.importorskip("h5py")
    x = np.array(strip.centres())[::-1]                # not in x order, on purpose
    days = decks.report_times_days()[1:]               # the engine writes no t = 0 record
    hg = np.array([decks.steady_head(float(xi)) for xi in x])
    area = np.full(len(x), strip.dx * decks.WIDTH)
    scale = strip.engine_r if basis.startswith("legacy BULK") else 1.0
    conc = np.array([[S.reference(float(xi), d, strip.r) * decks.C0 * scale for xi in x]
                     for d in days])
    terms = ["init", "storage", "residual", "boundary_in", "boundary_out",
             "boundary_flux_in", "boundary_flux_out"]
    ledger = np.zeros((len(days), 1, len(terms)))
    stored = (conc / scale * strip.engine_r * C.SF_N * hg * area).sum(axis=1)
    ledger[:, 0, terms.index("boundary_in")] = stored + 3.0
    ledger[:, 0, terms.index("boundary_out")] = 3.0
    path.unlink(missing_ok=True)
    with h5py.File(path, "w") as f:
        f["Mesh2_face_x"] = x
        f["Mesh2_face_area"] = area
        f["time"] = np.array(days) + S._start_serial()
        ds = f.create_dataset("Mesh2_face_gw_sat_conc", data=conc[:, None, :])
        ds.attrs["concentration_basis"] = np.bytes_(basis)
        ds.attrs["species_names"] = np.bytes_(decks.SPECIES)
        f["Mesh2_face_gw_hg"] = np.tile(hg, (len(days), 1))
        f["Mesh2_face_gw_qx"] = np.tile(
            [decks.seepage_velocity(float(xi)) * C.SF_N for xi in x], (len(days), 1))
        led = f.create_dataset("groundwater_transport_ledger", data=ledger)
        led.attrs["terms"] = np.bytes_(",".join(terms))


@pytest.mark.parametrize("basis", ["legacy BULK: total inventory / water volume",
                                   "dissolved equivalent: total inventory / (capacity)"])
def test_reader_returns_dissolved_concentration_whatever_the_reporting_basis(basis):
    WORK.mkdir(parents=True, exist_ok=True)
    strip = decks.Strip(5.0, 5.0)
    path = WORK / f"synthetic_{basis.split()[0]}.h5"
    _write_output(path, strip, basis)
    run = S.read_run(path, strip)
    assert list(run.x) == strip.centres()
    for d in C.SF_DAYS:
        want = [S.reference(x, d, strip.r) for x in strip.centres()]
        assert run.conc[d] == pytest.approx(want, rel=1e-12, abs=1e-15)
        assert run.stored[d] == pytest.approx(run.inflow[d], rel=1e-12)
        assert run.velocity[d][0] == pytest.approx(decks.seepage_velocity(2.5))
    r1 = decks.Strip(1.0, 5.0)
    _write_output(path, r1, basis)
    unsorbed = S.read_run(path, r1)
    assert sorted(unsorbed.early) == S.scaled_days()
    assert S.grade(run, unsorbed)["verdict"] == "PASS"


def test_reader_refuses_an_unknown_basis_and_a_missing_record():
    h5py = pytest.importorskip("h5py")
    WORK.mkdir(parents=True, exist_ok=True)
    strip = decks.Strip(2.0, 5.0)
    path = WORK / "synthetic_bad.h5"
    _write_output(path, strip, "something else")
    with pytest.raises(ValueError, match="basis"):
        S.read_run(path, strip)
    _write_output(path, strip, "legacy BULK: total inventory / water volume")
    with h5py.File(path, "r+") as f:
        f["time"][...] = f["time"][...] + 0.5
    with pytest.raises(ValueError, match="no report record"):
        S.read_run(path, strip)


# ── the suite ───────────────────────────────────────────────────────────────
def test_without_an_engine_every_cell_is_skip_or_unavailable(monkeypatch):
    from suites.analytical.groundwater import suite
    results = WORK / "no_engine_results"
    monkeypatch.setattr(suite, "RESULTS", results)
    envelope = suite.run(["--exe", str(WORK / "no_such_engine")])
    cells = envelope["cells"]
    assert {c["verdict"] for c in cells} == {"SKIP", "UNAVAILABLE"}
    ours = [c for c in cells if c["case"] == S.CASE_ID]
    others = [c for c in cells if c["case"] != S.CASE_ID]
    assert [c["verdict"] for c in ours] == ["UNAVAILABLE"] * 6
    assert [c["solver"] for c in ours] == [S.solver_label(s) for s in S.variants()]
    assert all(c["reference_class"] == "analytic" for c in ours)
    assert [c["case"] for c in others] == [c.id for c in C.CASES if c.id != S.CASE_ID]
    assert all(c["verdict"] == "SKIP" and c["solver"] == "reference-only" for c in others)
    assert (results / "scores.json").exists()
    assert not (results / S.CASE_ID).exists()            # nothing was run
    from harness import scoring
    assert scoring.exit_code(envelope) == 0
    assert suite.report([]) == []                        # no graded cell, no table


def test_fine_flag_adds_the_fine_spacing_and_max_wall_skips_the_costly_runs(monkeypatch):
    from suites.analytical.groundwater import suite
    monkeypatch.setattr(suite, "RESULTS", WORK / "no_engine_results")
    envelope = suite.run(["--exe", str(WORK / "no_such_engine"), "--fine"])
    ours = [c for c in envelope["cells"] if c["case"] == S.CASE_ID]
    assert sorted({c["mesh_spacing_m"] for c in ours}) == [1.25, 2.5, 5.0]
    assert {c["verdict"] for c in ours} == {"UNAVAILABLE"}
    # --max-wall is decided before anything is launched
    cells = S.run_cells(WORK / "no_such_engine", WORK / "no_engine_results",
                        spacings=(1.25,), max_wall=1.0)
    assert [c["verdict"] for c in cells] == ["SKIP"] * 3
    assert all("--max-wall" in c["note"] for c in cells)


def test_an_engine_that_cannot_be_launched_is_unavailable_not_a_failure():
    WORK.mkdir(parents=True, exist_ok=True)
    fake = WORK / "not_an_engine"
    fake.write_text("this is not an executable\n", encoding="utf-8")
    fake.chmod(0o755)
    cells = S.run_cells(fake, WORK / "bad_engine_results", spacings=(5.0,), jobs=1)
    assert len(cells) == 3
    assert {c["verdict"] for c in cells} <= {"UNAVAILABLE", "ERROR"}
    assert "PASS" not in {c["verdict"] for c in cells}


def test_a_stale_reference_is_an_error_and_is_not_run(monkeypatch):
    from suites.analytical import refkit
    from suites.analytical.groundwater import suite
    monkeypatch.setattr(suite, "RESULTS", WORK / "no_engine_results")
    real = refkit.cells

    def stale(*args, **kwargs):
        return [{**c, "verdict": "ERROR", "note": "reference.csv: differs"}
                if c["case"] == S.CASE_ID else c for c in real(*args, **kwargs)]

    monkeypatch.setattr(refkit, "cells", stale)
    envelope = suite.run(["--exe", str(WORK / "no_such_engine")])
    ours = [c for c in envelope["cells"] if c["case"] == S.CASE_ID]
    assert [(c["solver"], c["verdict"]) for c in ours] == [("reference-only", "ERROR")]


def test_report_table_lists_only_graded_cells():
    graded = {"case": S.CASE_ID, "retardation_factor": 2.0, "mesh_spacing_m": 2.5,
              "c_over_c0_rms": 0.04, "c_over_c0_max": 0.18, "front_position_frac": 0.15,
              "mass_balance_frac": 4e-8, "verdict": "FAIL"}
    table = S.report_table([graded, *S.unavailable_cells()])
    assert table.count("\n") == 3 and "| 2 | 2.5 | 0.0400 | 0.1800 | 0.1500 | 4.0e-08 | FAIL |" in table


# ── opt-in: the engine itself ───────────────────────────────────────────────
@pytest.mark.skipif(os.environ.get("GW_SORBING_ENGINE_TEST") != "1",
                    reason="explicit engine run: set GW_SORBING_ENGINE_TEST=1 and OPENSWMM_EXE")
def test_engine_run_conserves_mass_and_retards_by_the_stated_factor():
    from harness import engines
    exe = Path(os.environ.get("OPENSWMM_EXE", str(engines.REFACT_EXE))).resolve()
    assert engines.available(exe), "the requested engine is unavailable"
    cells = S.run_cells(exe, WORK / "engine_test_results", spacings=(5.0,))
    assert [c["verdict"] for c in cells] == ["FAIL"] * 3      # see ENGINE_RUN_REPORT.md
    for c in cells:
        assert c["mass_balance_frac"] < 1e-6
        assert c["velocity_dev_frac"] < 0.005
        assert "mass_balance_frac" not in c["failed"]
        if c["retardation_factor"] != 1.0:
            assert c["retardation_scaling_max"] < 1e-4
