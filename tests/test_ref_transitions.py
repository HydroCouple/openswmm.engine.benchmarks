"""Closed-form references of the additional transition cases.

No engine: these tests check the formulas of
``suites/analytical/transitions/translib/litrefs.py`` against limiting cases,
conservation statements and independent numerical integration, and that the
committed case folders are what the registry still produces.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from suites.analytical import refkit                                   # noqa: E402
from suites.analytical.transitions.translib import (                   # noqa: E402
    analytic, cases, config, gen, litcases as C, litrefs as R, solvers)

G = config.GRAVITY


def _rk4(f, y, t_end, dt):
    """Classic Runge-Kutta; returns the list of (t, y) including both ends."""
    out, t = [(0.0, y)], 0.0
    n = int(round(t_end / dt))
    for _ in range(n):
        k1 = f(y)
        k2 = f(y + 0.5 * dt * k1)
        k3 = f(y + 0.5 * dt * k2)
        k4 = f(y + dt * k3)
        y = y + dt / 6.0 * (k1 + 2 * k2 + 2 * k3 + k4)
        t += dt
        out.append((t, y))
    return out


# ── U-tube ──────────────────────────────────────────────────────────────────
def test_utube_period_equal_shafts_reduces_to_the_textbook_form():
    a, length, a_s = 0.5, 300.0, 3.0
    assert R.utube_period(a, length, a_s, a_s) == pytest.approx(
        2.0 * math.pi * math.sqrt(length * a_s / (2.0 * G * a)), rel=1e-14)


def test_utube_one_very_large_shaft_is_a_surge_tank_on_a_reservoir():
    # A2 -> infinity: omega^2 -> g A / (L A1), the simple surge-tank frequency.
    a, length, a1 = 0.7, 500.0, 5.0
    assert R.utube_omega(a, length, a1, 1e12) == pytest.approx(
        math.sqrt(G * a / (length * a1)), rel=1e-9)


def test_utube_frictionless_conserves_energy_and_volume():
    a, length, a1, a2, z0 = C.UT_A, C.UT_L, 3.0, 6.0, 1.5
    ae = R.utube_effective_area(a1, a2)
    e0 = 0.5 * G * ae * z0 ** 2                 # potential energy / rho at rest
    for t in np.linspace(0.0, 150.0, 61):
        z, q = R.utube_state(float(t), z0, a, length, a1, a2)
        energy = 0.5 * G * ae * z * z + 0.5 * length * q * q / a
        assert energy == pytest.approx(e0, rel=1e-12)
    # shaft levels move in the ratio that conserves volume
    row = C._utube_frictionless().rows[7]
    _, z, _, h1, h2 = row
    assert h1 - h2 == pytest.approx(z, rel=1e-12)
    assert C.UT_A1 * (h1 - C.UT_HEQ) + C.UT_A2 * (h2 - C.UT_HEQ) == pytest.approx(0.0, abs=1e-12)


def test_utube_frictionless_matches_integration_of_the_two_equations():
    a, length, a1, a2, z0 = C.UT_A, C.UT_L, C.UT_A1, C.UT_A2, C.UT_Z0
    ae = R.utube_effective_area(a1, a2)
    f = lambda y: np.array([-y[1] / ae, G * a / length * y[0]])
    for t, y in _rk4(f, np.array([z0, 0.0]), 128.0, 0.01)[::800]:
        z, q = R.utube_state(t, z0, a, length, a1, a2)
        assert y[0] == pytest.approx(z, abs=1e-7)
        assert y[1] == pytest.approx(q, abs=1e-7)


def _integrate_damped(z0, n_swings):
    """Turning points and peak flows from RK4 on the friction equations."""
    ae = C.UT_AE
    f = lambda y: np.array([-y[1] / ae,
                            G * C.UT_A / C.UT_L * (y[0] - C.UT_K * y[1] * abs(y[1]))])
    traj = _rk4(f, np.array([z0, 0.0]), 40.0 * n_swings, 0.005)
    q = np.array([y[1] for _, y in traj])
    z = np.array([y[0] for _, y in traj])
    extremes, peaks, start = [], [], 1
    for i in range(2, len(q)):
        if q[i - 1] != 0.0 and q[i - 1] * q[i] < 0.0:      # Q changes sign
            w = q[i - 1] / (q[i - 1] - q[i])
            extremes.append(z[i - 1] + w * (z[i] - z[i - 1]))
            peaks.append(np.max(np.abs(q[start:i])))
            start = i
    return extremes, peaks


def test_utube_damped_extremes_match_integration():
    extremes, peaks = _integrate_damped(C.UT_Z0, 10)
    assert len(extremes) >= 6
    z = C.UT_Z0
    for k in range(6):
        y = R.utube_next_extreme(z, C.UT_M)
        assert abs(extremes[k]) == pytest.approx(y, rel=2e-5)
        assert peaks[k] == pytest.approx(R.utube_peak_flow(z, C.UT_M, C.UT_K)[1], rel=2e-5)
        z = y


def test_utube_damped_table_alternates_and_decays():
    rows = C._utube_damped().rows
    for a, b in zip(rows, rows[1:]):
        assert b[1] == pytest.approx(a[2], rel=1e-14)       # next start = this end
        assert abs(b[2]) < abs(a[2])
        assert a[1] * a[2] < 0.0
        assert a[5] < b[5] < 1.0        # quadratic friction: ratio rises to 1


def test_utube_damping_vanishes_with_friction():
    m_small = R.utube_damping_m(1e-6, C.UT_A, C.UT_RH, C.UT_A1, C.UT_A2)
    assert R.utube_next_extreme(2.0, m_small) == pytest.approx(2.0, rel=1e-6)
    # first-order loss per swing for small m z:  y ~ z - (2/3) m z^2
    m, z = 1e-3, 1.0
    assert R.utube_next_extreme(z, m) == pytest.approx(z - 2.0 / 3.0 * m * z * z, rel=1e-5)


def test_utube_flow_squared_is_zero_at_both_ends_and_positive_between():
    z0 = 2.0
    y = R.utube_next_extreme(z0, C.UT_M)
    assert R.utube_flow_squared(z0, z0, C.UT_M, C.UT_K) == pytest.approx(0.0, abs=1e-12)
    assert R.utube_flow_squared(-y, z0, C.UT_M, C.UT_K) == pytest.approx(0.0, abs=1e-9)
    for z in np.linspace(-y + 1e-3, z0 - 1e-3, 25):
        assert R.utube_flow_squared(float(z), z0, C.UT_M, C.UT_K) > 0.0
    z_star, q_peak = R.utube_peak_flow(z0, C.UT_M, C.UT_K)
    assert q_peak ** 2 == pytest.approx(
        R.utube_flow_squared(z_star, z0, C.UT_M, C.UT_K), rel=1e-10)


# ── slot ────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("ts", C.SL_WIDTHS)
def test_slot_bore_satisfies_mass_and_momentum(ts):
    q = C.SL_Q
    a1 = R.slot_area(C.SL_AF, ts, C.SL_H1C)
    dh, s = R.slot_bore(q, C.SL_AF, ts, C.SL_H1C)
    a2 = a1 + ts * dh
    assert s * (a2 - a1) == pytest.approx(q, rel=1e-10)
    # momentum in the fixed frame: s q = q^2/A2 + g * (pressure force change)
    # with the change integrated numerically over the added head
    hs = np.linspace(0.0, dh, 2001)
    force = float(np.sum(0.5 * (a1 + ts * hs[:-1] + a1 + ts * hs[1:]) * np.diff(hs)))
    assert s * q == pytest.approx(q * q / a2 + G * force, rel=1e-8)
    assert s > R.slot_celerity(a1, ts)          # a compression front is supersonic


def test_slot_bore_tends_to_joukowsky_for_a_small_step():
    ts, q = 0.01, 1e-5
    a1 = R.slot_area(C.SL_AF, ts, C.SL_H1C)
    c = R.slot_celerity(a1, ts)
    dh, s = R.slot_bore(q, C.SL_AF, ts, C.SL_H1C)
    assert dh == pytest.approx(R.joukowsky_rise(c, q / a1), rel=1e-4)
    assert s == pytest.approx(c, rel=1e-4)


def test_slot_celerity_scales_with_the_inverse_root_of_width():
    c1 = R.slot_celerity(0.8, 0.01)
    assert R.slot_celerity(0.8, 0.04) == pytest.approx(0.5 * c1, rel=1e-14)
    assert c1 == pytest.approx(math.sqrt(G * 0.8 / 0.01), rel=1e-14)


def test_slot_table_is_consistent():
    t = C._slot_wave()
    for ts, a1, c, jk, dh, s, arr, ret in t.rows:
        assert arr == pytest.approx(C.SL_X / s, rel=1e-12)
        assert ret == pytest.approx(2.0 * C.SL_L / c, rel=1e-12)
        assert abs(dh - jk) / jk < 0.02         # finite amplitude is a small correction
        assert arr < ret                        # arrival is graded before the reflection


# ── circular geometry and the filling bore ──────────────────────────────────
@pytest.mark.parametrize("h", [0.05, 0.2, 0.5, 0.8, 1.0])
def test_first_moment_matches_numerical_integration(h):
    d = 1.0
    ys = np.linspace(0.0, h, 20001)
    width = 2.0 * np.sqrt(np.clip(ys * (d - ys), 0.0, None))
    integrand = (h - ys) * width
    numeric = float(np.sum(0.5 * (integrand[:-1] + integrand[1:]) * np.diff(ys)))
    assert R.circle_first_moment(h, d) == pytest.approx(numeric, rel=2e-5)


def test_first_moment_known_values():
    r = 0.6
    assert R.circle_first_moment(r, 2 * r) == pytest.approx(2.0 * r ** 3 / 3.0, rel=1e-12)
    assert R.circle_first_moment(2 * r, 2 * r) == pytest.approx(math.pi * r ** 3, rel=1e-12)


def test_front_speed_reduces_to_the_existing_rapid_fill_expression():
    case = cases.case_by_id("rapid-fill")
    a_full, _ = analytic.circle_full(case.pipes[0].diam)
    a0 = analytic.circle_area(case.init_depth, case.pipes[0].diam)
    assert R.filling_front_speed(case.q_grade, 0.0, a_full, a0) == pytest.approx(
        analytic.front_speed(case), rel=1e-14)


def test_bore_head_vanishes_at_the_threshold_and_grows_with_inflow():
    for y0 in (0.2, 0.5, 0.7):
        q_min = R.filling_bore_threshold(y0, 1.0)
        assert R.filling_bore_head(q_min, 0.0, y0, 1.0) == pytest.approx(0.0, abs=1e-10)
        assert R.filling_bore_head(1.2 * q_min, 0.0, y0, 1.0) > 0.0
        assert R.filling_bore_head(0.8 * q_min, 0.0, y0, 1.0) < 0.0


def test_free_surface_bore_joins_the_filling_bore_at_the_threshold():
    y0 = 0.5
    q_min = R.filling_bore_threshold(y0, 1.0)
    y1, s = R.free_surface_bore(q_min * (1 - 1e-9), y0, 1.0)
    a_full, _ = analytic.circle_full(1.0)
    assert y1 == pytest.approx(1.0, abs=1e-4)
    assert s == pytest.approx(
        R.filling_front_speed(q_min, 0.0, a_full, analytic.circle_area(y0, 1.0)), rel=1e-3)


def test_free_surface_bore_shallow_limit_is_the_rectangular_jump():
    # Far below the crown of a huge pipe the section is not rectangular, so
    # check the general statement instead: momentum balance by direct numbers.
    y0, q, d = 0.3, 0.6, 1.0
    y1, s = R.free_surface_bore(q, y0, d)
    a0, a1 = analytic.circle_area(y0, d), analytic.circle_area(y1, d)
    assert s * (a1 - a0) == pytest.approx(q, rel=1e-10)
    assert s * q == pytest.approx(
        q * q / a1 + G * (R.circle_first_moment(y1, d) - R.circle_first_moment(y0, d)),
        rel=1e-9)


def test_new_bore_cases_fill_the_pipe_and_the_existing_one_is_below_threshold():
    for case, q0 in ((C.RF_DEEP, 0.0), (C.RF_SLOPED, C.RS_Q0)):
        assert R.filling_bore_head(case.q_grade, q0, case.init_depth, 1.0) > 0.1
    old = cases.case_by_id("rapid-fill")
    # documented in rapid-fill-deep/definition.md: 2.0 m3/s into 0.2 m is below
    # the frictionless pipe-filling threshold
    assert old.q_grade < R.filling_bore_threshold(old.init_depth, 1.0)
    y1, s = R.free_surface_bore(old.q_grade, old.init_depth, 1.0)
    assert y1 == pytest.approx(0.692, abs=1e-3) and s == pytest.approx(4.27, abs=1e-2)
    assert R.filling_bore_threshold(old.init_depth, 1.0) == pytest.approx(4.22, abs=1e-2)


def test_bore_head_momentum_balance_with_moving_water_ahead():
    q1, q0, y0, d = C.RS_Q1, C.RS_Q0, C.RS_YN, 1.0
    a_full, _ = analytic.circle_full(d)
    a0 = analytic.circle_area(y0, d)
    w = R.filling_front_speed(q1, q0, a_full, a0)
    hp = R.filling_bore_head(q1, q0, y0, d)
    # fixed-frame momentum: w (Q1 - Q0) = Q1^2/Af - Q0^2/A0 + g (I_f + Af hp - I0)
    lhs = w * (q1 - q0)
    rhs = (q1 * q1 / a_full - q0 * q0 / a0 + G * (
        R.circle_first_moment(d, d) + a_full * hp - R.circle_first_moment(y0, d)))
    assert lhs == pytest.approx(rhs, rel=1e-10)


def test_normal_depth_reproduces_the_discharge():
    for q, s0 in ((C.RS_Q0, C.RS_S0), (C.DP_Q, C.DP_S0)):
        y = R.circle_normal_depth(q, 0.013, 1.0, s0)
        assert R.manning_flow(analytic.circle_area(y, 1.0),
                              R.circle_hydraulic_radius(y, 1.0), 0.013, s0) == pytest.approx(q, rel=1e-10)
    with pytest.raises(ValueError):
        R.circle_normal_depth(5.0, 0.013, 1.0, 0.002)


def test_hydraulic_radius_limits():
    assert R.circle_hydraulic_radius(1.0, 1.0) == pytest.approx(0.25, rel=1e-12)
    assert R.circle_hydraulic_radius(0.5, 1.0) == pytest.approx(0.25, rel=1e-12)


# ── depressurization ────────────────────────────────────────────────────────
def test_pressurized_length_is_where_the_grade_line_meets_the_crown():
    stage = 1.5
    lp = R.pressurized_length(stage, C.DP_D, C.DP_S0, C.DP_SF, C.DP_L)
    assert 0.0 < lp < C.DP_L
    head_at_front = stage + C.DP_SF * lp
    crown_at_front = C.DP_D + C.DP_S0 * lp
    assert head_at_front == pytest.approx(crown_at_front, rel=1e-13)
    # just below the front the pipe is surcharged, just above it is not
    assert stage + C.DP_SF * (lp - 1) > C.DP_D + C.DP_S0 * (lp - 1)


def test_pressurized_length_clamps_and_rejects_a_pipe_that_cannot_relieve():
    assert R.pressurized_length(0.8, 1.0, 0.002, 0.0006, 600.0) == 0.0
    assert R.pressurized_length(9.0, 1.0, 0.002, 0.0006, 600.0) == 600.0
    with pytest.raises(ValueError):
        R.pressurized_length(2.0, 1.0, 0.002, 0.003, 600.0)


def test_depressurization_case_is_subcritical_slow_and_spans_the_pipe():
    assert C.DP_FR < 0.8
    assert C.DP_EPS < 0.02
    rows = C._depressurization().rows
    assert rows[0][3] == 0.0 and rows[-1][3] == pytest.approx(C.DP_L)
    xs = [r[3] for r in rows]
    assert xs == sorted(xs)
    assert C.DP_SF == pytest.approx(analytic.friction_slope(C.DP_Q, C.DP_N, C.DP_D), rel=1e-12)


# ── closed rectangle ────────────────────────────────────────────────────────
def test_rect_closed_geometry_and_friction_slope():
    a, r = R.rect_closed_full(1.2, 0.8)
    assert a == pytest.approx(0.96) and r == pytest.approx(0.96 / 4.0)
    # a square of side D has the hydraulic radius of a circle of diameter D
    _, r_sq = R.rect_closed_full(1.0, 1.0)
    assert r_sq == pytest.approx(analytic.circle_full(1.0)[1])
    # Manning at the friction slope returns the discharge
    assert R.manning_flow(a, r, C.RC_N, C.RC_SF) == pytest.approx(C.RC_Q, rel=1e-12)


def test_rect_grade_line_is_straight_and_ends_at_the_stage():
    rows = C._rect_hgl().rows
    assert rows[-1] == (C.RC_L, C.RC_STAGE)
    drops = {round(a[1] - b[1], 12) for a, b in zip(rows, rows[1:])}
    assert len(drops) == 1 and drops.pop() == pytest.approx(C.RC_SF * C.RC_DX, rel=1e-9)
    assert rows[0][1] > C.RC_H          # pressurized over the whole length


# ── registry and committed files ────────────────────────────────────────────
def test_committed_case_folders_match_the_registry():
    assert C.gen_refs(check=True) == []


def test_literature_cases_do_not_shadow_the_engine_run_cases():
    assert not {c.id for c in C.CASES} & {c.id for c in cases.CASES}
    assert all(c.solvers == tuple(s.id for s in solvers.SOLVERS) for c in C.CASES)
    assert {"dw-legacy", "dw", "dw-slot", "fv"} <= set(C.SOLVER_COLUMNS)


def test_planned_cases_carry_no_reference_table():
    planned = [c for c in C.CASES if c.status == refkit.STATUS_PLANNED]
    assert {c.id for c in planned} == {"trajkovic-1999-lab", "aureli-2015-lab"}
    for c in planned:
        assert c.table is None and not c.parameters and not c.formulas
        assert not (config.CASES_DIR / c.id / "reference.csv").exists()


def test_deck_ready_case_builds_for_every_solver_column():
    for case in C.DECK_READY:
        for solver in solvers.SOLVERS:
            inp = gen.build_inp(case, solver)
            assert "[CONDUITS]" in inp and "CIRCULAR" in inp
            assert f"FLOW_ROUTING           {solver.flow_routing}" in inp
