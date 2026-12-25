"""Closed-form references of the reactions suite (no engine).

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

from suites.analytical import refkit                                  # noqa: E402
from suites.analytical.reactions import cases as C, references as R   # noqa: E402

HOUR = 3600.0
RATES = [(k1t, ratio * k1t) for k1t in C.CH_K1TAU for ratio in C.CH_RATIO]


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


# ── chain, plug flow ────────────────────────────────────────────────────────
@pytest.mark.parametrize("k1t,k2t", RATES)
def test_chain_conserves_mass_and_stays_positive(k1t, k2t):
    k1, k2 = k1t / C.CH_TAU, k2t / C.CH_TAU
    a, b, c = R.chain_plug_flow(k1, k2, C.CH_TAU)
    assert a + b + c == pytest.approx(1.0, abs=1e-15)
    assert min(a, b, c) > 0.0
    for n in (1, 2, 5, 20, 200):
        ta, tb, tc = R.chain_tanks(k1, k2, C.CH_TAU, n)
        assert ta + tb + tc == pytest.approx(1.0, abs=1e-13)
        assert min(ta, tb, tc) > 0.0


@pytest.mark.parametrize("k1t,k2t", RATES)
def test_chain_matches_numerical_integration(k1t, k2t):
    k1, k2 = k1t / C.CH_TAU, k2t / C.CH_TAU

    def f(_t, y):
        return np.array([-k1 * y[0], k1 * y[0] - k2 * y[1], k2 * y[1]])

    y = _rk4(f, np.array([1.0, 0.0, 0.0]), 0.0, C.CH_TAU, 4000)
    assert R.chain_plug_flow(k1, k2, C.CH_TAU) == pytest.approx(tuple(y), rel=1e-10)
    # with B and C present at the inlet
    y = _rk4(f, np.array([0.7, 0.2, 0.1]), 0.0, C.CH_TAU, 4000)
    assert R.chain_plug_flow(k1, k2, C.CH_TAU, 0.7, 0.2, 0.1) == pytest.approx(tuple(y), rel=1e-10)


def test_chain_satisfies_its_equations_by_finite_differences():
    k1, k2 = 1.0e-3, 2.5e-4
    for t in (200.0, 1500.0, 6000.0):
        h = 0.5
        lo, mid, hi = (R.chain_plug_flow(k1, k2, s) for s in (t - h, t, t + h))
        d = [(hi[i] - lo[i]) / (2 * h) for i in range(3)]
        assert d[0] == pytest.approx(-k1 * mid[0], rel=1e-6)
        assert d[1] == pytest.approx(k1 * mid[0] - k2 * mid[1], rel=1e-6)
        assert d[2] == pytest.approx(k2 * mid[1], rel=1e-6)


def test_chain_reduces_to_single_decay_when_the_second_rate_is_zero():
    k1 = 7.5e-4
    for tau in (100.0, 2000.0, 9000.0):
        a, b, c = R.chain_plug_flow(k1, 0.0, tau)
        assert a == pytest.approx(math.exp(-k1 * tau), rel=1e-15)
        assert b == pytest.approx(1.0 - math.exp(-k1 * tau), rel=1e-13)
        assert c == pytest.approx(0.0, abs=1e-15)
        ta, tb, tc = R.chain_tanks(k1, 0.0, tau, 1)
        assert (ta, tc) == (pytest.approx(1.0 / (1.0 + k1 * tau)), 0.0)
        assert tb == pytest.approx(k1 * tau / (1.0 + k1 * tau))
    # a very fast second step: B is small and C is what A lost
    a, b, c = R.chain_plug_flow(k1, 1.0e3 * k1, 2000.0)
    assert b == pytest.approx(a / 999.0, rel=1e-9) and c == pytest.approx(1.0 - a - b)


def test_chain_equal_rates_is_the_limit_of_nearly_equal_rates():
    k, tau = 5.0e-4, 2000.0
    a, b, _ = R.chain_plug_flow(k, k, tau)
    assert b == pytest.approx(k * tau * math.exp(-k * tau), rel=1e-14)
    for eps in (1e-3, 1e-6, 1e-9, 1e-12):
        near = R.chain_plug_flow(k, k * (1.0 + eps), tau)[1]
        assert near == pytest.approx(b, rel=2 * eps + 1e-12)
    # continuity across the switch to the series form
    lo = R.chain_plug_flow(k, k + 0.99e-8 / tau, tau)[1]
    hi = R.chain_plug_flow(k, k + 1.01e-8 / tau, tau)[1]
    assert lo == pytest.approx(hi, rel=1e-9)


def test_chain_peak_of_the_intermediate():
    for k1, k2 in ((1.0e-3, 2.0e-4), (5.0e-4, 5.0e-4), (2.0e-4, 1.0e-3)):
        t_peak = R.chain_peak_time(k1, k2)
        b = R.chain_plug_flow(k1, k2, t_peak)[1]
        assert b > R.chain_plug_flow(k1, k2, 0.99 * t_peak)[1]
        assert b > R.chain_plug_flow(k1, k2, 1.01 * t_peak)[1]
        a = R.chain_plug_flow(k1, k2, t_peak)[0]
        assert k1 * a == pytest.approx(k2 * b, rel=1e-12)          # dB/dt = 0
    assert R.chain_peak_time(5.0e-4, 5.0e-4) == pytest.approx(2000.0)


# ── chain, mixed tanks ──────────────────────────────────────────────────────
@pytest.mark.parametrize("k1t,k2t", RATES)
def test_tank_recursion_matches_its_closed_form(k1t, k2t):
    k1, k2 = k1t / C.CH_TAU, k2t / C.CH_TAU
    for n in (1, 3, 5, 20):
        a, b, _ = R.chain_tanks(k1, k2, C.CH_TAU, n)
        assert R.chain_tanks_closed(k1, k2, C.CH_TAU, n) == pytest.approx((a, b), rel=1e-12)


def test_one_tank_is_the_steady_state_of_its_transient_balance():
    k1, k2, tau = 1.0e-3, 4.0e-4, 2000.0

    def f(_t, y):                    # dc/dt = (c_in - c) / tau + reaction
        return np.array([(1.0 - y[0]) / tau - k1 * y[0],
                         -y[1] / tau + k1 * y[0] - k2 * y[1],
                         -y[2] / tau + k2 * y[1]])

    y = _rk4(f, np.zeros(3), 0.0, 60.0 * tau, 60000)
    assert R.chain_tanks(k1, k2, tau, 1) == pytest.approx(tuple(y), rel=1e-9)
    a, b, c = R.chain_tanks(k1, k2, tau, 1)
    assert a == pytest.approx(1.0 / (1.0 + k1 * tau))
    assert b == pytest.approx(k1 * tau / ((1.0 + k1 * tau) * (1.0 + k2 * tau)))
    assert c == pytest.approx(k2 * tau * b)


def test_tanks_outlet_is_the_residence_time_average_of_the_batch_solution():
    # steady outlet of a vessel with first-order reactions = integral of the
    # batch solution over the residence-time distribution (here the Erlang
    # distribution of n tanks), an independent route to the same numbers
    from suites.analytical.transport import references as T
    k1, k2, tau = 1.0e-3, 2.5e-3, 2000.0
    ts = np.linspace(0.0, 40.0 * tau, 400001)
    for n in (1, 5, 20):
        cdf = np.array([T.tanks_step_response(float(t), n, tau) for t in ts])
        pdf_dt = np.diff(cdf)                                   # exact mass in each interval
        mids = 0.5 * (ts[1:] + ts[:-1])
        batch = np.array([R.chain_plug_flow(k1, k2, float(t)) for t in mids])
        want = R.chain_tanks(k1, k2, tau, n)
        for i in range(3):
            assert float(np.sum(batch[:, i] * pdf_dt)) == pytest.approx(want[i], rel=1e-6)


@pytest.mark.parametrize("k1t,k2t", RATES)
def test_tanks_tend_to_plug_flow(k1t, k2t):
    k1, k2 = k1t / C.CH_TAU, k2t / C.CH_TAU
    plug = R.chain_plug_flow(k1, k2, C.CH_TAU)
    gaps = [abs(R.chain_tanks(k1, k2, C.CH_TAU, n)[0] - plug[0]) for n in (1, 5, 20, 100, 1000)]
    assert all(x > y for x, y in zip(gaps, gaps[1:]))            # A: monotone in n
    big = R.chain_tanks(k1, k2, C.CH_TAU, 200000)
    assert big == pytest.approx(plug, rel=1e-3, abs=1e-6)
    # first-order approach: the error halves when the tank count doubles
    e1 = R.chain_tanks(k1, k2, C.CH_TAU, 2000)[0] - plug[0]
    e2 = R.chain_tanks(k1, k2, C.CH_TAU, 4000)[0] - plug[0]
    assert e1 / e2 == pytest.approx(2.0, rel=0.01)
    # mixing lets more A through than plug flow does
    assert R.chain_tanks(k1, k2, C.CH_TAU, 1)[0] > plug[0]


def test_chain_table():
    t = C._chain()
    assert len(t.rows) == len(C.CH_K1TAU) * len(C.CH_RATIO)
    assert t.columns[:5] == ("k1_tau", "k2_tau", "a_plug", "b_plug", "c_plug")
    assert t.columns[5:8] == ("a_1_tank", "b_1_tank", "c_1_tank")
    assert t.columns[-3:] == ("a_20_tanks", "b_20_tanks", "c_20_tanks")
    for row in t.rows:
        for i in range(2, 14, 3):
            assert sum(row[i:i + 3]) == pytest.approx(1.0, abs=1e-13)
        assert row[5] > row[8] > row[11] > row[2]                 # A: 1 tank > 5 > 20 > plug
    # the formulation difference the case is about is large against the tolerance
    spread = max(abs(r[3] - r[6]) for r in t.rows)
    assert spread > 0.15
    assert C.CH_TAU == C.CH_L / C.CH_U == 2000.0


# ── reversible reaction ─────────────────────────────────────────────────────
def test_reversible_equilibrium_balances_the_rates():
    for a0, b0, kf, kr in ((1.0, 0.0, 3.0e-3, 1.0e-3), (0.2, 0.8, 5.0, 0.01), (0.0, 2.0, 1.0, 1.0)):
        a_eq, b_eq = R.reversible_equilibrium(a0, b0, kf, kr)
        assert kf * a_eq == pytest.approx(kr * b_eq, rel=1e-13)
        assert a_eq + b_eq == pytest.approx(a0 + b0, rel=1e-14)
        assert b_eq / a_eq == pytest.approx(kf / kr, rel=1e-12)
        # the residual an EQUIL expression would be given, with the total conserved
        assert kf * a_eq - kr * ((a0 + b0) - a_eq) == pytest.approx(0.0, abs=1e-12)
        # a mixture already at equilibrium stays there
        assert R.reversible(123.0, a_eq, b_eq, kf, kr) == pytest.approx((a_eq, b_eq), rel=1e-13)


def test_reversible_satisfies_its_equations_and_conserves_the_sum():
    a0, b0, kf, kr = 1.0, 0.25, 1.25e-3, 4.0e-4
    assert R.reversible(0.0, a0, b0, kf, kr) == (a0, b0)
    for t in (30.0, 600.0, 3000.0):
        h = 0.05
        (a1, b1), (a2, b2) = R.reversible(t - h, a0, b0, kf, kr), R.reversible(t + h, a0, b0, kf, kr)
        a, b = R.reversible(t, a0, b0, kf, kr)
        assert (a2 - a1) / (2 * h) == pytest.approx(-kf * a + kr * b, rel=1e-6)
        assert (b2 - b1) / (2 * h) == pytest.approx(kf * a - kr * b, rel=1e-6)
        assert a + b == pytest.approx(a0 + b0, rel=1e-15)

    def f(_t, y):
        return np.array([-kf * y[0] + kr * y[1], kf * y[0] - kr * y[1]])

    y = _rk4(f, np.array([a0, b0]), 0.0, 3000.0, 3000)
    assert R.reversible(3000.0, a0, b0, kf, kr) == pytest.approx(tuple(y), rel=1e-11)


def test_reversible_limits():
    # no reverse rate: plain first-order decay of A
    a, b = R.reversible(500.0, 1.0, 0.0, 2.0e-3, 0.0)
    assert a == pytest.approx(math.exp(-1.0), rel=1e-15) and b == pytest.approx(1.0 - a)
    # very stiff: equilibrium to the last digit after one step, never negative
    kf, kr = 12500.0, 12500.0 / 3.0
    a, b = R.reversible(C.RV_DT, 1.0, 0.0, kf, kr)
    assert (a, b) == (0.25, 0.75)
    # relaxation rate is the sum of the two rates
    a_eq, _ = R.reversible_equilibrium(1.0, 0.0, 3.0e-3, 1.0e-3)
    a1 = R.reversible(100.0, 1.0, 0.0, 3.0e-3, 1.0e-3)[0]
    a2 = R.reversible(350.0, 1.0, 0.0, 3.0e-3, 1.0e-3)[0]
    assert math.log((a1 - a_eq) / (a2 - a_eq)) / 250.0 == pytest.approx(4.0e-3, rel=1e-12)


def test_explicit_euler_diagnostic_is_explicit_euler():
    a_eq, _ = R.reversible_equilibrium(C.RV_A0, C.RV_B0, C.RV_K, 1.0)
    for s in (0.01, 0.1, 1.0, 1.5, 10.0):
        rate = s / C.RV_DT
        kf, kr = rate * C.RV_K / (1.0 + C.RV_K), rate / (1.0 + C.RV_K)
        a, b = C.RV_A0, C.RV_B0
        for n in range(1, 11):
            da = (-kf * a + kr * b) * C.RV_DT
            a, b = a + da, b - da
            assert R.reversible_explicit_euler(n, s, C.RV_A0, a_eq) == pytest.approx(
                a, rel=1e-9, abs=1e-12)
    # converges to the exact answer for small steps, first order
    exact = R.reversible(600.0, 1.0, 0.0, 0.75e-3, 0.25e-3)[0]
    errs = [abs(R.reversible_explicit_euler(n, 0.6 / n, 1.0, 0.25) - exact) for n in (100, 200, 400)]
    assert errs[0] / errs[1] == pytest.approx(2.0, rel=0.02)
    assert errs[1] / errs[2] == pytest.approx(2.0, rel=0.02)
    # at s = 1 one step lands on equilibrium; between 1 and 2 it overshoots; above 2 it grows
    assert R.reversible_explicit_euler(1, 1.0, 1.0, 0.25) == 0.25
    assert R.reversible_explicit_euler(1, 1.5, 1.0, 0.25) < 0.25
    assert abs(R.reversible_explicit_euler(10, 2.5, 1.0, 0.25) - 0.25) > 0.75


def test_reversible_table():
    t = C._reversible()
    assert [r[0] for r in t.rows] == [10.0 ** e for e in range(-2, 7)]
    assert t.columns[-3:] == ("a_explicit_euler_1_step", "a_explicit_euler_10_steps",
                              "a_explicit_euler_100_steps")
    for s, kf, kr, a1, a10, a100, a_eq, b_eq, e1, euler, e100 in t.rows:
        # the Euler columns are the recurrence, one step per reaction step
        assert e1 == pytest.approx(a_eq + (C.RV_A0 - a_eq) * (1.0 - s), rel=1e-14)
        if s <= 1.0:
            assert e100 == pytest.approx(a_eq + (C.RV_A0 - a_eq) * (1.0 - s) ** 100, rel=1e-12)
            assert 1.0 >= e1 >= euler >= e100 >= a_eq
        if s >= 1.0e4:
            assert e100 == math.inf                             # past 1e300
        if s in (0.01, 0.1):                                    # why EUL has its own reference
            assert 0.001 < max(abs(e1 - a1), abs(euler - a10), abs(e100 - a100)) < 0.02
        assert (kf + kr) * C.RV_DT == pytest.approx(s, rel=1e-14)
        assert kf / kr == pytest.approx(C.RV_K, rel=1e-14)
        assert (a_eq, b_eq) == (0.25, 0.75)
        assert 1.0 >= a1 >= a10 >= a100 >= a_eq
        assert a1 == pytest.approx(0.25 + 0.75 * math.exp(-s), rel=1e-14)
        if s >= 100.0:
            assert a1 == a_eq                                   # the definition's claim
        if s <= 0.1:
            assert abs(euler - a10) < 0.02
        if s > 2.0:
            assert abs(euler) > 1.0e6                           # the method, not the reference
    # a decade up the ladder, ten times fewer steps: the same state
    rows = t.rows
    for lo, hi in zip(rows, rows[1:]):
        assert lo[4] == pytest.approx(hi[3], rel=1e-12) and lo[5] == pytest.approx(hi[4], rel=1e-12)


# ── water age, tank ─────────────────────────────────────────────────────────
@pytest.mark.parametrize("a_in,a0", [(0.0, 0.0), (4.0, 0.0), (0.0, 10.0), (3.0, 1.5)])
def test_age_tank_satisfies_its_equation(a_in, a0):
    tau = C.AT_TAU_H
    assert R.age_tank(0.0, a0, a_in, tau) == a0
    for t in (0.1, 1.0, 4.0, 9.0):
        h = 1e-5
        rate = (R.age_tank(t + h, a0, a_in, tau) - R.age_tank(t - h, a0, a_in, tau)) / (2 * h)
        assert rate == pytest.approx(1.0 - (R.age_tank(t, a0, a_in, tau) - a_in) / tau,
                                     rel=1e-8, abs=1e-9)
    assert R.age_tank(60.0 * tau, a0, a_in, tau) == pytest.approx(a_in + tau, rel=1e-14)
    assert R.age_tank_steady(a_in, tau) == a_in + tau
    y = _rk4(lambda _t, a: 1.0 - (a - a_in) / tau, a0, 0.0, 7.0, 2000)
    assert R.age_tank(7.0, a0, a_in, tau) == pytest.approx(y, rel=1e-11)


def test_age_tank_matches_the_discrete_age_and_mix_update():
    # what the manual describes: age everything by the step, then mix inflow by volume.
    # As the step shrinks this must tend to the reference (first order in the step).
    tau_s, a_in, a0, t_end = 7200.0, 1800.0, 0.0, 14400.0
    errs = []
    for dt in (60.0, 30.0, 15.0):
        a = a0
        for _ in range(int(t_end / dt)):
            a += dt
            f = dt / tau_s                       # inflow volume over tank volume
            a = (1.0 - f) * a + f * a_in
        errs.append(abs(a - R.age_tank(t_end, a0, a_in, tau_s)))
    assert errs[0] < 60.0                        # within one routing step
    assert errs[0] / errs[1] == pytest.approx(2.0, rel=0.05)
    assert errs[1] / errs[2] == pytest.approx(2.0, rel=0.05)


def test_age_tank_steady_value_is_the_mean_age_of_the_contents():
    # contents of a mixed tank have ages distributed as exp(-a / tau) / tau
    tau = 2.0
    ages = np.linspace(0.0, 80.0, 800001)
    dens = np.exp(-ages / tau) / tau
    mean = float(np.sum(0.5 * (ages[1:] * dens[1:] + ages[:-1] * dens[:-1]) * np.diff(ages)))
    assert mean == pytest.approx(R.age_tank_steady(0.0, tau), rel=1e-8)


def test_age_tank_table():
    t = C._age_tank()
    assert t.columns == ("t_h", "age_fresh_inflow_h", "age_aged_inflow_h", "age_standing_water_h")
    assert [r[0] for r in t.rows] == [0.5 * i for i in range(25)]
    assert t.rows[0][1:] == (0.0, 0.0, 10.0)
    assert all(a[1] < b[1] and a[2] < b[2] and a[3] > b[3] for a, b in zip(t.rows, t.rows[1:]))
    last = t.rows[-1]
    assert last[1] == pytest.approx(2.0, abs=0.01) and last[2] == pytest.approx(6.0, abs=0.02)
    assert last[3] == pytest.approx(2.0, abs=0.03)
    # aged inflow: three times the fresh-inflow curve (steady 6 h against 2 h, both from zero)
    assert all(r[2] == pytest.approx(3.0 * r[1], rel=1e-13) for r in t.rows)


# ── water age, conduit ──────────────────────────────────────────────────────
def test_age_plug_flow_follows_parcels():
    u = C.AC_U
    # a parcel in the conduit at the start ages one second per second as it moves
    for x0 in (100.0, 400.0):
        for t in (50.0, 300.0, 1000.0):
            if x0 + u * t <= C.AC_L:
                assert R.age_plug_flow(x0 + u * t, t, u, 3600.0, 700.0) == 700.0 + t
    # a parcel that entered at time s
    for s in (0.0, 200.0, 5000.0):
        for dt in (10.0, 500.0, 2000.0):
            assert R.age_plug_flow(u * dt, s + dt, u, 3600.0, 700.0) == pytest.approx(3600.0 + dt)
    # steady profile and the min() form when the initial water is as old as the inflow
    for x in C.AC_X:
        assert R.age_plug_flow(x, 1.0e6, u, 3600.0) == 3600.0 + x / u
        for t in (100.0, 900.0, 5000.0):
            assert R.age_plug_flow(x, t, u, 250.0, 250.0) == pytest.approx(250.0 + min(t, x / u))
    # and not otherwise: fresh water ahead of aged inflow
    assert R.age_plug_flow(1000.0, 500.0, u, 3600.0, 0.0) == 500.0 != 3600.0 + min(500.0, 2000.0)


@pytest.mark.parametrize("n", [1, 4, 20])
@pytest.mark.parametrize("a_in,a_init", [(0.0, 0.0), (3600.0, 0.0), (0.0, 5000.0), (1200.0, 300.0)])
def test_age_tanks_in_series_matches_the_integrated_cascade(n, a_in, a_init):
    tau = C.AC_TAU

    def f(_t, a):
        up = np.concatenate(([a_in], a[:-1]))
        return 1.0 - (n / tau) * (a - up)

    for t in (250.0, 1750.0, 6000.0):
        y = _rk4(f, np.full(n, a_init), 0.0, t, 6000)
        for j in sorted({1, max(1, n // 2), n}):
            assert R.age_tanks_in_series(j, n, t, tau, a_in, a_init) == pytest.approx(
                y[j - 1], rel=1e-9, abs=1e-9)
    # the start and the steady state
    assert R.age_tanks_in_series(n, n, 0.0, tau, a_in, a_init) == pytest.approx(a_init, abs=1e-12)
    for j in range(1, n + 1):
        assert R.age_tanks_in_series(j, n, 60.0 * tau, tau, a_in, a_init) == pytest.approx(
            a_in + j * tau / n, rel=1e-12)


def test_one_tank_in_series_is_the_tank_case():
    for t in (100.0, 2500.0, 9000.0):
        assert R.age_tanks_in_series(1, 1, t, 2000.0, 600.0, 4000.0) == pytest.approx(
            R.age_tank(t, 4000.0, 600.0, 2000.0), rel=1e-13)


def test_many_tanks_tend_to_plug_flow_away_from_the_front():
    tau, u, length = C.AC_TAU, C.AC_U, C.AC_L
    for t, x in ((250.0, 750.0), (1250.0, 250.0), (2500.0, 1000.0)):
        plug = R.age_plug_flow(x, t, u)
        errs = []
        for n in (20, 80, 320):
            errs.append(abs(R.age_tanks_in_series(round(x / length * n), n, t, tau) - plug))
        assert errs[0] > errs[1] > errs[2] or errs[0] < 1e-6
        assert errs[2] < 1.0                                     # seconds


def test_age_conduit_table():
    t = C._age_conduit()
    assert len(t.rows) == len(C.AC_TIMES) * len(C.AC_X)
    assert t.columns == ("t_s", "x_m", "age_plug_h", "age_4_tanks_h", "age_20_tanks_h",
                         "age_plug_aged_inflow_h", "age_4_tanks_aged_inflow_h")
    # no sample sits on the arrival of the initial water, where the aged-inflow column jumps
    assert all(abs(x - C.AC_U * s) >= 100.0 for s in C.AC_TIMES for x in C.AC_X)
    for s, x, plug, t4, t20, plug_aged, t4_aged in t.rows:
        assert plug == pytest.approx(min(s, x / C.AC_U) / HOUR)
        assert t4 <= plug + 1e-12 or s > x / C.AC_U
        assert abs(t20 - plug) <= abs(t4 - plug) + 1e-12         # more tanks, closer to plug flow
        assert plug_aged in (pytest.approx(plug), pytest.approx(plug + C.AC_AIN_H))
    last = [r for r in t.rows if r[0] == C.AC_TIMES[-1]]
    for _, x, plug, t4, t20, plug_aged, t4_aged in last:
        steady = x / C.AC_U / HOUR
        assert plug == pytest.approx(steady) and t20 == pytest.approx(steady, abs=1e-9)
        assert t4 == pytest.approx(steady, abs=1e-5)
        assert plug_aged == pytest.approx(steady + C.AC_AIN_H)
        assert t4_aged == pytest.approx(steady + C.AC_AIN_H, abs=1e-4)
    assert f"{1000.0 / C.AC_U / HOUR:.9g} h" in t.header[-1]


# ── registry and committed files ────────────────────────────────────────────
def test_committed_case_folders_match_the_registry():
    assert C.gen_refs(check=True) == []


def test_case_list_domains_and_solver_columns():
    assert [c.id for c in C.CASES] == ["chain-plug-flow", "reversible-equilibrium-stiff",
                                       "water-age-tank", "water-age-conduit"]
    assert [c.domain for c in C.CASES] == [C.REACTIONS, C.REACTIONS, C.AGE, C.AGE]
    for c in C.CASES:
        assert c.status == refkit.STATUS_REFERENCE
        assert c.solvers == ("LEGACY", "EULERIAN_ARD", "LAGRANGIAN")
        text = " ".join((C.CASES_DIR / c.id / "definition.md").read_text(encoding="utf-8").split())
        assert "`QUALITY_SOLVER`" in text and "transitions suite" not in text
        assert "must be checked when the deck is written" in text
        assert "No deck has been written" in text
        if c.id == "reversible-equilibrium-stiff":      # regraded after the first run
            assert "added on 2026-12-22; no other limit was changed" in c.tolerance["basis"]
            assert c.tolerance["explicit_euler_abs"] == 1.0e-6 and c.tolerance["a_abs"] == 0.001
        else:
            assert "no engine evidence" in c.tolerance["basis"]
    assert C.INTEGRATORS == ("EUL", "RK5", "ROS2", "BDF2")


def test_every_formula_names_its_origin_and_bateman_is_not_cited_as_confirmed():
    for c in C.CASES:
        for f in c.formulas:
            assert "derived here" in f.origin.lower(), (c.id, f.name)
    chain = C.CASES[0]
    assert "record not confirmed" in chain.formulas[0].origin
    assert not any("bateman" in key for key, _ in chain.sources)
    assert not any("bateman" in key for key in refkit.literature.REFS)
