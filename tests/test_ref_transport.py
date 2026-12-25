"""Closed-form references of the transport suite, Eulerian cases (no engine).

Each formula is checked against the equation it claims to solve, a limiting
case, a conservation statement or a second, independent evaluation.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from suites.analytical.transport import cases as C, references as R  # noqa: E402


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


# ── completely mixed reactor ────────────────────────────────────────────────
@pytest.mark.parametrize("k", [0.0, C.CS_K])
def test_cstr_matches_numerical_integration_of_the_balance(k):
    cin, tp, tau = C.CS_CIN, C.CS_TP, C.CS_TAU
    f_on = lambda t, c: (cin - c) / tau - k * c
    f_off = lambda t, c: -c / tau - k * c
    c_mid = _rk4(f_on, 0.0, 0.0, 0.5 * tp, 2000)
    c_end = _rk4(f_on, 0.0, 0.0, tp, 4000)
    c_late = _rk4(f_off, c_end, tp, 2 * tp, 4000)
    assert R.cstr_square_pulse(0.5 * tp, cin, tp, tau, k) == pytest.approx(c_mid, rel=1e-10)
    assert R.cstr_square_pulse(tp, cin, tp, tau, k) == pytest.approx(c_end, rel=1e-10)
    assert R.cstr_square_pulse(2 * tp, cin, tp, tau, k) == pytest.approx(c_late, rel=1e-10)


def test_cstr_bounds_continuity_and_mass():
    cin, tp, tau = C.CS_CIN, C.CS_TP, C.CS_TAU
    ts = np.linspace(0.0, 30 * tau, 300001)
    c = np.array([R.cstr_square_pulse(float(t), cin, tp, tau) for t in ts])
    assert c.max() < cin and c.min() >= 0.0
    assert c.max() == pytest.approx(cin * (1 - math.exp(-tp / tau)), rel=1e-9)
    # continuity at the end of the pulse
    assert R.cstr_square_pulse(tp + 1e-9, cin, tp, tau) == pytest.approx(
        R.cstr_square_pulse(tp, cin, tp, tau), rel=1e-9)
    # conservative: everything that came in leaves; integral of C dt = cin * tp
    assert _trapz(c, ts) == pytest.approx(cin * tp, rel=1e-6)
    # with decay the steady level is cin / (1 + k tau)
    assert R.cstr_square_pulse(50 * tau, cin, 1e9, tau, C.CS_K) == pytest.approx(
        cin / (1 + C.CS_K * tau), rel=1e-12)


# ── tanks in series ─────────────────────────────────────────────────────────
@pytest.mark.parametrize("n", [1, 2, 5, 20])
def test_tanks_rtd_moments(n):
    tau = C.TS_TAU
    ts = np.linspace(0.0, 25 * tau, 500001)
    e = np.array([R.tanks_rtd(float(t), n, tau) for t in ts])
    assert _trapz(e, ts) == pytest.approx(1.0, rel=1e-6)
    mean = _trapz(e * ts, ts)
    assert mean == pytest.approx(tau, rel=1e-6)
    assert _trapz(e * (ts - mean) ** 2, ts) == pytest.approx(tau * tau / n, rel=1e-5)


@pytest.mark.parametrize("n", [1, 3, 5])
def test_tanks_step_response_matches_the_cascade_of_reactor_equations(n):
    tau = C.TS_TAU
    a = n / tau

    def f(t, c):
        up = np.concatenate(([1.0], c[:-1]))
        return a * (up - c)

    for t_end in (0.4 * tau, tau, 2.5 * tau):
        c = _rk4(f, np.zeros(n), 0.0, t_end, 4000)
        assert R.tanks_step_response(t_end, n, tau) == pytest.approx(c[-1], rel=1e-9)


def test_tanks_step_response_is_the_integral_of_the_density():
    n, tau = 5, C.TS_TAU
    for t in (500.0, 2000.0, 5000.0):
        ts = np.linspace(0.0, t, 200001)
        e = [R.tanks_rtd(float(x), n, tau) for x in ts]
        assert R.tanks_step_response(t, n, tau) == pytest.approx(_trapz(e, ts), rel=1e-8)
    # both branches of the series agree where they meet
    assert R._erlang_cdf(5, 6.0 - 1e-12) == pytest.approx(R._erlang_cdf(5, 6.0 + 1e-12), rel=1e-10)
    assert R._erlang_cdf(3, 1e-3) == pytest.approx(1e-9 / 6 * (1 - 0.75e-3), rel=1e-5)


def test_single_tank_is_the_mixed_reactor_and_many_tanks_approach_plug_flow():
    tau, tp = C.CS_TAU, C.CS_TP
    for t in (1000.0, 9000.0, 15000.0):
        assert R.tanks_pulse_response(t, 1, tau, tp) == pytest.approx(
            R.cstr_square_pulse(t, 1.0, tp, tau), rel=1e-12)
    # n large: the step arrives sharply at t = tau
    assert R.tanks_step_response(0.8 * tau, 2000, tau) < 1e-6
    assert R.tanks_step_response(1.2 * tau, 2000, tau) > 1 - 1e-6


def test_decay_in_series_tends_to_plug_flow():
    tau, k = C.PF_TAU, C.PF_K
    plug = math.exp(-k * tau)
    assert R.plug_flow_decay(C.PF_L, 1.0, k, C.PF_V) == pytest.approx(plug, rel=1e-14)
    errs = [R.tanks_decay_steady(n, tau, k) - plug for n in (1, 10, 100, 1000, 100000)]
    assert all(a > b > 0 for a, b in zip(errs, errs[1:]))
    assert errs[-1] < 1e-5
    # one reactor: 1 / (1 + k tau), the steady mixed-reactor level
    assert R.tanks_decay_steady(1, tau, k) == pytest.approx(
        R.cstr_square_pulse(1e9, 1.0, 1e12, tau, k), rel=1e-12)
    rows = C._plug().rows
    assert rows[-1][2] == pytest.approx(100 * R.tanks_decay_steady(C.PF_N, tau, k), rel=1e-12)


# ── pure advection ──────────────────────────────────────────────────────────
def test_square_pulse_translates_and_conserves_mass_and_shape():
    rows = C._square().rows
    x = np.array([r[0] for r in rows])
    width = C.SQ_HI - C.SQ_LO
    for j, t in enumerate(C.SQ_TIMES, start=1):
        c = np.array([r[j] for r in rows])
        mass = c.sum() * C.SQ_DX
        assert mass == pytest.approx(C.SQ_C0 * width, rel=1e-13)
        centroid = (c * x).sum() / c.sum()
        assert centroid == pytest.approx(0.5 * (C.SQ_LO + C.SQ_HI) + C.SQ_V * t, rel=1e-13)
        assert set(np.unique(c)) == {0.0, C.SQ_C0}        # edges on cell faces
    # a cell cut by the pulse edge holds the covered fraction
    assert R.square_pulse_cell_mean(95.0, 105.0, 0.0, 0.5, 100.0, 300.0, 100.0) == 50.0
    assert R.square_pulse_advected(350.0, 200.0, 0.5, 100.0, 300.0, 7.0) == 7.0
    assert R.square_pulse_advected(450.0, 200.0, 0.5, 100.0, 300.0, 7.0) == 0.0


# ── advection-dispersion ────────────────────────────────────────────────────
@pytest.mark.parametrize("lam", [0.0, C.FP_LAM])
def test_ogata_banks_satisfies_the_equation_and_boundaries(lam):
    v, d = C.AD_V, C.AD_D
    c = lambda x, t: R.ogata_banks(x, t, v, d, lam)
    for x in (100.0, 400.0, 900.0):
        for t in (600.0, 1800.0):
            dx, dt = 0.05, 0.05
            c_t = (c(x, t + dt) - c(x, t - dt)) / (2 * dt)
            c_x = (c(x + dx, t) - c(x - dx, t)) / (2 * dx)
            c_xx = (c(x + dx, t) - 2 * c(x, t) + c(x - dx, t)) / dx ** 2
            lhs, rhs = c_t + v * c_x, d * c_xx - lam * c(x, t)
            assert lhs == pytest.approx(rhs, rel=2e-4, abs=1e-12)
    assert c(0.0, 500.0) == 1.0
    assert c(1e-9, 500.0) == pytest.approx(1.0, rel=1e-8)
    assert c(300.0, 0.0) == 0.0
    assert c(1e5, 500.0) == 0.0


def test_ogata_banks_limits():
    v, d = C.AD_V, C.AD_D
    # long after the front has passed: conservative -> 1, decaying -> steady profile
    assert R.ogata_banks(200.0, 1e6, v, d) == pytest.approx(1.0, rel=1e-12)
    lam = C.FP_LAM
    u = math.sqrt(v * v + 4 * lam * d)
    assert R.ogata_banks(200.0, 1e6, v, d, lam) == pytest.approx(
        math.exp((v - u) * 200.0 / (2 * d)), rel=1e-12)
    # far downstream of a sharp front the second term is negligible: half at x = v t
    assert R.ogata_banks(v * 4000.0, 4000.0, v, 1e-4) == pytest.approx(0.5, abs=1e-3)
    # no overflow where exp(v x / D) alone would overflow
    assert 0.0 <= R.ogata_banks(5000.0, 9000.0, 1.0, 0.01) <= 1.0
    assert R.ogata_banks(5000.0, 5000.0, 1.0, 0.01) == pytest.approx(0.5, abs=1e-2)


def test_log_erfc_is_continuous_across_the_switch():
    assert R._log_erfc(25.0 - 1e-9) == pytest.approx(R._log_erfc(25.0 + 1e-9), rel=1e-9)
    assert R._log_erfc(3.0) == pytest.approx(math.log(math.erfc(3.0)), rel=1e-15)


def _injected_mass(t, v, d):
    """Mass per unit area and unit C0 in the column under continuous injection.

    Time integral of the inlet flux v C - D dC/dx at x = 0, where for the
    Ogata-Banks profile  -D dC/dx = D exp(-b^2) / sqrt(pi D t) - (v / 2) erfc(b),
    b = v sqrt(t) / (2 sqrt(D)). The first part integrates in closed form to
    (2 D / v) erf(b); the second is done by quadrature.
    """
    if t <= 0.0:
        return 0.0
    ts = np.linspace(0.0, t, 400001)
    erfc = np.array([math.erfc(v * math.sqrt(float(s)) / (2 * math.sqrt(d))) for s in ts])
    return (v * t - 0.5 * v * _trapz(erfc, ts)
            + 2 * d / v * math.erf(v * math.sqrt(t) / (2 * math.sqrt(d))))


def test_finite_pulse_mass_and_superposition():
    v, d, tp = C.AD_V, C.AD_D, C.FP_TP
    # before the pulse ends it is the continuous injection
    assert R.finite_pulse(150.0, 400.0, v, d, tp) == R.ogata_banks(150.0, 400.0, v, d)
    # conservative: the mass in the channel equals what crossed the inlet
    xs = np.linspace(0.0, 6000.0, 600001)
    for t in (300.0, 1200.0, 2400.0):
        mass = _trapz([R.finite_pulse(float(x), t, v, d, tp) for x in xs], xs)
        entered = _injected_mass(t, v, d) - _injected_mass(t - tp, v, d)
        assert mass == pytest.approx(entered, rel=1e-5)
    # long after the pulse the net dispersive exchange at the inlet cancels,
    # leaving the advected mass v * t_pulse
    late = _trapz([R.finite_pulse(float(x), 2400.0, v, d, tp) for x in xs], xs)
    assert late == pytest.approx(v * tp, rel=1e-5)
    # decay lowers the pulse everywhere
    for x in (200.0, 600.0, 1000.0):
        assert (R.finite_pulse(x, 1200.0, v, d, tp, C.FP_LAM)
                < R.finite_pulse(x, 1200.0, v, d, tp))


def test_finite_pulse_peak_travels_near_the_flow_velocity():
    v, d, tp = C.AD_V, C.AD_D, C.FP_TP
    xs = np.linspace(0.0, 3000.0, 30001)
    t = 2400.0
    c = np.array([R.finite_pulse(float(x), t, v, d, tp) for x in xs])
    assert abs(xs[c.argmax()] - v * (t - tp / 2)) < 30.0
    assert 0.0 < c.max() < 1.0


# ── two dimensions ──────────────────────────────────────────────────────────
PS = (C.PS_M, C.PS_H, C.PS_U, C.PS_DL, C.PS_DT)


def test_point_source_satisfies_the_equation():
    c = lambda x, y, t: R.point_source_2d(x, y, t, *PS)
    for (x, y, t) in ((110.0, 3.0, 200.0), (280.0, -8.0, 600.0), (330.0, 12.0, 600.0)):
        h, dt = 0.02, 0.02
        c_t = (c(x, y, t + dt) - c(x, y, t - dt)) / (2 * dt)
        c_x = (c(x + h, y, t) - c(x - h, y, t)) / (2 * h)
        c_xx = (c(x + h, y, t) - 2 * c(x, y, t) + c(x - h, y, t)) / h ** 2
        c_yy = (c(x, y + h, t) - 2 * c(x, y, t) + c(x, y - h, t)) / h ** 2
        assert c_t + C.PS_U * c_x == pytest.approx(C.PS_DL * c_xx + C.PS_DT * c_yy, rel=1e-4)


@pytest.mark.parametrize("t", C.PS_TIMES)
def test_point_source_mass_and_variances(t):
    xs = np.linspace(C.PS_U * t - 400.0, C.PS_U * t + 400.0, 1601)
    ys = np.linspace(-130.0, 130.0, 1041)
    field = np.array([[R.point_source_2d(float(x), float(y), t, *PS) for y in ys] for x in xs])
    along = np.array([_trapz(row, ys) for row in field])              # integrate over y
    mass = C.PS_H * _trapz(along, xs)
    assert mass == pytest.approx(C.PS_M, rel=1e-8)
    mean_x = _trapz(along * xs, xs) / _trapz(along, xs)
    assert mean_x == pytest.approx(C.PS_U * t, rel=1e-9)
    var_x = _trapz(along * (xs - mean_x) ** 2, xs) / _trapz(along, xs)
    assert var_x == pytest.approx(2 * C.PS_DL * t, rel=1e-7)
    across = np.array([_trapz(field[:, j], xs) for j in range(len(ys))])
    var_y = _trapz(across * ys ** 2, ys) / _trapz(across, ys)
    assert var_y == pytest.approx(2 * C.PS_DT * t, rel=1e-7)


def test_rotating_hill_satisfies_the_equation_and_returns():
    w, s0, d = C.RH_OMEGA, C.RH_SIGMA, C.RH_D
    c = lambda x, y, t: R.rotating_hill(x, y, t, w, s0, d, C.RH_X0, C.RH_Y0)
    for (x, y, t) in ((40.0, 12.0, 100.0), (5.0, 45.0, 900.0), (-38.0, 20.0, 1500.0)):
        h, dt = 0.01, 0.01
        c_t = (c(x, y, t + dt) - c(x, y, t - dt)) / (2 * dt)
        c_x = (c(x + h, y, t) - c(x - h, y, t)) / (2 * h)
        c_y = (c(x, y + h, t) - c(x, y - h, t)) / (2 * h)
        lap = (c(x + h, y, t) + c(x - h, y, t) + c(x, y + h, t) + c(x, y - h, t)
               - 4 * c(x, y, t)) / h ** 2
        lhs = c_t - w * y * c_x + w * x * c_y
        assert lhs == pytest.approx(d * lap, rel=1e-3, abs=1e-9)
    # without diffusion the field after one period is the initial field
    for (x, y) in ((50.0, 0.0), (42.0, 7.0), (60.0, -11.0)):
        assert R.rotating_hill(x, y, C.RH_PERIOD, w, s0, 0.0, 50.0, 0.0) == pytest.approx(
            R.rotating_hill(x, y, 0.0, w, s0, 0.0, 50.0, 0.0), rel=1e-12)
    # quarter turn anticlockwise
    assert R.rotated_point(50.0, 0.0, C.RH_PERIOD / 4, w) == pytest.approx((0.0, 50.0), abs=1e-12)


def test_rotating_hill_mass_is_conserved_under_diffusion():
    # peak * 2 pi sigma^2 is the integral of the Gaussian
    for row in C._hill().rows:
        _, _, _, peak0, sig0, peak, sig = row
        assert peak * sig ** 2 == pytest.approx(peak0 * sig0 ** 2, rel=1e-13)


# ── registry and committed files ────────────────────────────────────────────
def test_committed_case_folders_match_the_registry():
    assert C.gen_refs(check=True) == []


def test_case_counts_by_domain():
    eul = [c for c in C.CASES if c.domain == C.EULERIAN]
    lag = [c for c in C.CASES if c.domain == C.LAGRANGIAN]
    assert len(eul) == 8 and len(lag) == 4
