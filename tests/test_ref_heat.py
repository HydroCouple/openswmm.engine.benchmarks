"""References of the heat suite (no engine).

Each formula is checked against the equation it claims to solve, a limiting
case, a conservation statement or a second, independent evaluation. The
surface energy balance is the engine manual's (Chapter 9); these tests check
that the reference evaluates those equations correctly, not that the engine
does.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from suites.analytical import refkit                             # noqa: E402
from suites.analytical.heat import cases as C, references as R   # noqa: E402

HOUR, DAY = 3600.0, 86400.0
SETS = list(C.POND_SETS.items())


def _trapz(y, x):
    y, x = np.asarray(y, float), np.asarray(x, float)
    return float(np.sum(0.5 * (y[1:] + y[:-1]) * np.diff(x)))


def _rk4(f, y, t0, t1, n):
    dt, t = (t1 - t0) / n, t0
    for _ in range(n):
        k1 = f(t, y)
        k2 = f(t + dt / 2, y + dt / 2 * k1)
        k3 = f(t + dt / 2, y + dt / 2 * k2)
        k4 = f(t + dt, y + dt * k3)
        y = y + dt / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
        t += dt
    return y


# ── surface energy balance ──────────────────────────────────────────────────
def test_constants_are_the_manuals_defaults():
    # engine manual 9.3.2a and 9.3.11
    assert (R.WATER_DENSITY, R.WATER_SPECIFIC_HEAT) == (1000.0, 4184.0)
    assert (R.WIND_FUNC_COEFF_A, R.WIND_FUNC_COEFF_B, R.PRESSURE_RATIO) == (1.505e-8, 1.6e-8, 1.0)
    assert (R.BED_THERMAL_DIFFUSIVITY, R.BED_THICKNESS, R.GROUND_DEPTH) == (1.0e-6, 0.20, 2.0)
    assert (R.GROUND_TEMPERATURE, R.SEDIMENT_DENSITY, R.SEDIMENT_SPECIFIC_HEAT) == (12.0, 1670.0, 1807.0)
    f = R.Forcing(20.0, 50.0, 1.0, 100.0)
    # engine manual 9.3.12
    assert (f.albedo, f.shade_factor, f.sky_view) == (0.0, 0.0, 1.0)
    assert (f.emiss_water, f.emiss_landcover) == (0.97, 0.97)
    assert (f.atm_emiss_coeff, f.atm_lw_reflection) == (0.5, 0.03)
    assert (f.sw_atten_k, f.sw_atten_n, f.lw_cloud_k) == (0.75, 3.4, 0.17)


def test_flux_terms_match_a_hand_evaluation():
    # the shaded set, written out term by term from the manual's equations
    t_w, t_a, rh, w, j_in, cloud = 14.0, 18.0, 65.0, 1.0, 250.0, 0.4
    es = lambda t: 0.61275 * math.exp(17.27 * t / (237.3 + t))
    e_a, e_w = rh / 100 * es(t_a), es(t_w)
    lv = 1000 * (2499 - 2.36 * t_w)
    evap = (1.505e-8 + 1.6e-8 * w) * (e_w - e_a)                      # m/s
    j_e = 1000 * lv * evap
    bowen = 0.061 * 1.0 * (t_w - t_a) / (e_w - e_a)
    j_h = bowen * j_e
    j_br = 0.97 * 5.67e-8 * (t_w + 273.15) ** 4
    j_sn = (1 - 0.06) * j_in * (1 - 0.75 * cloud ** 3.4) * (1 - 0.65)
    eps_a = (0.5 + 0.0027 * math.sqrt(1000 * e_a)) * (1 + 0.17 * cloud ** 2)
    j_an = 5.67e-8 * (t_a + 273.15) ** 4 * eps_a * (1 - 0.03) * 0.35
    j_lc = 0.97 * 5.67e-8 * (1 - 0.35) * (t_a + 273.15) ** 4
    got = R.flux_terms(t_w, C.POND_SETS["shaded-reach"][0])
    want = {"latent": j_e, "sensible": j_h, "back_longwave": j_br, "net_shortwave": j_sn,
            "atmospheric_longwave": j_an, "landcover_longwave": j_lc,
            "net": j_e + j_h + j_br - j_sn - j_an - j_lc}
    assert set(got) == set(want)
    for k, v in want.items():
        assert got[k] == pytest.approx(v, rel=1e-12), k
    # physically sensible magnitudes: cooler water under warmer, humid air
    assert got["sensible"] < 0 < got["back_longwave"] and 300 < got["back_longwave"] < 450


def test_saturation_vapour_pressure_and_latent_heat():
    assert R.saturation_vapour_pressure(0.0) == pytest.approx(0.61275, rel=1e-15)
    assert R.saturation_vapour_pressure(20.0) == pytest.approx(2.34, abs=0.01)     # kPa
    # the Magnus form is a fit for ordinary temperatures: 1.2 % high at boiling
    assert R.saturation_vapour_pressure(100.0) == pytest.approx(101.325, rel=0.02)
    assert R.latent_heat(0.0) == 2.499e6 and R.latent_heat(25.0) == pytest.approx(2.44e6)


def test_signs_condensation_and_cloud():
    f = R.Forcing(25.0, 100.0, 2.0, 0.0)
    cold = R.flux_terms(5.0, f)
    assert cold["latent"] < 0 and cold["sensible"] < 0          # condensation warms cold water
    assert R.flux_terms(25.0, f)["latent"] == pytest.approx(0.0, abs=1e-9)
    assert R.flux_terms(25.0, f)["sensible"] == 0.0             # finite at zero deficit
    clear = R.Forcing(10.0, 60.0, 1.0, 400.0, 0.0)
    cloudy = R.Forcing(10.0, 60.0, 1.0, 400.0, 1.0)
    a, b = R.flux_terms(10.0, clear), R.flux_terms(10.0, cloudy)
    assert a["net_shortwave"] == 400.0 and b["net_shortwave"] == pytest.approx(100.0)
    assert b["atmospheric_longwave"] == pytest.approx(1.17 * a["atmospheric_longwave"])
    # full shade removes shortwave and never inverts it
    assert R.flux_terms(10.0, R.Forcing(10, 60, 1, 400, shade_factor=1.4))["net_shortwave"] == 0.0
    # wind below zero is floored
    assert R.net_flux(12.0, R.Forcing(10, 60, -3.0, 0)) == R.net_flux(12.0, R.Forcing(10, 60, 0.0, 0))


def _slope_analytic(t, f):
    """dJ_net/dT_w written out by hand (only three terms depend on T_w)."""
    es = R.saturation_vapour_pressure
    e_a = f.rel_humidity_pct / 100 * es(f.air_temp_c)
    wind = R.WIND_FUNC_COEFF_A + R.WIND_FUNC_COEFF_B * max(f.wind_m_per_s, 0.0)
    lv, dlv = R.latent_heat(t), -2360.0
    des = es(t) * 17.27 * 237.3 / (237.3 + t) ** 2
    d_e = R.WATER_DENSITY * wind * (dlv * (es(t) - e_a) + lv * des)
    d_h = R.BOWEN_COEFF * R.WATER_DENSITY * wind * (dlv * (t - f.air_temp_c) + lv)
    d_br = 4 * f.emiss_water * R.STEFAN_BOLTZMANN * (t + R.KELVIN_OFFSET) ** 3
    return d_e + d_h + d_br


@pytest.mark.parametrize("name,case", SETS)
def test_net_flux_rises_with_temperature_and_has_one_root(name, case):
    f, _t0 = case
    ts = np.linspace(-40.0, 90.0, 2601)
    j = np.array([R.net_flux(float(t), f) for t in ts])
    assert np.all(np.diff(j) > 0)
    for t in (-10.0, 5.0, 20.0, 45.0):
        assert R.flux_slope(t, f) == pytest.approx(_slope_analytic(t, f), rel=1e-7)
        assert _slope_analytic(t, f) > 0
    t_eq = R.equilibrium_temperature(f)
    assert abs(R.net_flux(t_eq, f)) < 1e-9
    assert R.net_flux(t_eq - 1e-6, f) < 0 < R.net_flux(t_eq + 1e-6, f)
    # a Newton step from the root does not move it
    assert R.net_flux(t_eq, f) / _slope_analytic(t_eq, f) == pytest.approx(0.0, abs=1e-11)


def test_equilibrium_orders_as_the_weather_does():
    eq = {n: R.equilibrium_temperature(f) for n, (f, _) in C.POND_SETS.items()}
    assert eq["cool-overcast"] < eq["shaded-reach"] < eq["warm-sunny"]
    assert all(0.0 < v < 35.0 for v in eq.values())
    # more sun, warmer equilibrium; more wind under dry air, cooler
    base = R.Forcing(20.0, 40.0, 2.0, 200.0)
    assert R.equilibrium_temperature(R.Forcing(20.0, 40.0, 2.0, 400.0)) > R.equilibrium_temperature(base)
    with pytest.raises(ValueError):
        R.equilibrium_temperature(base, lo=40.0, hi=90.0)


# ── approach to equilibrium (numerical reference) ───────────────────────────
@pytest.mark.parametrize("name,case", SETS)
def test_runge_kutta_march_agrees_with_independent_quadrature(name, case):
    f, t0 = case
    hours = (12, 48, 120, 240)
    series = R.pond_series([h * HOUR for h in hours], t0, C.POND_DEPTH, f, C.POND_DT)
    for h, temp in zip(hours, series):
        # t = rho c d * integral dT / J_net, by Gauss-Legendre, never stepping in time
        assert R.pond_time_to_reach(temp, t0, C.POND_DEPTH, f) == pytest.approx(h * HOUR, rel=1e-8)


@pytest.mark.parametrize("name,case", SETS)
def test_march_converges_at_fourth_order(name, case):
    f, t0 = case
    times = [h * HOUR for h in C.POND_HOURS]
    conv = R.pond_convergence(times, t0, C.POND_DEPTH, f, (7200.0, 3600.0, 1800.0))
    assert conv[0] < 1e-6
    for a, b in zip(conv, conv[1:]):
        assert 12.0 < a / b < 20.0                         # 2^4 = 16
    assert R.pond_convergence(times, t0, C.POND_DEPTH, f, (C.POND_DT,))[0] < 1e-10


@pytest.mark.parametrize("name,case", SETS)
def test_march_satisfies_the_equation_and_ends_at_equilibrium(name, case):
    f, t0 = case
    d = C.POND_DEPTH
    a, b, c = R.pond_series([100 * HOUR - 450, 100 * HOUR, 100 * HOUR + 450], t0, d, f, 450.0)
    assert (c - a) / 900.0 == pytest.approx(
        -R.net_flux(b, f) / (R.WATER_DENSITY * R.WATER_SPECIFIC_HEAT * d), rel=1e-5)
    t_eq, tau = R.equilibrium_temperature(f), R.pond_time_constant(d, f)
    n = 20 * int(tau / 3600.0)
    late = R.pond_series([n * 3600.0], t0, d, f, 3600.0)[0]
    assert late == pytest.approx(t_eq, abs=1e-6)
    # monotone approach, no overshoot
    s = R.pond_series([h * HOUR for h in C.POND_HOURS], t0, d, f, C.POND_DT)
    gaps = [abs(v - t_eq) for v in s]
    assert all(x > y for x, y in zip(gaps, gaps[1:]))
    assert all((v - t_eq) * (t0 - t_eq) > 0 for v in s)


@pytest.mark.parametrize("name,case", SETS)
def test_time_constant_is_the_late_e_folding_time(name, case):
    f, t0 = case
    d = C.POND_DEPTH
    tau, t_eq = R.pond_time_constant(d, f), R.equilibrium_temperature(f)
    assert tau == pytest.approx(
        R.WATER_DENSITY * R.WATER_SPECIFIC_HEAT * d / _slope_analytic(t_eq, f), rel=1e-7)
    assert 20 * HOUR < tau < 80 * HOUR
    t1 = 8 * round(tau / 3600.0) * 3600.0
    a, b = R.pond_series([t1, t1 + 36000.0], t0, d, f, 3600.0)
    assert (b - t_eq) / (a - t_eq) == pytest.approx(math.exp(-36000.0 / tau), rel=1e-3)
    # twice the depth, twice the time constant, same equilibrium
    assert R.pond_time_constant(2 * d, f) == pytest.approx(2 * tau, rel=1e-12)


def test_pond_table():
    t = C._pond()
    assert t.columns == ("forcing", "t_h", "t_water_c", "t_linearised_c",
                         "t_equilibrium_c", "time_constant_h")
    assert len(t.rows) == len(C.POND_SETS) * len(C.POND_HOURS)
    for name, (f, t0) in C.POND_SETS.items():
        rows = [r for r in t.rows if r[0] == name]
        assert rows[0][2] == t0 and rows[0][3] == t0
        assert {r[4] for r in rows} == {R.equilibrium_temperature(f)}
        # the true approach differs from the exponential, by well under a degree
        assert 0.05 < max(abs(r[2] - r[3]) for r in rows) < 1.0
    assert sum("halving" in h for h in t.header) == len(C.POND_SETS)
    assert "not a closed form" in t.header[-1]


# ── two-body relaxation ─────────────────────────────────────────────────────
@pytest.fixture(params=C.BED_VHYP)
def bed(request):
    return C._bed_args(request.param)


def test_bed_conductances_and_capacities_are_the_manuals():
    g_wb, g_bg = R.bed_conductances(0.25, 5.0e-6, 1.1e-6, 2.0)
    k = 1.1e-6 * 1670.0 * 1807.0
    assert g_wb == pytest.approx(k / 0.25 + 1000.0 * 4184.0 * 5.0e-6, rel=1e-15)
    assert g_bg == pytest.approx(k / 2.0, rel=1e-15)
    c_w, c_b = R.bed_capacities(0.25, 0.2)
    # a rectangular channel 1 m wide holding 0.5 m: V / (P L) = 0.5 / 2 = 0.25 m
    length, area, perimeter = 40.0, 0.5, 2.0
    assert c_w * perimeter * length == pytest.approx(1000.0 * 4184.0 * area * length)
    assert c_b * perimeter * length == pytest.approx(1670.0 * 1807.0 * perimeter * length * 0.2)


def test_two_body_eigenpairs(bed):
    a = np.array(R.two_body_matrix(*bed))
    slow, fast, v_slow, v_fast = R.two_body_eigen(*bed)
    assert fast < slow < 0.0
    assert sorted(np.linalg.eigvals(a).real) == pytest.approx([fast, slow], rel=1e-10)
    for lam, v in ((slow, v_slow), (fast, v_fast)):
        assert a @ np.array(v) == pytest.approx(lam * np.array(v), rel=1e-9, abs=1e-18)
    c_w, c_b, g_wb, g_bg = bed
    assert slow + fast == pytest.approx(-(g_wb / c_w + (g_wb + g_bg) / c_b), rel=1e-12)
    assert slow * fast == pytest.approx(g_wb * g_bg / (c_w * c_b), rel=1e-12)


def test_two_body_satisfies_its_equations(bed):
    c_w, c_b, g_wb, g_bg = bed
    tw0, tb0, tgr = C.BED_TW0, C.BED_TB0, C.BED_TGR
    assert R.two_body(0.0, tw0, tb0, tgr, *bed) == pytest.approx((tw0, tb0), rel=1e-14)
    for t in (600.0, 6 * HOUR, 2 * DAY, 15 * DAY):
        h = 1e-3 * max(t, 1000.0)
        (w1, b1), (w2, b2) = (R.two_body(t - h, tw0, tb0, tgr, *bed),
                              R.two_body(t + h, tw0, tb0, tgr, *bed))
        tw, tb = R.two_body(t, tw0, tb0, tgr, *bed)
        assert c_w * (w2 - w1) / (2 * h) == pytest.approx(g_wb * (tb - tw), rel=1e-5)
        assert c_b * (b2 - b1) / (2 * h) == pytest.approx(
            g_wb * (tw - tb) + g_bg * (tgr - tb), rel=1e-5, abs=1e-9)
    assert R.two_body(3000 * DAY, tw0, tb0, tgr, *bed) == pytest.approx((tgr, tgr), abs=1e-9)


def test_two_body_matches_numerical_integration(bed):
    c_w, c_b, g_wb, g_bg = bed
    tgr = C.BED_TGR

    def f(_t, y):
        return np.array([g_wb * (y[1] - y[0]) / c_w,
                         (g_wb * (y[0] - y[1]) + g_bg * (tgr - y[1])) / c_b])

    for t in (4 * HOUR, 3 * DAY):
        y = _rk4(f, np.array([C.BED_TW0, C.BED_TB0]), 0.0, t, 4000)
        assert R.two_body(t, C.BED_TW0, C.BED_TB0, tgr, *bed) == pytest.approx(tuple(y), rel=1e-10)
    # a different start, bed warmer than water and both off the ground value
    y = _rk4(f, np.array([9.0, 17.5]), 0.0, DAY, 4000)
    assert R.two_body(DAY, 9.0, 17.5, tgr, *bed) == pytest.approx(tuple(y), rel=1e-10)


def test_two_body_conserves_energy(bed):
    c_w, c_b, _g_wb, g_bg = bed
    tw0, tb0, tgr = C.BED_TW0, C.BED_TB0, C.BED_TGR
    for t in (HOUR, DAY, 10 * DAY, 30 * DAY):
        tw, tb = R.two_body(t, tw0, tb0, tgr, *bed)
        lost = c_w * (tw0 - tw) + c_b * (tb0 - tb)
        e_gr = R.two_body_heat_to_ground(t, tw0, tb0, tgr, *bed)
        assert e_gr == pytest.approx(lost, rel=1e-10)
        # the closed form of the integral against quadrature of G_bg (T_b - T_gr)
        ts = np.linspace(0.0, t, 20001)
        tbs = [R.two_body(float(s), tw0, tb0, tgr, *bed)[1] - tgr for s in ts]
        assert e_gr == pytest.approx(g_bg * _trapz(tbs, ts), rel=1e-6)
    # in the end all the excess heat has gone to the ground
    assert R.two_body_heat_to_ground(5000 * DAY, tw0, tb0, tgr, *bed) == pytest.approx(
        c_w * (tw0 - tgr) + c_b * (tb0 - tgr), rel=1e-9)
    assert R.two_body_heat_to_ground(0.0, tw0, tb0, tgr, *bed) == 0.0


def test_insulated_bed_shares_the_heat_and_keeps_it(bed):
    c_w, c_b, g_wb, _ = bed
    final, mu = R.two_body_insulated_limit(20.0, 12.0, c_w, c_b, g_wb)
    slow, fast, _, _ = R.two_body_eigen(c_w, c_b, g_wb, 0.0)
    assert slow == 0.0 and fast == pytest.approx(-mu, rel=1e-13)
    for t in (HOUR, DAY, 50 * DAY):
        tw, tb = R.two_body(t, 20.0, 12.0, 12.0, c_w, c_b, g_wb, 0.0)
        assert c_w * tw + c_b * tb == pytest.approx(c_w * 20.0 + c_b * 12.0, rel=1e-13)
        assert tw - tb == pytest.approx(8.0 * math.exp(-mu * t), rel=1e-9, abs=1e-12)
        assert R.two_body_heat_to_ground(t, 20.0, 12.0, 12.0, c_w, c_b, g_wb, 0.0) == 0.0
    assert R.two_body(50 * DAY, 20.0, 12.0, 12.0, c_w, c_b, g_wb, 0.0) == pytest.approx(
        (final, final), rel=1e-12)
    # a nearly insulated bed (deep ground far away) does not lose digits
    tiny = R.two_body(DAY, 20.0, 12.0, 12.0, c_w, c_b, g_wb, 1e-12)
    assert tiny == pytest.approx(R.two_body(DAY, 20.0, 12.0, 12.0, c_w, c_b, g_wb, 0.0), rel=1e-9)


def test_two_body_table():
    t = C._two_body()
    assert len(t.rows) == len(C.BED_VHYP) * len(C.BED_HOURS)
    for v in C.BED_VHYP:
        rows = [r for r in t.rows if r[0] == v]
        assert rows[0][1:] == (0.0, C.BED_TW0, C.BED_TB0, 0.0)
        assert [r[1] for r in rows] == sorted(r[1] for r in rows)
        assert all(a[2] > b[2] for a, b in zip(rows, rows[1:]))      # water cools throughout
        assert max(r[3] for r in rows) > C.BED_TB0 + 2.0             # the bed warms first
        assert all(a[4] < b[4] for a, b in zip(rows, rows[1:]))      # heat only leaves
    # hyporheic exchange couples the two bodies more tightly
    at = {r[0]: r for r in t.rows if r[1] == 6.0}
    assert at[5.0e-6][2] - at[5.0e-6][3] < at[0.0][2] - at[0.0][3]


# ── bed under a daily signal ────────────────────────────────────────────────
@pytest.mark.parametrize("y_bed,v_hyp", [(0.05, 0.0), (0.2, 0.0), (0.2, 5.0e-6), (0.5, 2.0e-5)])
def test_bed_daily_response_matches_numerical_integration(y_bed, v_hyp):
    _c_w, c_b, g_wb, g_bg = C._bed_args(v_hyp, y_bed)
    w, tm, dt, tgr, tb0 = R.OMEGA_DAY, C.DS_TM, C.DS_DT, C.BED_TGR, 9.0

    def f(t, y):
        return (g_wb * (tm + dt * math.sin(w * t) - y) + g_bg * (tgr - y)) / c_b

    r = R.bed_daily_response(g_wb, g_bg, c_b)
    # start-up included: the full solution against a Runge-Kutta march
    for t in (3 * HOUR, 1.3 * DAY):
        assert R.bed_daily_temperature(t, tm, dt, tgr, tb0, g_wb, g_bg, c_b) == pytest.approx(
            _rk4(f, tb0, 0.0, t, 6000), rel=1e-9)
    # periodic state: march 40 time constants, then project one day on sine and cosine
    spin = math.ceil(40 * r["time_constant_s"] / DAY) * DAY
    y = _rk4(f, tb0, 0.0, spin, 200 * int(spin / DAY))
    n = 2880
    ts = spin + np.arange(n + 1) * DAY / n
    ys = [y]
    for i in range(n):
        ys.append(_rk4(f, ys[-1], ts[i], ts[i + 1], 1))
    ys = np.array(ys)
    mean = _trapz(ys, ts) / DAY
    s = 2 * _trapz((ys - mean) * np.sin(w * ts), ts) / DAY
    c = 2 * _trapz((ys - mean) * np.cos(w * ts), ts) / DAY
    assert math.hypot(s, c) / dt == pytest.approx(r["amplitude_ratio"], rel=1e-6)
    assert math.atan2(-c, s) == pytest.approx(r["phase_rad"], abs=1e-6)
    assert mean == pytest.approx(R.bed_daily_mean(tm, tgr, g_wb, g_bg), rel=1e-9)
    # water-to-bed flux amplitude
    q = g_wb * (tm + dt * np.sin(w * ts) - ys)
    q = q - _trapz(q, ts) / DAY
    amp = math.hypot(2 * _trapz(q * np.sin(w * ts), ts) / DAY,
                     2 * _trapz(q * np.cos(w * ts), ts) / DAY)
    assert amp / dt == pytest.approx(r["flux_amplitude_per_degc"], rel=1e-6)


def test_bed_daily_limits():
    _c_w, c_b, g_wb, g_bg = C._bed_args(0.0)
    r = R.bed_daily_response(g_wb, g_bg, c_b)
    assert r["lag_s"] == pytest.approx(r["phase_rad"] / R.OMEGA_DAY)
    assert 0.0 < r["phase_rad"] < math.pi / 2 and 0.0 < r["amplitude_ratio"] < 1.0
    # a very slow cycle: the bed follows at the steady ratio with no lag
    slow = R.bed_daily_response(g_wb, g_bg, c_b, omega=1e-12)
    assert slow["amplitude_ratio"] == pytest.approx(g_wb / (g_wb + g_bg), rel=1e-9)
    assert slow["phase_rad"] == pytest.approx(0.0, abs=1e-6)
    # a very fast one: no response, a quarter-period lag
    fast = R.bed_daily_response(g_wb, g_bg, c_b, omega=1e3)
    assert fast["amplitude_ratio"] < 1e-7
    assert fast["phase_rad"] == pytest.approx(math.pi / 2, abs=1e-6)
    # no deep-ground loss: the mean is the water's, and flux amplitude = omega C_b a
    r0 = R.bed_daily_response(g_wb, 0.0, c_b)
    assert R.bed_daily_mean(18.0, 12.0, g_wb, 0.0) == 18.0
    assert r0["flux_amplitude_per_degc"] == pytest.approx(
        R.OMEGA_DAY * c_b * r0["amplitude_ratio"], rel=1e-12)


def test_bed_daily_table():
    t = C._bed_daily()
    assert len(t.rows) == len(C.DS_YBED) * len(C.DS_VHYP)
    by = {(r[0], r[1]): r for r in t.rows}
    for y in C.DS_YBED:
        ratios = [by[(y, v)][5] for v in C.DS_VHYP]
        lags = [by[(y, v)][6] for v in C.DS_VHYP]
        assert ratios == sorted(ratios) and lags == sorted(lags, reverse=True)
    for v in C.DS_VHYP:                      # a thicker bed swings less and later
        ratios = [by[(y, v)][5] for y in C.DS_YBED]
        lags = [by[(y, v)][6] for y in C.DS_YBED]
        assert ratios == sorted(ratios, reverse=True) and lags == sorted(lags)
    assert all(0.0 < r[6] < 6.0 for r in t.rows)                 # under a quarter period
    assert all(C.BED_TGR < r[7] < C.DS_TM for r in t.rows)


# ── ground column ───────────────────────────────────────────────────────────
@pytest.mark.parametrize("alpha", C.GC_ALPHA)
def test_ground_wave_satisfies_the_heat_equation_and_its_boundary(alpha):
    T = lambda z, t: R.ground_wave(z, t, C.GC_TM, C.GC_DT, alpha)
    d = R.damping_depth(alpha)
    for z in (0.02, 0.1, 0.35):
        for t in (0.1 * DAY, 0.55 * DAY, 2.8 * DAY):
            dz, dt = 1e-3 * d, 5.0
            t_t = (T(z, t + dt) - T(z, t - dt)) / (2 * dt)
            t_zz = (T(z + dz, t) - 2 * T(z, t) + T(z - dz, t)) / dz ** 2
            assert t_t == pytest.approx(alpha * t_zz, rel=1e-4, abs=1e-12)
    for t in (0.0, 0.2 * DAY, 0.7 * DAY):
        assert T(0.0, t) == pytest.approx(C.GC_TM + C.GC_DT * math.sin(R.OMEGA_DAY * t), abs=1e-13)
        assert T(40 * d, t) == pytest.approx(C.GC_TM, abs=1e-12)        # bounded at depth
        assert T(0.1, t + DAY) == pytest.approx(T(0.1, t), abs=1e-11)   # periodic


def test_ground_wave_amplitude_lag_and_damping_depth():
    alpha = 1.0e-6
    d = R.damping_depth(alpha)
    assert d == pytest.approx(math.sqrt(alpha * DAY / math.pi), rel=1e-14)   # sqrt(alpha P / pi)
    assert d == pytest.approx(0.1658, abs=5e-5)
    assert R.ground_amplitude_ratio(d, alpha) == pytest.approx(math.exp(-1.0))
    assert R.ground_lag(math.pi * d, alpha) == pytest.approx(DAY / 2)        # half a period
    # read amplitude and time of maximum off the wave itself
    for z in (0.05, 0.2, 0.4):
        ts = np.linspace(0.0, DAY, 86401)
        temps = np.array([R.ground_wave(z, float(t), 0.0, 1.0, alpha) for t in ts])
        assert temps.max() == pytest.approx(R.ground_amplitude_ratio(z, alpha), rel=1e-8)
        t_peak = ts[temps.argmax()]
        assert (t_peak - DAY / 4) % DAY == pytest.approx(R.ground_lag(z, alpha) % DAY, abs=1.0)
    # doubling the diffusivity deepens the wave by sqrt(2)
    assert R.damping_depth(2 * alpha) == pytest.approx(math.sqrt(2) * d)
    # an annual wave reaches sqrt(365) times deeper
    assert R.damping_depth(alpha, R.OMEGA_DAY / 365) == pytest.approx(math.sqrt(365) * d)


def test_ground_surface_flux_is_the_gradient_and_the_storage_rate():
    alpha, k, dt_amp = 6.0e-7, 1.5, C.GC_DT
    d = R.damping_depth(alpha)
    for t in (0.05 * DAY, 0.4 * DAY, 0.9 * DAY):
        h = 1e-5
        grad = (-3 * R.ground_wave(0.0, t, 0.0, dt_amp, alpha)
                + 4 * R.ground_wave(h, t, 0.0, dt_amp, alpha)
                - R.ground_wave(2 * h, t, 0.0, dt_amp, alpha)) / (2 * h)
        q = R.ground_surface_flux(t, dt_amp, k, alpha)
        assert -k * grad == pytest.approx(q, rel=1e-6, abs=1e-9)
        # the flux through the surface is the rate of change of the heat stored below
        zs = np.linspace(0.0, 40 * d, 40001)
        rate = [(R.ground_wave(float(z), t + 1.0, 0.0, dt_amp, alpha)
                 - R.ground_wave(float(z), t - 1.0, 0.0, dt_amp, alpha)) / 2.0 for z in zs]
        assert (k / alpha) * _trapz(rate, zs) == pytest.approx(q, rel=1e-5, abs=1e-8)
    # the flux peaks an eighth of a period before the surface temperature
    ts = np.linspace(0.0, DAY, 86401)
    qs = [R.ground_surface_flux(float(t), dt_amp, k, alpha) for t in ts]
    assert ts[int(np.argmax(qs))] == pytest.approx(DAY / 8, abs=1.0)
    assert max(qs) == pytest.approx(math.sqrt(2) * k * dt_amp / d, rel=1e-9)


def test_ground_table():
    t = C._ground()
    assert len(t.rows) == len(C.GC_ALPHA) * len(C.GC_DEPTHS)
    for r in t.rows:
        alpha, z, d, ratio, lag_h = r[:5]
        assert ratio == pytest.approx(math.exp(-z / d)) and lag_h == pytest.approx(z / d / R.OMEGA_DAY / HOUR)
        t00, t06, t12, t18 = r[5:]
        assert t00 + t12 == pytest.approx(2 * C.GC_TM) and t06 + t18 == pytest.approx(2 * C.GC_TM)
        assert math.hypot(t00 - C.GC_TM, t06 - C.GC_TM) == pytest.approx(C.GC_DT * ratio)
    surface = [r for r in t.rows if r[1] == 0.0]
    assert all(r[5:] == (15.0, 20.0, pytest.approx(15.0), 10.0) for r in surface)
    # the case's claim: at 1 m the wave is below 0.3 % at the largest diffusivity
    assert max(r[3] for r in t.rows if r[1] == 1.0) < 0.003


# ── registry and committed files ────────────────────────────────────────────
def test_committed_case_folders_match_the_registry():
    assert C.gen_refs(check=True) == []


def test_case_list_and_solver_columns():
    assert [c.id for c in C.CASES] == [
        "pond-equilibrium-temperature", "bed-two-body-relaxation", "bed-daily-signal",
        "ground-column-daily-signal", "stream-temperature-dataset"]
    assert {c.domain for c in C.CASES} == {C.DOMAIN}
    by = {c.id: c for c in C.CASES}
    for cid in ("pond-equilibrium-temperature", "bed-two-body-relaxation", "bed-daily-signal"):
        assert by[cid].solvers == ("LEGACY", "EULERIAN_ARD", "LAGRANGIAN")
        text = (C.CASES_DIR / cid / "definition.md").read_text(encoding="utf-8")
        assert "`QUALITY_SOLVER`" in text and "transitions suite" not in text
        assert "source must be checked" in " ".join(text.split())
    # the ground column is for the mesh aquifer, which has no such option, and is experimental
    assert by["ground-column-daily-signal"].solvers == ()
    text = (C.CASES_DIR / "ground-column-daily-signal" / "definition.md").read_text(encoding="utf-8")
    assert "experimental" in text and "record not confirmed" in " ".join(text.split())


def test_every_formula_names_its_origin():
    for c in C.CASES:
        for f in c.formulas:
            o = f.origin.lower()
            assert any(w in o for w in ("derived here", "engine manual", "read off",
                                        "classical result")), (c.id, f.name)
        if c.status == refkit.STATUS_REFERENCE:
            assert "no engine evidence" in c.tolerance["basis"], c.id


def test_planned_dataset_case_names_candidates_and_selects_none():
    planned = [c for c in C.CASES if c.status == refkit.STATUS_PLANNED]
    assert [c.id for c in planned] == ["stream-temperature-dataset"]
    case = planned[0]
    assert case.table is None and not case.parameters and not case.formulas
    assert "none selected yet" in case.planned["dataset"]
    assert "candidates" in case.planned["dataset"]
    assert not any("10." in str(v) for v in case.planned.values())       # no DOI
    assert "No open dataset has been selected" in case.statement
    assert "neither was downloaded" in case.statement
    # a source is either a candidate, said to be unselected and unread, or
    # lineage of the formulation, said not to be a data source
    for key, role in case.sources:
        kind = refkit.literature.REFS[key]["kind"]
        if role.startswith("candidate dataset"):
            assert "not yet selected" in role or "not downloaded" in role, key
        else:
            assert kind != "dataset" and "not a data source" in role, key
    folder = C.CASES_DIR / case.id
    assert sorted(p.name for p in folder.iterdir()) == ["definition.md", "provenance.yaml"]
