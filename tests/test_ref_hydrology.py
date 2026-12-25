"""Closed-form references of the hydrology suite (no engine).

Each formula is checked against numerical integration of its governing
equation, a limiting case or a conservation statement.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from suites.analytical.hydrology import cases as C, references as R  # noqa: E402

M = R.M_MANNING


def _trapz(y, x):
    y, x = np.asarray(y, float), np.asarray(x, float)
    return float(np.sum(0.5 * (y[1:] + y[:-1]) * np.diff(x)))


def _rk4_scalar(f, y, t_end, n):
    dt = t_end / n
    for _ in range(n):
        k1 = f(y)
        k2 = f(y + dt / 2 * k1)
        k3 = f(y + dt / 2 * k2)
        k4 = f(y + dt * k3)
        y += dt / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
    return y


# ── kinematic plane ─────────────────────────────────────────────────────────
PL = (C.KP_L, C.KP_I, C.KP_ALPHA)


def test_plane_rising_limb_meets_equilibrium_at_te():
    te = R.plane_time_to_equilibrium(*PL)
    assert C.KP_ALPHA * (C.KP_I * te) ** M == pytest.approx(C.KP_I * C.KP_L, rel=1e-13)
    assert R.plane_outflow_rising(te * (1 - 1e-12), *PL) == pytest.approx(C.KP_I * C.KP_L, rel=1e-10)
    assert R.plane_outflow_rising(2 * te, *PL) == C.KP_I * C.KP_L
    # the characteristic from the top: x = alpha i^(m-1) t^m reaches L at te
    assert C.KP_ALPHA * C.KP_I ** (M - 1) * te ** M == pytest.approx(C.KP_L, rel=1e-13)


@pytest.mark.parametrize("frac", [0.2, 0.6, 1.0, 1.5])
def test_plane_water_balance_during_rain(frac):
    te = R.plane_time_to_equilibrium(*PL)
    t = frac * te
    xs = np.linspace(0.0, C.KP_L, 200001)
    stored = _trapz([R.plane_depth(float(x), t, C.KP_I, C.KP_ALPHA) for x in xs], xs)
    out = R.plane_outflow_volume_rising(t, *PL)
    assert stored + out == pytest.approx(C.KP_I * C.KP_L * t, rel=1e-8)
    if frac >= 1.0:
        assert stored == pytest.approx(R.plane_equilibrium_storage(*PL), rel=1e-8)


def test_plane_recession_satisfies_its_equation_and_drains_the_storage():
    i, a, L = C.KP_I, C.KP_ALPHA, C.KP_L
    for tau in (10.0, 100.0, 600.0, 5000.0):
        q = R.plane_outflow_recession(tau, L, i, a)
        assert q / i + M * a ** (1 / M) * q ** ((M - 1) / M) * tau == pytest.approx(L, rel=1e-12)
    assert R.plane_outflow_recession(0.0, L, i, a) == i * L
    assert R.plane_outflow_recession(1e-6, L, i, a) == pytest.approx(i * L, rel=1e-6)
    # integral of q over the recession = integral of tau(q) dq, with q = w^2.5
    q0 = i * L
    w = np.linspace(0.0, q0 ** 0.4, 200001)
    q = w ** 2.5
    tau_w = (L - q / i) / (M * a ** (1 / M)) * 2.5 * np.sqrt(w)      # tau(q) dq/dw
    assert _trapz(tau_w, w) == pytest.approx(R.plane_equilibrium_storage(L, i, a), rel=1e-6)


def _upwind_worst_error(nx, dt):
    """Largest outflow error, over the tabulated times, of a first-order
    upwind solution of dh/dt + d(alpha h^m)/dx = i, as a share of i L."""
    i, a, L = C.KP_I, C.KP_ALPHA, C.KP_L
    dx = L / nx
    h = np.zeros(nx)
    worst = 0.0
    rows = {r[0]: r[2] for r in C._plane().rows}
    for k in range(1, int(1800.0 / dt) + 1):
        raining = (k - 1) * dt < C.KP_TR
        q = a * h ** M
        h = h - dt / dx * (q - np.concatenate(([0.0], q[:-1]))) + (i * dt if raining else 0.0)
        t = k * dt
        if t in rows:
            worst = max(worst, abs(a * h[-1] ** M - rows[t]) / (i * L))
    return worst


def test_plane_hydrograph_matches_an_upwind_solution_of_the_kinematic_wave():
    coarse = _upwind_worst_error(200, 0.5)
    fine = _upwind_worst_error(800, 0.125)
    assert fine < 0.01                      # converges to the closed form ...
    assert fine < 0.6 * coarse              # ... at about first order


def test_plane_scaling_with_rain_and_length():
    te = R.plane_time_to_equilibrium(100.0, 1e-5, 5.0)
    assert R.plane_time_to_equilibrium(100.0, 2e-5, 5.0) == pytest.approx(te * 2 ** (-0.4), rel=1e-13)
    assert R.plane_time_to_equilibrium(200.0, 1e-5, 5.0) == pytest.approx(te * 2 ** 0.6, rel=1e-13)
    assert R.plane_alpha(0.01, 0.02) == pytest.approx(5.0)


# ── nonlinear reservoir ─────────────────────────────────────────────────────
@pytest.mark.parametrize("frac", [0.1, 0.5, 0.9, 0.99])
def test_reservoir_series_matches_integration(frac):
    i, a = C.NR_I, C.NR_A
    y_target = frac * C.NR_YE
    t = R.reservoir_time_to_depth(y_target, i, a)
    y = _rk4_scalar(lambda v: i - a * max(v, 0.0) ** M, 0.0, t, 20000)
    assert y == pytest.approx(y_target, rel=1e-9)


def test_reservoir_limits():
    i, a = C.NR_I, C.NR_A
    # far below equilibrium runoff is negligible: t -> y / i
    y = 1e-4 * C.NR_YE
    assert R.reservoir_time_to_depth(y, i, a) == pytest.approx(y / i, rel=1e-6)
    assert R.reservoir_time_to_depth(0.0, i, a) == 0.0
    assert a * R.reservoir_equilibrium_depth(i, a) ** M == pytest.approx(i, rel=1e-13)
    with pytest.raises(ValueError):
        R.reservoir_time_to_depth(C.NR_YE, i, a)
    # SI coefficient
    assert R.reservoir_coefficient(100.0, 10000.0, 0.01, 0.015) == pytest.approx(
        100.0 * 0.1 / (10000.0 * 0.015))


def test_reservoir_table_is_monotonic_and_bounded_by_rainfall():
    rows = C._reservoir().rows
    ts = [r[0] for r in rows]
    assert ts == sorted(ts)
    assert rows[1][0] == pytest.approx(C.NR_DS / C.NR_I) and rows[1][2] == 0.0
    assert all(r[2] < C.NR_I / C.MM_H for r in rows)
    for t, depth, q_mm_h, q in rows:
        assert q == pytest.approx(q_mm_h * C.MM_H * C.NR_AREA, rel=1e-12)
        # depth on the surface never exceeds the rain that has fallen
        assert depth <= C.NR_I * t + 1e-15


# ── Green-Ampt with ponding ─────────────────────────────────────────────────
GA = (C.GA_I, C.GA_KS, C.GA_PSI, C.GA_DTH)


def test_ponding_is_where_capacity_equals_the_rain_rate():
    tp, fp = R.mein_larson_ponding(*GA)
    capacity = C.GA_KS * (1 + C.GA_PSI * C.GA_DTH / fp)
    assert capacity == pytest.approx(C.GA_I, rel=1e-13)
    assert tp == pytest.approx(fp / C.GA_I)
    assert (tp, fp * 1000) == pytest.approx((1980.0, 16.5), rel=1e-12)
    assert R.mein_larson_ponding(C.GA_KS, C.GA_KS, C.GA_PSI, C.GA_DTH) is None
    assert R.green_ampt_cumulative(5000.0, 0.5 * C.GA_KS, C.GA_KS, C.GA_PSI, C.GA_DTH) == \
        pytest.approx(0.5 * C.GA_KS * 5000.0)


@pytest.mark.parametrize("t", [900.0, 1980.0, 2400.0, 4800.0, 7200.0])
def test_green_ampt_matches_integration_of_the_rate_equation(t):
    i, ks, psi, dth = GA
    c = psi * dth
    rate = lambda f: min(i, ks * (1 + c / f)) if f > 0 else i
    f_num = _rk4_scalar(rate, 0.0, t, 40000)
    assert R.green_ampt_cumulative(t, *GA) == pytest.approx(f_num, rel=1e-7)


def test_green_ampt_time_and_cumulative_are_inverse_and_continuous_at_ponding():
    tp, fp = R.mein_larson_ponding(*GA)
    for f in (0.5 * fp, fp, 1.5 * fp, 3 * fp):
        t = R.green_ampt_time(f, *GA)
        assert R.green_ampt_cumulative(t, *GA) == pytest.approx(f, rel=1e-10)
    assert R.green_ampt_time(fp * (1 + 1e-9), *GA) == pytest.approx(tp, rel=1e-8)
    assert R.green_ampt_rate(fp, *GA) == pytest.approx(C.GA_I, rel=1e-12)
    assert R.green_ampt_rate(0.0, *GA) == C.GA_I
    assert R.green_ampt_rate(1e9, *GA) == pytest.approx(C.GA_KS, rel=1e-6)


def test_green_ampt_reduces_to_the_ponded_form_for_intense_rain():
    # the form tabulated by the manufactured case grnampt-saturated-trajectory
    ks, psi, dth = C.GA_KS, C.GA_PSI, C.GA_DTH
    c = psi * dth
    f = 0.02
    ponded = (f - c * math.log(1 + f / c)) / ks
    assert R.green_ampt_time(f, 1e3, ks, psi, dth) == pytest.approx(ponded, rel=1e-6)


def test_green_ampt_table_excess_is_rain_minus_infiltration():
    for t, f_mm, rate, excess in C._green_ampt().rows:
        assert f_mm + excess == pytest.approx(C.GA_I * t * 1000, rel=1e-12, abs=1e-12)
        assert excess >= -1e-12 and rate <= C.GA_I / C.MM_H + 1e-9


def test_committed_case_folders_match_the_registry():
    assert C.gen_refs(check=True) == []
