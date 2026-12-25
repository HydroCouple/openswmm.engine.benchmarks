"""Engine-run machinery of the heat suite, checked without an engine.

Deck generation is deterministic and carries the sections each case needs;
each grader passes on output built from the reference and fails on output
that is wrong; and with no executable every cell is UNAVAILABLE or SKIP.
None of this runs an engine: ``suites/analytical/heat/ENGINE_RUN_REPORT.md``
records what a real one did.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from harness import scoring, suites as registry                       # noqa: E402
from suites.analytical.heat import cases as C, decks, enginerun, grade  # noqa: E402
from suites.analytical.heat import references as R                    # noqa: E402

HOUR, DAY = 3600.0, 86400.0
SUITE = "analytical/heat"


# ── decks ───────────────────────────────────────────────────────────────────
def _all_decks():
    return ([decks.pond(f, s) for f in C.POND_SETS for s in decks.SOLVERS]
            + [decks.two_body(v, s) for v in C.BED_VHYP for s in decks.SOLVERS]
            + [decks.daily_signal(C.DS_YBED[0], C.DS_VHYP[1], days=3),
               decks.daily_signal(C.DS_YBED[0], C.DS_VHYP[1], days=3, bed=False),
               decks.ground_column(C.GC_ALPHA[0], days=2)])


def test_decks_are_deterministic():
    for a, b in zip(_all_decks(), _all_decks()):
        assert a.files == b.files and a.meta == b.meta
        assert f"{a.name}.inp" in a.files


def test_deck_write_is_byte_stable(tmp_path):
    deck = decks.pond("shaded-reach")
    first = deck.write(tmp_path / "a").read_bytes()
    assert first == deck.write(tmp_path / "b").read_bytes()
    assert b"\r" not in first
    assert sorted(p.name for p in (tmp_path / "a").iterdir()) == ["pond.heat", "pond.inp"]


@pytest.mark.parametrize("forcing", list(C.POND_SETS))
def test_pond_deck_states_the_case(forcing):
    f, t0 = C.POND_SETS[forcing]
    deck = decks.pond(forcing, "EULERIAN_ARD", 900.0)
    inp, heat = deck.files["pond.inp"], deck.files["pond.heat"]
    for section in ("[OPTIONS]", "[TEMPERATURE]", "[TIMESERIES]", "[STORAGE]",
                    "[OUTFALLS]", "[PROCESS_COMPONENTS]"):
        assert section in inp
    assert "HEAT_TRANSPORT ON" in inp and "QUALITY_SOLVER EULERIAN_ARD" in inp
    assert "ROUTING_STEP 900" in inp and "WET_STEP 00:15:00" in inp
    assert 'org.hydrocouple.openswmm.heat config="pond.heat"' in inp
    # air temperature in degF, wind in mph, depth in feet: the case's numbers
    air = float(inp.split("[TIMESERIES]\n")[1].split()[3])
    assert math.isclose((air - 32.0) * 5.0 / 9.0, f.air_temp_c, abs_tol=1e-9)
    wind = float(inp.split("WINDSPEED MONTHLY ")[1].split()[0])
    assert math.isclose(wind * decks.MPH, f.wind_m_per_s, rel_tol=1e-9)
    assert f"HUMIDITY {f.rel_humidity_pct:g}" in inp
    storage = inp.split("[STORAGE]\n")[1].splitlines()[0].split()
    assert math.isclose(float(storage[3]) * decks.FT, C.POND_DEPTH, rel_tol=1e-9)
    assert storage[4:8] == ["FUNCTIONAL", "0", "0", f"{decks.POND_AREA_FT2:g}"]
    for section in ("[HEAT_SOURCES]", "[HEAT_FLUXES]", "[RADIATIVE_FLUXES]"):
        assert section in heat
    assert f"INITIAL_STATE GLOBAL {t0:g}" in heat
    assert "SURFACE_EXCHANGE ON" in heat and "RADIATIVE_EXCHANGE ON" in heat
    assert f"SHORTWAVE GLOBAL {f.shortwave_w_per_m2:g}" in heat
    assert f"SKY_VIEW GLOBAL {f.sky_view:g}" in heat
    assert ("[CLOUD_COVER]" in heat) == (f.cloud_fraction > 0.0)
    if f.cloud_fraction > 0.0:
        assert f"FRACTION GLOBAL {f.cloud_fraction:g}" in heat


def test_short_steps_do_not_write_a_wet_step():
    assert "WET_STEP" not in decks.pond("warm-sunny").files["pond.inp"]


@pytest.mark.parametrize("v_hyp", C.BED_VHYP)
def test_two_body_deck_states_the_case(v_hyp):
    deck = decks.two_body(v_hyp, "LAGRANGIAN")
    inp, heat = deck.files["bed.inp"], deck.files["bed.heat"]
    assert math.isclose(decks.bed_hydraulic_radius(), C.BED_R)
    assert "QUALITY_SOLVER LAGRANGIAN" in inp and "RECT_OPEN" in inp
    for section in ("[JUNCTIONS]", "[CONDUITS]", "[XSECTIONS]", "[PROCESS_COMPONENTS]"):
        assert section in inp
    assert "[INFLOWS]" not in inp and "[TEMPERATURE]" not in inp
    a, b = [ln.split() for ln in inp.split("[JUNCTIONS]\n")[1].splitlines()[:2]]
    assert a[1:] == b[1:]                                   # one level: still water
    assert math.isclose(float(a[3]) * decks.FT, decks.BED_DEPTH, rel_tol=1e-9)
    assert f"INITIAL_STATE GLOBAL {C.BED_TW0:g}" in heat
    assert "SEDIMENT_EXCHANGE ON" in heat
    assert "SURFACE_EXCHANGE" not in heat and "RADIATIVE_EXCHANGE" not in heat
    assert f"GROUND_TEMPERATURE GLOBAL {C.BED_TGR:g}" in heat
    assert f"BED_THICKNESS GLOBAL {R.BED_THICKNESS:g}" in heat
    assert f"HYPORHEIC_VELOCITY GLOBAL {v_hyp:g}" in heat
    assert "INITIAL_TEMPERATURE" not in heat                # the bed starts at its default


def test_daily_deck_mixes_two_constant_temperatures_at_constant_flow():
    deck = decks.daily_signal(0.1, 5.0e-6, days=3)
    inp, heat = deck.files["daily.inp"], deck.files["daily.heat"]
    for section in ("[JUNCTIONS]", "[OUTFALLS]", "[CONDUITS]", "[INFLOWS]", "[TIMESERIES]"):
        assert section in inp
    assert inp.count(" DUMMY ") == 2 and " FIXED " in inp
    assert f"EXTERNAL_INFLOW NODE Hot {C.DS_TM + C.DS_DT:g}" in heat
    assert f"EXTERNAL_INFLOW NODE Cold {C.DS_TM - C.DS_DT:g}" in heat
    assert "SEDIMENT_EXCHANGE ON" in heat and "BED_THICKNESS GLOBAL 0.1" in heat
    assert "TIMESERIES" not in heat           # [HEAT_SOURCES] refuses a series
    hot, cold = {}, {}
    for line in inp.split("[TIMESERIES]\n")[1].splitlines():
        name, date, clock, value = line.split()
        (hot if name == "QHOT" else cold)[(date, clock)] = float(value)
    assert hot.keys() == cold.keys() and len(hot) == 3 * 288 + 2
    total = [hot[k] + cold[k] for k in hot]
    assert max(total) - min(total) < 1e-8
    assert math.isclose(total[0] * decks.CFS, decks.DS_FLOW, rel_tol=1e-7)
    # the mixed temperature is the case's sinusoid at every knot
    for k, (key, q_hot) in enumerate(hot.items()):
        mixed = ((C.DS_TM + C.DS_DT) * q_hot + (C.DS_TM - C.DS_DT) * cold[key]) / total[k]
        want = C.DS_TM + C.DS_DT * math.sin(R.OMEGA_DAY * k * decks.DS_KNOT)
        assert abs(mixed - want) < 1e-6
    off = decks.daily_signal(0.1, 5.0e-6, days=3, bed=False).files["daily.heat"]
    assert "SEDIMENT_EXCHANGE OFF" in off


@pytest.mark.parametrize("alpha", C.GC_ALPHA)
def test_ground_deck_realises_the_tabulated_diffusivity(alpha):
    deck = decks.ground_column(alpha, days=2)
    inp = deck.files["ground.inp"]
    for section in ("[2D_OPTIONS]", "[2D_VERTICES]", "[2D_TRIANGLES]", "[2D_AQUIFER]",
                    "[GW_TRANSPORT_OPTIONS]", "[GW_TRANSPORT_PARAMS]", "[TIMESERIES]"):
        assert section in inp
    assert "THERMAL_MODEL POROUS_EQUILIBRIUM" in inp and "CONDUCTION YES" in inp
    assert "SURFACE_THERMAL_BC TIMESERIES TSURF" in inp
    assert "REPORT_2D_VARIABLES DEPTH GROUNDWATER HEAT" in inp
    rho_s, c_s, lam_s = (float(x) for x in
                         inp.split("[GW_TRANSPORT_PARAMS]\n")[1].split()[1:4])
    n = decks.GC_POROSITY
    conductivity = (1.0 - n) * lam_s + n * decks.GC_WATER_CONDUCTIVITY
    capacity = (1.0 - n) * rho_s * c_s + n * R.WATER_DENSITY * R.WATER_SPECIFIC_HEAT
    assert math.isclose(conductivity / capacity, alpha, rel_tol=1e-8)
    assert lam_s > 0.0
    first = inp.split("[TIMESERIES]\n")[1].splitlines()
    assert float(first[0].split()[3]) == C.GC_TM
    assert math.isclose(float(first[72].split()[3]), C.GC_TM + C.GC_DT)   # 6 h: the maximum
    assert math.isclose(deck.meta["layer_thickness_m"], 0.01)


# ── graders: tolerances and reference rows ──────────────────────────────────
def test_graders_use_the_registry_tolerances_unchanged():
    for case in C.CASES:
        if case.table is None:
            continue
        want = {k: v for k, v in case.tolerance.items() if k != "basis"}
        assert grade.tolerance(case.id) == want
    assert grade.tolerance(grade.POND_ID) == {
        "equilibrium_abs_c": 0.02, "series_abs_c": 0.05, "time_constant_frac": 0.02}
    assert grade.tolerance(grade.TWO_BODY_ID) == {
        "temperature_abs_c": 0.02, "energy_closure_frac": 1.0e-4}
    assert grade.tolerance(grade.DAILY_ID) == {
        "amplitude_ratio_frac": 0.02, "lag_h": 0.1, "mean_temperature_abs_c": 0.05}
    assert grade.tolerance(grade.GROUND_ID) == {
        "amplitude_ratio_frac": 0.05, "lag_h": 0.25, "damping_depth_frac": 0.03}


def test_reference_rows_are_the_committed_tables():
    rows = grade.reference_rows(grade.POND_ID)
    assert len(rows) == len(C.POND_SETS) * len(C.POND_HOURS)
    assert rows[0]["forcing"] == "warm-sunny" and rows[0]["t_water_c"] == 15.0
    assert len(grade.reference_rows(grade.DAILY_ID)) == len(C.DS_YBED) * len(C.DS_VHYP)


def test_harmonic_recovers_a_known_signal():
    t = np.arange(300.0, 2 * DAY + 1, 300.0)
    y = 3.0 + 2.0 * np.sin(R.OMEGA_DAY * (t - 2.5 * HOUR))
    mean, p, resid = grade.harmonic(t, y)
    assert math.isclose(mean, 3.0, abs_tol=1e-9) and math.isclose(abs(p), 2.0, abs_tol=1e-9)
    assert math.isclose(-np.angle(p) / R.OMEGA_DAY / HOUR, 2.5, abs_tol=1e-9)
    assert resid < 1e-9


# ── pond ────────────────────────────────────────────────────────────────────
def _pond_reference(forcing):
    f, t0 = C.POND_SETS[forcing]
    t_h = np.arange(1.0, decks.POND_DAYS * 24 + 1)
    return t_h, np.array(R.pond_series(list(t_h * HOUR), t0, C.POND_DEPTH, f, C.POND_DT))


@pytest.mark.parametrize("forcing", list(C.POND_SETS))
def test_pond_grader_passes_on_the_reference_and_fails_on_wrong_output(forcing):
    t_h, temp = _pond_reference(forcing)
    good = grade.grade_pond(t_h, temp, forcing)
    assert good["verdict"] == "PASS"
    assert good["equilibrium_abs_err_c"] < 1e-3 and good["series_max_abs_err_c"] < 1e-9
    assert good["time_constant_frac_err"] < 0.005
    # a wrong equilibrium: the whole curve 0.1 degC high
    high = grade.grade_pond(t_h, temp + 0.1, forcing)
    assert high["verdict"] == "FAIL" and high["equilibrium_abs_err_c"] > 0.02
    # the right equilibrium reached 10 % too slowly
    f, t0 = C.POND_SETS[forcing]
    slow = np.array(R.pond_series(list(t_h * HOUR), t0, 1.1 * C.POND_DEPTH, f, C.POND_DT))
    got = grade.grade_pond(t_h, slow, forcing)
    assert got["verdict"] == "FAIL" and got["time_constant_frac_err"] > 0.05
    assert got["equilibrium_abs_err_c"] < 0.02
    # no heat exchange at all
    still = grade.grade_pond(t_h, np.full_like(t_h, t0) + 1e-4 * np.exp(-t_h), forcing)
    assert still["verdict"] == "FAIL" and still["time_constant_frac_err"] is None


def test_pond_grader_refuses_a_short_or_broken_run():
    t_h, temp = _pond_reference("warm-sunny")
    with pytest.raises(ValueError):
        grade.grade_pond(t_h[:300], temp[:300], "warm-sunny")      # under ten time constants
    bad = temp.copy()
    bad[5] = np.nan
    with pytest.raises(ValueError):
        grade.grade_pond(t_h, bad, "warm-sunny")
    with pytest.raises(ValueError):
        grade.grade_pond(t_h, temp, "no-such-forcing")


# ── two-body ────────────────────────────────────────────────────────────────
def _two_body_reference(v_hyp, t_w0=C.BED_TW0):
    t_h = np.arange(1, decks.BED_DAYS * 144 + 1) / 6.0          # every ten minutes
    args = C._bed_args(v_hyp)
    return t_h, np.array([R.two_body(t * HOUR, t_w0, C.BED_TB0, C.BED_TGR, *args)[0]
                          for t in t_h])


@pytest.mark.parametrize("v_hyp", C.BED_VHYP)
def test_two_body_grader_passes_on_the_reference(v_hyp):
    t_h, temp = _two_body_reference(v_hyp)
    got = grade.grade_two_body(np.round(t_h * 3600) / 3600, temp, v_hyp, C.BED_R)
    assert got["verdict"] == "PASS" and got["water_max_abs_err_c"] < 1e-9
    assert got["implied_bed_max_abs_err_c"] < 0.005
    # the bed columns are reported as not graded, never as zero error
    assert got["bed_max_abs_err_c"] is None and got["energy_closure_frac"] is None


def test_two_body_grader_fails_on_wrong_output():
    t_h, slow = _two_body_reference(C.BED_VHYP[0])
    t_h = np.round(t_h * 3600) / 3600
    # conduction only, graded as the hyporheic variant
    assert grade.grade_two_body(t_h, slow, C.BED_VHYP[1])["verdict"] == "FAIL"
    # no exchange with the bed
    assert grade.grade_two_body(t_h, np.full_like(t_h, C.BED_TW0), 0.0)["verdict"] == "FAIL"
    # a bed with twice the hydraulic radius above it
    c_w, c_b, g_wb, g_bg = C._bed_args(0.0)
    deep = np.array([R.two_body(t * HOUR, C.BED_TW0, C.BED_TB0, C.BED_TGR,
                                2 * c_w, c_b, g_wb, g_bg)[0] for t in t_h])
    got = grade.grade_two_body(t_h, deep, 0.0)
    assert got["verdict"] == "FAIL" and got["water_max_abs_err_c"] > 0.1
    with pytest.raises(ValueError):
        grade.grade_two_body(t_h, slow, 1.0e-3)                  # not a tabulated velocity
    with pytest.raises(ValueError):
        grade.grade_two_body(t_h[::7], slow[::7], 0.0)           # the tabulated times are missing


# ── daily signal ────────────────────────────────────────────────────────────
FLOW, VOLUME, BED_AREA = 0.008, 100.0, 1100.0


def _daily_series(y_bed, v_hyp, bed=True, days=2):
    """Water of a mixed reach over the reference bed, in the periodic state."""
    c_b = R.bed_capacities(1.0, y_bed)[1]
    g_wb, g_bg = R.bed_conductances(y_bed, v_hyp)
    f = grade.RHO_C * FLOW / BED_AREA
    cap = grade.RHO_C * VOLUME / BED_AREA
    w = R.OMEGA_DAY
    h = g_wb / (g_wb + g_bg + 1j * w * c_b) if bed else 1.0
    z = g_wb * (1.0 - h)
    p_up = complex(C.DS_DT, 0.0)
    p_w = f * p_up / (f + 1j * w * cap + z)
    # mean: F (m_up - m_w) = G_wb (m_w - m_b),  m_b = (G_wb m_w + G_bg T_gr) / G
    k = g_wb * g_bg / (g_wb + g_bg) if bed else 0.0
    m_w = (f * C.DS_TM + k * C.BED_TGR) / (f + k)
    t = np.arange(300.0, days * DAY + 1, 300.0) + 28 * DAY
    wave = lambda m, p: m + (p * np.exp(1j * w * t)).imag     # noqa: E731
    return dict(t_s=t, t_up_c=wave(C.DS_TM, p_up), t_water_c=wave(m_w, p_w),
                flow=FLOW, volume=VOLUME, bed_area=BED_AREA)


@pytest.mark.parametrize("y_bed", C.DS_YBED)
@pytest.mark.parametrize("v_hyp", C.DS_VHYP)
def test_daily_grader_recovers_the_reference_bed(y_bed, v_hyp):
    got = grade.grade_daily(**_daily_series(y_bed, v_hyp), y_bed=y_bed, v_hyp=v_hyp,
                            control_flux_per_degc=0.0)
    assert got["verdict"] == "PASS"
    assert got["amplitude_ratio_frac_err"] < 1e-6 and got["lag_abs_err_h"] < 1e-6
    assert got["mean_bed_abs_err_c"] < 1e-8 and got["flux_amplitude_frac_err"] < 1e-8
    assert math.isclose(got["inflow_amplitude_c"], C.DS_DT, rel_tol=1e-9)
    assert got["water_amplitude_c"] < C.DS_DT            # the reach damps its inflow


def test_daily_grader_fails_on_a_wrong_bed():
    thin, thick = C.DS_YBED[0], C.DS_YBED[2]
    # a 5 cm bed graded as the 20 cm one
    got = grade.grade_daily(**_daily_series(thin, 0.0), y_bed=thick, v_hyp=0.0,
                            control_flux_per_degc=0.0)
    assert got["verdict"] == "FAIL" and got["amplitude_ratio_frac_err"] > 0.5
    # no bed at all: the inferred bed copies the water
    got = grade.grade_daily(**_daily_series(thick, 0.0, bed=False), y_bed=thick, v_hyp=0.0,
                            control_flux_per_degc=0.0)
    assert got["verdict"] == "FAIL" and got["amplitude_ratio"] > 0.99
    assert got["lag_abs_err_h"] > 1.0
    # hyporheic exchange missing
    got = grade.grade_daily(**_daily_series(thick, 0.0), y_bed=thick, v_hyp=C.DS_VHYP[1],
                            control_flux_per_degc=0.0)
    assert got["verdict"] == "FAIL"


def test_daily_grader_does_not_grade_what_it_cannot_resolve():
    series = _daily_series(C.DS_YBED[3], 0.0)
    none = grade.grade_daily(**series, y_bed=C.DS_YBED[3], v_hyp=0.0,
                             control_flux_per_degc=None)
    assert none["verdict"] == "SKIP"
    coarse = grade.grade_daily(**series, y_bed=C.DS_YBED[3], v_hyp=0.0,
                               control_flux_per_degc=0.01)
    assert coarse["verdict"] == "SKIP" and coarse["resolution_frac"] > 0.01
    fine = grade.grade_daily(**series, y_bed=C.DS_YBED[3], v_hyp=0.0,
                             control_flux_per_degc=0.001)
    assert fine["verdict"] == "PASS"


def test_water_balance_reports_no_flux_without_a_bed():
    b = grade.water_balance(**_daily_series(C.DS_YBED[1], 0.0, bed=False))
    assert b["flux_amplitude_per_degc"] < 1e-9 and abs(b["q_mean"]) < 1e-9
    with pytest.raises(ValueError):
        short = _daily_series(C.DS_YBED[1], 0.0)
        grade.water_balance(**{**short, "t_s": short["t_s"][:100],
                               "t_up_c": short["t_up_c"][:100],
                               "t_water_c": short["t_water_c"][:100]})


# ── ground column ───────────────────────────────────────────────────────────
def _ground_series(alpha):
    depth = (np.arange(decks.GC_LAYERS) + 0.5) * decks.GC_THICKNESS / decks.GC_LAYERS
    t = np.arange(0.0, DAY + 1, 300.0) + 19 * DAY
    temp = np.array([[R.ground_wave(z, s, C.GC_TM, C.GC_DT, alpha) for z in depth] for s in t])
    return t, depth, temp


@pytest.mark.parametrize("alpha", C.GC_ALPHA)
def test_ground_grader_passes_on_the_reference(alpha):
    got = grade.grade_ground(*_ground_series(alpha), alpha)
    assert got["verdict"] == "PASS" and got["depths_graded"] >= 3
    assert got["amplitude_ratio_max_frac_err"] < 1e-9 and got["lag_max_abs_err_h"] < 1e-9
    assert got["damping_depth_frac_err"] < 1e-9


def test_ground_grader_fails_on_wrong_output():
    t, depth, temp = _ground_series(C.GC_ALPHA[2])
    got = grade.grade_ground(t, depth, temp, C.GC_ALPHA[0])       # the wrong diffusivity
    assert got["verdict"] == "FAIL" and got["damping_depth_frac_err"] > 0.5
    flat = np.full_like(temp, C.GC_TM) + 1e-6 * (temp - C.GC_TM)  # almost no conduction
    assert grade.grade_ground(t, depth, flat, C.GC_ALPHA[2])["verdict"] == "FAIL"
    # the surface wave copied to every depth: no damping, no lag
    surface = np.repeat(temp[:, :1], temp.shape[1], axis=1)
    got = grade.grade_ground(t, depth, surface, C.GC_ALPHA[2])
    assert got["verdict"] == "FAIL" and got["damping_depth_frac_err"] is None
    with pytest.raises(ValueError):
        grade.grade_ground(t, depth, temp, 4.2e-7)                # not tabulated


# ── the suite without an engine ─────────────────────────────────────────────
def test_every_reference_case_has_engine_variants_and_unique_cells():
    variants = enginerun.variants()
    keys = [(v.case, v.solver) for v in variants]
    assert len(keys) == len(set(keys))
    have = {v.case_id for v in variants}
    assert have == {c.id for c in C.CASES if c.table is not None}
    for v in variants:
        assert v.case.split("/")[0] == v.case_id
        assert (v.run is None) == bool(v.note)
    for case_id, solvers in ((grade.POND_ID, set(decks.SOLVERS)),
                             (grade.TWO_BODY_ID, set(decks.SOLVERS)),
                             (grade.DAILY_ID, set(decks.SOLVERS)),
                             (grade.GROUND_ID, {enginerun.NO_SOLVER})):
        assert {v.solver for v in variants if v.case_id == case_id} == solvers


def _run_without_engine(tmp_path, monkeypatch, argv):
    mod = registry.discover([SUITE])[SUITE]
    monkeypatch.setattr(mod, "RESULTS", tmp_path / "results")
    return mod, mod.run(argv)


def _check_no_engine_envelope(envelope):
    cells = envelope["cells"]
    assert len(cells) == len(enginerun.variants()) + 1            # plus the planned case
    assert {c["verdict"] for c in cells} == {"UNAVAILABLE", "SKIP"}
    assert not any(c["verdict"] == "PASS" for c in cells)
    assert scoring.exit_code(envelope) == 0
    skipped = {(c["case"], c["solver"]) for c in cells if c["verdict"] == "SKIP"}
    assert skipped == {("stream-temperature-dataset", "reference-only"),
                       (grade.DAILY_ID, "EULERIAN_ARD"), (grade.DAILY_ID, "LAGRANGIAN")}
    for c in cells:
        assert c["note"]
        assert "equilibrium_abs_err_c" not in c and "water_max_abs_err_c" not in c


def test_a_missing_executable_gives_unavailable_or_skip_for_every_cell(tmp_path, monkeypatch):
    mod, envelope = _run_without_engine(tmp_path, monkeypatch,
                                        ["--exe", str(tmp_path / "no-such-engine")])
    _check_no_engine_envelope(envelope)
    assert not (tmp_path / "results" / "runs").exists()           # nothing was built or run
    saved = scoring.load(tmp_path / "results" / "scores.json")
    assert [c["verdict"] for c in saved["cells"]] == [c["verdict"] for c in envelope["cells"]]
    (path,) = mod.report([])
    text = path.read_text(encoding="utf-8")
    assert "UNAVAILABLE" in text and "PASS" not in text


def test_an_unresolved_registry_engine_gives_no_pass(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENSWMM_EXE", str(tmp_path / "also-missing"))
    _mod, envelope = _run_without_engine(tmp_path, monkeypatch, ["--max-wall", "300"])
    _check_no_engine_envelope(envelope)


def test_a_stale_reference_blocks_the_engine_runs_of_its_case(tmp_path):
    cells = []
    enginerun.run_cells(None, tmp_path, cells.append, {grade.POND_ID: "reference.csv: stale"})
    pond = [c for c in cells if c["case"].startswith(grade.POND_ID)]
    assert pond and {c["verdict"] for c in pond} == {"ERROR"}
    rest = [c for c in cells if not c["case"].startswith(grade.POND_ID)]
    assert {c["verdict"] for c in rest} == {"UNAVAILABLE", "SKIP"}


def test_a_failing_run_is_an_error_cell_not_a_crash(tmp_path, monkeypatch):
    exe = tmp_path / "engine"
    exe.write_text("#!/bin/sh\nexit 3\n", encoding="utf-8")
    exe.chmod(0o755)
    only = [v for v in enginerun.variants() if v.case_id == grade.TWO_BODY_ID][:1]
    monkeypatch.setattr(enginerun, "variants", lambda: only)
    cells = []
    enginerun.run_cells(exe, tmp_path / "results", cells.append)
    assert len(cells) == 1 and cells[0]["verdict"] in ("ERROR", "UNAVAILABLE")
    assert cells[0]["verdict"] != "PASS"


def test_tables_show_measured_errors_and_ungraded_columns():
    t_h, temp = _two_body_reference(0.0)
    cell = {"case": f"{grade.TWO_BODY_ID}/v_hyp=0", "solver": "LEGACY",
            **grade.grade_two_body(np.round(t_h * 3600) / 3600, temp, 0.0, C.BED_R)}
    idle = {"case": grade.DAILY_ID, "solver": "LAGRANGIAN", "verdict": "SKIP", "note": "x"}
    text = enginerun.tables([cell, idle])
    assert f"### {grade.TWO_BODY_ID}" in text and f"### {grade.DAILY_ID}" in text
    assert "not graded" in text and "| PASS |" in text and "| SKIP |" in text
