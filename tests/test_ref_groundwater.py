"""Closed-form references of the groundwater suite (no engine).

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

from suites.analytical import refkit                                   # noqa: E402
from suites.analytical.groundwater import cases as C, references as R  # noqa: E402

DAY = 86400.0


def _trapz(y, x):
    y, x = np.asarray(y, float), np.asarray(x, float)
    return float(np.sum(0.5 * (y[1:] + y[:-1]) * np.diff(x)))


# ── exponential integral ────────────────────────────────────────────────────
@pytest.mark.parametrize("x", [1e-6, 1e-3, 0.1, 0.5, 1.0, 1.0000001, 2.0, 5.0, 20.0])
def test_exp1_matches_quadrature(x):
    # E1(x) = integral over w from ln x of exp(-exp(w)) dw  (substitution y = exp(w))
    w = np.linspace(math.log(x), math.log(x + 60.0), 400001)
    numeric = _trapz(np.exp(-np.exp(w)), w)
    assert R.exp1(x) == pytest.approx(numeric, rel=1e-8)


def test_exp1_known_value_and_continuity_at_the_switch():
    assert R.exp1(1.0) == pytest.approx(0.21938393439552029, rel=1e-13)
    assert R.exp1(1.0 + 1e-12) == pytest.approx(R.exp1(1.0), rel=1e-10)


@pytest.mark.parametrize("x", [0.01, 0.3, 0.999, 1.5, 7.0])
def test_exp1_derivative(x):
    h = 1e-5 * x
    numeric = (R.exp1(x + h) - R.exp1(x - h)) / (2 * h)
    assert numeric == pytest.approx(-math.exp(-x) / x, rel=1e-7)


def test_exp1_rejects_nonpositive():
    with pytest.raises(ValueError):
        R.exp1(0.0)


# ── Theis ───────────────────────────────────────────────────────────────────
def test_theis_satisfies_the_radial_diffusion_equation():
    q, T, S = C.TH_Q, C.TH_T, C.TH_SY
    for r in (15.0, 60.0, 150.0):
        for t in (1.0 * DAY, 6.0 * DAY):
            dr, dt = 1e-3 * r, 1e-4 * t
            s = lambda rr, tt: R.theis_drawdown(q, T, S, rr, tt)
            s_t = (s(r, t + dt) - s(r, t - dt)) / (2 * dt)
            s_r = (s(r + dr, t) - s(r - dr, t)) / (2 * dr)
            s_rr = (s(r + dr, t) - 2 * s(r, t) + s(r - dr, t)) / dr ** 2
            assert S * s_t == pytest.approx(T * (s_rr + s_r / r), rel=2e-5)


def test_theis_flow_towards_the_well_equals_the_discharge():
    # 2 pi r T ds/dr -> -Q as r -> 0
    q, T, S, t = C.TH_Q, C.TH_T, C.TH_SY, 2 * DAY
    r, dr = 0.05, 1e-5
    slope = (R.theis_drawdown(q, T, S, r + dr, t) - R.theis_drawdown(q, T, S, r - dr, t)) / (2 * dr)
    assert -2 * math.pi * r * T * slope == pytest.approx(q, rel=1e-5)


def test_theis_storage_depletion_equals_the_volume_pumped():
    q, T, S, t = C.TH_Q, C.TH_T, C.TH_SY, 3 * DAY
    # integral of S s 2 pi r dr with r = exp(w), to resolve the logarithmic core
    w = np.linspace(math.log(1e-4), math.log(5000.0), 6001)
    r = np.exp(w)
    s = np.array([R.theis_drawdown(q, T, S, float(x), t) for x in r])
    released = _trapz(S * s * 2 * math.pi * r * r, w)
    assert released == pytest.approx(R.theis_volume_removed(q, t), rel=1e-5)


def test_theis_agrees_with_its_late_time_series():
    q, T, S = C.TH_Q, C.TH_T, C.TH_SY
    r, t = 10.0, 10 * DAY
    u = R.theis_u(r, t, T, S)
    assert u < 2e-3
    exact = R.theis_drawdown(q, T, S, r, t)
    assert R.theis_late_time(q, T, S, r, t) == pytest.approx(exact, rel=2 * u)


def test_theis_similarity_and_linearity():
    q, T, S = C.TH_Q, C.TH_T, C.TH_SY
    a = R.theis_drawdown(q, T, S, 30.0, 1 * DAY)
    assert R.theis_drawdown(q, T, S, 60.0, 4 * DAY) == pytest.approx(a, rel=1e-13)
    assert R.theis_drawdown(3 * q, T, S, 30.0, 1 * DAY) == pytest.approx(3 * a, rel=1e-13)
    assert R.theis_drawdown(q, T, S, 30.0, 0.0) == 0.0


def test_theis_case_stays_in_the_small_drawdown_range():
    rows = C._theis().rows
    assert max(r[3] for r in rows) < 0.02 * C.TH_B
    assert R.theis_drawdown(C.TH_Q, C.TH_T, C.TH_SY, C.TH_RMAX, C.TH_DAYS[-1] * DAY) < 1e-8
    # drawdown grows in time and falls with distance
    by = {(r[0], r[1]): r[3] for r in rows}
    assert by[(10.0, 10.0)] > by[(1.0, 10.0)] > by[(1.0, 50.0)] > by[(1.0, 200.0)]


# ── Dupuit ──────────────────────────────────────────────────────────────────
ARGS = (C.DU_H1, C.DU_H2, C.DU_L, C.DU_N, C.DU_K)


def test_dupuit_boundary_values():
    assert R.dupuit_head(0.0, *ARGS) == pytest.approx(C.DU_H1, rel=1e-15)
    assert R.dupuit_head(C.DU_L, *ARGS) == pytest.approx(C.DU_H2, rel=1e-15)


@pytest.mark.parametrize("x", [5.0, 50.0, 120.0, 195.0])
def test_dupuit_satisfies_the_steady_equation(x):
    dx = 0.01
    flux = lambda xx: -C.DU_K * R.dupuit_head(xx, *ARGS) * (
        R.dupuit_head(xx + dx, *ARGS) - R.dupuit_head(xx - dx, *ARGS)) / (2 * dx)
    # d(flux)/dx = N, and flux equals the closed form
    assert (flux(x + 1.0) - flux(x - 1.0)) / 2.0 == pytest.approx(C.DU_N, rel=1e-6)
    assert flux(x) == pytest.approx(R.dupuit_flow(x, *ARGS), rel=1e-6, abs=1e-12)


def test_dupuit_water_balance_and_crest():
    q0 = R.dupuit_flow(0.0, *ARGS)
    ql = R.dupuit_flow(C.DU_L, *ARGS)
    assert ql - q0 == pytest.approx(C.DU_N * C.DU_L, rel=1e-13)
    assert q0 < 0.0 < ql                       # water leaves through both ends
    xd = R.dupuit_divide(*ARGS)
    assert xd == pytest.approx(50.0)
    assert R.dupuit_flow(xd, *ARGS) == pytest.approx(0.0, abs=1e-18)
    heads = [R.dupuit_head(x, *ARGS) for x in np.linspace(0, C.DU_L, 2001)]
    assert max(heads) == pytest.approx(R.dupuit_head(xd, *ARGS), rel=1e-9)


def test_dupuit_without_recharge_is_the_classical_parabola():
    h = R.dupuit_head(80.0, 6.0, 4.0, 200.0, 0.0, 1e-4)
    assert h * h == pytest.approx(36.0 - 20.0 * 80.0 / 200.0, rel=1e-14)
    assert R.dupuit_flow(80.0, 6.0, 4.0, 200.0, 0.0, 1e-4) == pytest.approx(
        1e-4 * 20.0 / 400.0, rel=1e-14)
    assert R.dupuit_divide(6.0, 4.0, 200.0, 0.0, 1e-4) is None


def test_dupuit_symmetric_mound():
    # equal heads: crest at mid-span, h_max^2 = h1^2 + N L^2 / (4 K)
    h1, L, N, K = 3.0, 100.0, 2e-7, 1e-4
    assert R.dupuit_divide(h1, h1, L, N, K) == pytest.approx(50.0)
    assert R.dupuit_head(50.0, h1, h1, L, N, K) ** 2 == pytest.approx(
        h1 * h1 + N * L * L / (4 * K), rel=1e-14)
    # crest outside the strip when recharge is too small to turn the flow
    assert R.dupuit_divide(6.0, 4.0, 200.0, 2e-8, 1e-4) is None


# ── Boussinesq ──────────────────────────────────────────────────────────────
def test_beta_function_and_constants():
    # B(2/3, 1/2) by quadrature of 3 * integral of s / sqrt(1 - s^3), s = 1 - w^2
    w = np.linspace(0.0, 1.0, 200001)
    s = 1.0 - w * w
    integrand = s * 2.0 * w / np.sqrt(np.maximum(1.0 - s ** 3, 1e-300))
    integrand[0] = 2.0 / math.sqrt(3.0)        # limit as w -> 0
    assert 3.0 * _trapz(integrand, w) == pytest.approx(R.BETA_23_12, rel=1e-8)
    assert R.BETA_23_12 == pytest.approx(2.5871, abs=5e-5)
    assert R.BOUSSINESQ_C == pytest.approx(1.1155, abs=5e-5)
    assert R.BOUSSINESQ_Q == pytest.approx(0.8624, abs=5e-5)
    assert R.BOUSSINESQ_MEAN == pytest.approx(0.7731, abs=5e-5)


def test_shape_end_values_and_inverse():
    assert R.boussinesq_xi(1.0) == pytest.approx(1.0, rel=1e-12)
    assert R.boussinesq_shape(0.0) == 0.0 and R.boussinesq_shape(1.0) == 1.0
    for xi in (0.01, 0.2, 0.5, 0.9, 0.999):
        assert R.boussinesq_xi(R.boussinesq_shape(xi)) == pytest.approx(xi, rel=1e-10)
    # near the channel phi^2 / 2 = sqrt(2 c / 3) xi
    xi = 1e-4
    assert R.boussinesq_shape(xi) ** 2 / 2 == pytest.approx(R.BOUSSINESQ_Q * xi, rel=1e-3)


@pytest.mark.parametrize("xi", [0.1, 0.3, 0.6, 0.85])
def test_shape_satisfies_its_ordinary_differential_equation(xi):
    d = 1e-4
    phi = R.boussinesq_shape
    p = lambda z: phi(z) * (phi(z + d) - phi(z - d)) / (2 * d)       # phi phi'
    lhs = (p(xi + 10 * d) - p(xi - 10 * d)) / (20 * d)               # (phi phi')'
    assert lhs == pytest.approx(-R.BOUSSINESQ_C * phi(xi), rel=1e-4)
    # first integral
    assert p(xi) == pytest.approx(R.BOUSSINESQ_Q * math.sqrt(1 - phi(xi) ** 3), rel=1e-5)


def test_shape_mean_matches_the_closed_form():
    # integrate phi over xi using xi as a function of phi (smooth end at phi = 0)
    phis = np.linspace(0.0, 1.0, 4001)
    xis = np.array([R.boussinesq_xi(float(p)) for p in phis])
    assert _trapz(phis, xis) == pytest.approx(R.BOUSSINESQ_MEAN, rel=2e-5)


def test_boussinesq_head_satisfies_the_nonlinear_equation():
    k, d0, f, b = C.BQ_K, C.BQ_D, C.BQ_F, C.BQ_B
    h = lambda x, t: R.boussinesq_head(x, t, k, d0, f, b)
    for x in (20.0, 55.0, 80.0):
        for t in (0.0, 40 * DAY):
            dx, dt = 0.02, 50.0
            flux = lambda xx: k * h(xx, t) * (h(xx + dx, t) - h(xx - dx, t)) / (2 * dx)
            rhs = (flux(x + 10 * dx) - flux(x - 10 * dx)) / (20 * dx)
            lhs = f * (h(x, t + dt) - h(x, max(t - dt, 0.0))) / (dt + min(dt, t))
            assert lhs == pytest.approx(rhs, rel=2e-3)


def test_boussinesq_outflow_storage_and_recession_relation():
    k, d0, f, b = C.BQ_K, C.BQ_D, C.BQ_F, C.BQ_B
    for t in (0.0, 10 * DAY, 90 * DAY):
        dt = 10.0
        ds = (R.boussinesq_storage(t + dt, k, d0, f, b)
              - R.boussinesq_storage(max(t - dt, 0.0), k, d0, f, b)) / (dt + min(dt, t))
        q = R.boussinesq_outflow(t, k, d0, f, b)
        assert -ds == pytest.approx(q, rel=1e-4)
        dq = (R.boussinesq_outflow(t + dt, k, d0, f, b)
              - R.boussinesq_outflow(max(t - dt, 0.0), k, d0, f, b)) / (dt + min(dt, t))
        assert -dq == pytest.approx(
            R.boussinesq_recession_constant(k, f, b) * q ** 1.5, rel=1e-4)
    # total drainable water equals the outflow integrated to infinity: q0 / a
    a = R.boussinesq_rate(k, d0, f, b)
    assert R.boussinesq_storage(0.0, k, d0, f, b) == pytest.approx(
        R.boussinesq_outflow(0.0, k, d0, f, b) / a, rel=1e-12)


def test_boussinesq_recession_constants_quoted_in_the_docs():
    assert 2 * R.BOUSSINESQ_C / math.sqrt(R.BOUSSINESQ_Q) == pytest.approx(2.4025, abs=5e-5)
    assert 4 * R.BOUSSINESQ_C / math.sqrt(R.BOUSSINESQ_Q) == pytest.approx(4.805, abs=5e-4)


# ── step head ───────────────────────────────────────────────────────────────
def test_step_head_satisfies_the_diffusion_equation_and_boundaries():
    h0, dh, T, S = C.ST_B, C.ST_DH, C.ST_T, C.ST_SY
    h = lambda x, t: R.step_head(x, t, h0, dh, T, S)
    for x in (30.0, 120.0, 300.0):
        for t in (2 * DAY, 15 * DAY):
            dx, dt = 0.05, 20.0
            h_t = (h(x, t + dt) - h(x, t - dt)) / (2 * dt)
            h_xx = (h(x + dx, t) - 2 * h(x, t) + h(x - dx, t)) / dx ** 2
            assert S * h_t == pytest.approx(T * h_xx, rel=1e-4)
    assert h(0.0, 5 * DAY) == pytest.approx(h0 + dh, rel=1e-15)
    assert h(C.ST_LMIN, 20 * DAY) - h0 < 1e-8 * dh
    assert h(50.0, 0.0) == h0


def test_step_inflow_is_the_boundary_gradient_and_the_storage_gain():
    h0, dh, T, S = C.ST_B, C.ST_DH, C.ST_T, C.ST_SY
    t = 5 * DAY
    dx = 1e-3
    grad = (R.step_head(dx, t, h0, dh, T, S) - R.step_head(0.0, t, h0, dh, T, S)) / dx
    assert -T * grad == pytest.approx(R.step_inflow(t, dh, T, S), rel=1e-5)
    x = np.linspace(0.0, 3000.0, 300001)
    stored = S * _trapz([R.step_head(float(v), t, h0, dh, T, S) - h0 for v in x], x)
    assert stored == pytest.approx(R.step_volume(t, dh, T, S), rel=1e-8)
    dt = 1.0
    rate = (R.step_volume(t + dt, dh, T, S) - R.step_volume(t - dt, dh, T, S)) / (2 * dt)
    assert rate == pytest.approx(R.step_inflow(t, dh, T, S), rel=1e-9)


def test_step_is_a_small_fraction_of_the_saturated_thickness():
    assert C.ST_DH / C.ST_B <= 0.01


# ── sorbing front ───────────────────────────────────────────────────────────
def test_retardation_factor_follows_from_the_engines_sorption_relation():
    theta, rho_b, v_bulk = C.SF_N, C.SF_RHO_B, 7.0
    for r_want, kd in zip(C.SF_R, C.SF_KD):
        r = R.retardation_factor(kd, rho_b, theta)
        assert r == pytest.approx(r_want, rel=1e-14)
        # engine relation: C = M / (V_water + Kd rho_bulk V_bulk)
        conc = 0.4
        mass = conc * (theta * v_bulk + kd * rho_b * v_bulk)
        assert mass == pytest.approx(r * theta * v_bulk * conc, rel=1e-14)
        # sorbed over dissolved mass is R - 1
        assert (mass - conc * theta * v_bulk) / (conc * theta * v_bulk) == pytest.approx(
            r - 1.0, abs=1e-13)
    # the manual's form with grain density, R_f = 1 + (1 - n) rho_s Kd / n
    rho_s = rho_b / (1.0 - theta)
    assert R.retardation_factor(C.SF_KD[2], rho_b, theta) == pytest.approx(
        1.0 + (1.0 - theta) / theta * rho_s * C.SF_KD[2], rel=1e-14)
    assert rho_s == pytest.approx(2650.0)          # quartz grains


def test_sorbing_front_without_sorption_is_ogata_banks():
    from suites.analytical.transport import references as T
    for x in (0.0, 3.0, 17.28, 40.0, 110.0):
        for days in C.SF_DAYS:
            assert R.sorbing_front(x, days * DAY, C.SF_V, C.SF_D, 1.0) == T.ogata_banks(
                x, days * DAY, C.SF_V, C.SF_D)


def _front_direct(x, t, v, d, r):
    """The retarded solution written out, not through the transport suite."""
    root = 2.0 * math.sqrt(d * r * t)
    return 0.5 * (math.erfc((r * x - v * t) / root)
                  + math.exp(v * x / d) * math.erfc((r * x + v * t) / root))


@pytest.mark.parametrize("r", C.SF_R)
def test_sorbing_front_matches_the_formula_in_the_definition(r):
    for x in (0.0, 2.5, 10.0, 25.0, 45.0):
        for days in C.SF_DAYS:
            assert R.sorbing_front(x, days * DAY, C.SF_V, C.SF_D, r) == pytest.approx(
                _front_direct(x, days * DAY, C.SF_V, C.SF_D, r), rel=1e-10, abs=1e-300)


@pytest.mark.parametrize("r", C.SF_R)
def test_sorbing_front_satisfies_the_retarded_equation(r):
    v, d = C.SF_V, C.SF_D
    c = lambda x, t: R.sorbing_front(x, t, v, d, r)
    for days in (20.0, 60.0):
        t = days * DAY
        front = v * t / r
        for x in (0.6 * front, front, 1.5 * front):
            dx, dt = 0.02, 1e-4 * t
            c_t = (c(x, t + dt) - c(x, t - dt)) / (2 * dt)
            c_x = (c(x + dx, t) - c(x - dx, t)) / (2 * dx)
            c_xx = (c(x + dx, t) - 2 * c(x, t) + c(x - dx, t)) / dx ** 2
            assert r * c_t == pytest.approx(-v * c_x + d * c_xx, rel=2e-4)
    assert c(0.0, DAY) == 1.0 and c(0.0, 60 * DAY) == 1.0
    assert c(5.0, 1e-6) == 0.0                               # clean column at the start
    assert c(1.0e4, 60 * DAY) == 0.0


@pytest.mark.parametrize("r", C.SF_R)
def test_sorbing_front_mass_in_the_strip_equals_the_inlet_flux(r):
    v, d, theta = C.SF_V, C.SF_D, C.SF_N
    for days in C.SF_DAYS:
        t = days * DAY
        xs = np.linspace(0.0, 400.0, 160001)
        stored = R.sorbing_front_total_mass(
            _trapz([R.sorbing_front(float(x), t, v, d, r) for x in xs], xs), theta, r)
        # inlet flux per unit area and C0: theta (v C - D dC/dx) at x = 0, integrated in
        # time. dC/dx at the inlet is -R / sqrt(pi D R t) exp(-v^2 t / (4 D R)) plus
        # (v / 2D) erfc(v t / (2 sqrt(D R t))) (differentiating the definition's formula);
        # checked against a one-sided difference before use.
        def slope(s):
            root = math.sqrt(d * r * s)
            return (-r / (math.sqrt(math.pi) * root) * math.exp(-v * v * s / (4 * d * r))
                    + v / (2 * d) * math.erfc(v * s / (2 * root)))

        h = 1e-4
        fd = (-3 * 1.0 + 4 * R.sorbing_front(h, t, v, d, r)
              - R.sorbing_front(2 * h, t, v, d, r)) / (2 * h)
        assert slope(t) == pytest.approx(fd, rel=1e-5)
        # the flux has an integrable t^-1/2 start: integrate in u = sqrt(time)
        us = np.linspace(0.0, math.sqrt(t), 200001)[1:]
        flux = [theta * (v - d * slope(float(u * u))) * 2.0 * u for u in us]
        entered = _trapz([flux[0]] + flux, np.concatenate(([0.0], us)))
        assert stored == pytest.approx(entered, rel=2e-5)
        # the solute is behind where the water has got to
        assert stored > theta * v * t                        # dispersion adds to advection
        assert stored < 1.6 * theta * v * t


def test_retarded_front_is_the_conservative_one_seen_later():
    v, d = C.SF_V, C.SF_D
    for r in (2.0, 5.0):
        for x in (2.0, 8.0, 20.0):
            for days in C.SF_DAYS:
                assert R.sorbing_front(x, days * DAY, v, d, r) == pytest.approx(
                    R.sorbing_front(x, days * DAY / r, v, d, 1.0), rel=1e-12, abs=1e-300)


def test_sorbing_front_table():
    t = C._sorbing_front()
    assert t.columns == ("t_days", "x_m", "c_over_c0_r1", "c_over_c0_r2", "c_over_c0_r5",
                         "c_flux_inlet_over_c0_r1", "c_flux_inlet_over_c0_r2",
                         "c_flux_inlet_over_c0_r5")
    assert len(t.rows) == len(C.SF_DAYS) * (int(C.SF_L / C.SF_DX) + 1)
    for row in t.rows:
        assert 0.0 <= row[4] <= row[3] <= row[2] <= 1.0      # more sorption, further behind
        assert 0.0 <= row[7] <= row[6] <= row[5] <= 1.0
        for fixed, flux in zip(row[2:5], row[5:8]):          # the flux inlet is behind
            assert flux <= fixed + 1e-12
    for days in C.SF_DAYS:
        rows = [r for r in t.rows if r[0] == days]
        assert rows[0][1:5] == (0.0, 1.0, 1.0, 1.0)
        assert all(0.9 < c < 1.0 for c in rows[0][5:8])      # below C0 at a flux inlet
        for col, r in zip((2, 3, 4), C.SF_R):
            assert all(a[col] >= b[col] for a, b in zip(rows, rows[1:]))
            # where C / C0 = 0.5: just ahead of v t / R, by under one dispersivity
            xs, cs = [q[1] for q in rows], [q[col] for q in rows]
            i = next(k for k, c in enumerate(cs) if c < 0.5)
            x_half = xs[i - 1] + (cs[i - 1] - 0.5) / (cs[i - 1] - cs[i]) * (xs[i] - xs[i - 1])
            front = C.SF_V * days * DAY / r
            assert front < x_half < front + 1.5 * C.SF_ALPHA_L
        # the outflow end of the strip is still clean, as the definition claims
        assert rows[-1][1] == C.SF_L and rows[-1][2] < 1e-4
    # the strip's thickness varies by under 1 % (definition): gradient times length
    assert C.SF_GRAD * C.SF_L / C.SF_B < 0.01
    assert C.SF_K * C.SF_GRAD / C.SF_N == pytest.approx(C.SF_V)


# ── registry and committed files ────────────────────────────────────────────
def test_committed_case_folders_match_the_registry():
    assert C.gen_refs(check=True) == []


def test_planned_case_carries_no_numbers():
    planned = [c for c in C.CASES if c.status == refkit.STATUS_PLANNED]
    assert [c.id for c in planned] == ["vauclin-1979-recharge"]
    assert planned[0].table is None and not planned[0].parameters
    assert not (C.CASES_DIR / planned[0].id / "reference.csv").exists()
