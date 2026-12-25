"""Reference statistics of the Lagrangian transport cases (no engine).

The closed forms are checked by simulation with seeded generators: a correct
random walk must pass each criterion and a deliberately wrong one must fail.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from suites.analytical.transport import cases as C, particles as P  # noqa: E402


# ── quantiles ───────────────────────────────────────────────────────────────
def test_normal_quantile_known_values():
    assert P.normal_quantile(0.5) == pytest.approx(0.0, abs=1e-12)
    assert P.normal_quantile(0.975) == pytest.approx(1.959963984540054, rel=1e-12)
    assert P.normal_cdf(P.normal_quantile(0.999)) == pytest.approx(0.999, rel=1e-13)
    with pytest.raises(ValueError):
        P.normal_quantile(1.0)


def test_chi_square_quantile_against_tabulated_values():
    # standard table values
    for p, dof, exact in ((0.95, 10, 18.307), (0.99, 20, 37.566), (0.999, 19, 43.820)):
        assert P.chi_square_quantile(p, dof) == pytest.approx(exact, rel=5e-3)


def test_chi_square_limit_false_rejection_rate_by_simulation():
    rng = np.random.default_rng(20261222)
    bins, n, trials = C.WM_BINS, 5000, 20000
    counts = rng.multinomial(n, [1.0 / bins] * bins, size=trials)
    stat = ((counts - n / bins) ** 2 / (n / bins)).sum(axis=1)
    rate = float((stat > P.well_mixed_limit(bins, 0.99)).mean())
    assert 0.007 < rate < 0.013                 # nominal 0.01
    assert P.chi_square_statistic(counts[0], [1.0 / bins] * bins) == pytest.approx(stat[0])


# ── cloud moments ───────────────────────────────────────────────────────────
def _walk_cloud(rng, n, t, steps):
    """Euler random walk in uniform flow: drift plus sqrt(2 D dt) steps."""
    dt = t / steps
    x = np.zeros(n)
    y = np.zeros(n)
    for _ in range(steps):
        x += C.PS_U * dt + math.sqrt(2 * C.PS_DL * dt) * rng.standard_normal(n)
        y += math.sqrt(2 * C.PS_DT * dt) * rng.standard_normal(n)
    return x, y


def test_random_walk_cloud_passes_the_tabulated_limits():
    rng = np.random.default_rng(7)
    t, n = 600.0, 10000
    x, y = _walk_cloud(rng, n, t, 60)
    m = P.cloud_moments(t, C.PS_U, 0.0, C.PS_DL, C.PS_DT)
    tol = P.cloud_tolerances(n, t, C.PS_DL, C.PS_DT)
    assert abs(x.mean() - m["mean_x"]) < tol["mean_x"]
    assert abs(y.mean() - m["mean_y"]) < tol["mean_y"]
    assert abs(x.var(ddof=1) - m["var_x"]) < tol["var_x"]
    assert abs(y.var(ddof=1) - m["var_y"]) < tol["var_y"]
    assert abs(np.cov(x, y)[0, 1]) < tol["cov_xy"]


def test_cloud_limits_have_the_stated_pass_rate():
    # sample the exact Gaussian many times; each moment should pass ~99.7 %
    rng = np.random.default_rng(11)
    t, n, trials = 200.0, 2000, 4000
    sx, sy = math.sqrt(2 * C.PS_DL * t), math.sqrt(2 * C.PS_DT * t)
    tol = P.cloud_tolerances(n, t, C.PS_DL, C.PS_DT)
    x = C.PS_U * t + sx * rng.standard_normal((trials, n))
    y = sy * rng.standard_normal((trials, n))
    rates = {
        "mean_x": (np.abs(x.mean(axis=1) - C.PS_U * t) < tol["mean_x"]).mean(),
        "var_x": (np.abs(x.var(axis=1, ddof=1) - sx * sx) < tol["var_x"]).mean(),
        "var_y": (np.abs(y.var(axis=1, ddof=1) - sy * sy) < tol["var_y"]).mean(),
        "cov_xy": (np.abs(((x - x.mean(axis=1, keepdims=True))
                           * (y - y.mean(axis=1, keepdims=True))).sum(axis=1) / (n - 1))
                   < tol["cov_xy"]).mean(),
    }
    for name, rate in rates.items():
        assert 0.992 < rate <= 1.0, (name, rate)


def test_cloud_limits_reject_a_wrong_diffusivity():
    rng = np.random.default_rng(3)
    t, n = 600.0, 10000
    x = C.PS_U * t + math.sqrt(2 * 1.2 * C.PS_DL * t) * rng.standard_normal(n)   # 20 % too much
    tol = P.cloud_tolerances(n, t, C.PS_DL, C.PS_DT)
    assert abs(x.var(ddof=1) - 2 * C.PS_DL * t) > tol["var_x"]


def test_cloud_tolerances_shrink_as_root_n():
    a = P.cloud_tolerances(1000, 200.0, 1.0, 0.1)
    b = P.cloud_tolerances(100000, 200.0, 1.0, 0.1)
    assert a["mean_x"] / b["mean_x"] == pytest.approx(10.0, rel=1e-12)
    assert a["var_x"] / b["var_x"] == pytest.approx(math.sqrt(99999 / 999), rel=1e-12)


# ── well-mixed condition ────────────────────────────────────────────────────
def _closed_channel_walk(rng, n, corrected):
    k0, a, length, dt = C.WM_K0, C.WM_A, C.WM_L, C.WM_DT
    w = 2 * math.pi / length
    x = rng.uniform(0.0, length, n)
    for _ in range(int(C.WM_T / dt)):
        k = k0 * (1 + a * np.cos(w * x))
        step = np.sqrt(2 * k * dt) * rng.standard_normal(n)
        if corrected:
            step += -k0 * a * w * np.sin(w * x) * dt
        x = x + step
        x = np.abs(x)                                   # reflect at 0
        x = length - np.abs(length - x)                 # reflect at L
    return np.histogram(x, bins=C.WM_BINS, range=(0.0, length))[0]


def test_corrected_walk_passes_and_naive_walk_fails_the_criterion():
    uniform = [1.0 / C.WM_BINS] * C.WM_BINS
    good = _closed_channel_walk(np.random.default_rng(1987), 20000, corrected=True)
    bad = _closed_channel_walk(np.random.default_rng(1987), 20000, corrected=False)
    assert P.chi_square_statistic(good, uniform) < C.WM_LIMIT
    assert P.chi_square_statistic(bad, uniform) > 10 * C.WM_LIMIT
    # the naive walk has moved towards its 1/K steady state: fewer particles
    # where mixing is strong (the ends), more where it is weak (the middle)
    naive = [r[5] for r in C._well_mixed().rows]
    assert bad[:3].sum() < good[:3].sum() and bad[9:11].sum() > good[9:11].sum()
    assert np.corrcoef(bad, naive)[0, 1] > 0.9


def test_naive_walk_fractions_are_a_distribution_proportional_to_inverse_k():
    rows = C._well_mixed().rows
    assert sum(r[4] for r in rows) == pytest.approx(1.0, rel=1e-13)
    assert sum(r[5] for r in rows) == pytest.approx(1.0, rel=1e-13)
    # compare with direct quadrature of 1 / K over each bin
    total = C.WM_L / (C.WM_K0 * math.sqrt(1 - C.WM_A ** 2))
    for _, a, b, _, _, frac in rows:
        xs = np.linspace(a, b, 2001)
        inv = 1.0 / np.array([P.diffusivity(float(x), C.WM_K0, C.WM_A, C.WM_L) for x in xs])
        numeric = float(np.sum(0.5 * (inv[1:] + inv[:-1]) * np.diff(xs))) / total
        assert frac == pytest.approx(numeric, rel=1e-6)
    # symmetric about mid-channel
    assert rows[0][5] == pytest.approx(rows[-1][5], rel=1e-12)


def test_diffusivity_profile_has_no_gradient_at_the_walls():
    for x in (0.0, C.WM_L):
        assert P.diffusivity_gradient(x, C.WM_K0, C.WM_A, C.WM_L) == pytest.approx(0.0, abs=1e-15)
    h = 1e-4
    x = 37.0
    numeric = (P.diffusivity(x + h, C.WM_K0, C.WM_A, C.WM_L)
               - P.diffusivity(x - h, C.WM_K0, C.WM_A, C.WM_L)) / (2 * h)
    assert P.diffusivity_gradient(x, C.WM_K0, C.WM_A, C.WM_L) == pytest.approx(numeric, rel=1e-8)
    assert C.WM_DT < 0.01 * P.visser_time_step(C.WM_K0, C.WM_A, C.WM_L)


# ── sampling error ──────────────────────────────────────────────────────────
def test_count_error_matches_simulation_and_scales_as_inverse_root_n():
    rng = np.random.default_rng(5)
    p = 0.05
    ns = (100, 1000, 10000, 100000)
    measured = []
    for n in ns:
        counts = rng.binomial(n, p, size=20000)
        rel = counts.std(ddof=1) / (n * p)
        assert rel == pytest.approx(P.count_relative_error(n, p), rel=0.03)
        measured.append(rel)
    slope = np.polyfit(np.log(ns), np.log(measured), 1)[0]
    assert slope == pytest.approx(-0.5, abs=0.01)


def test_particles_for_error_inverts_the_error_formula():
    for p in C.SE_P:
        n = P.particles_for_error(p, 0.05)
        assert P.count_relative_error(n, p) <= 0.05 < P.count_relative_error(n - 1, p)


# ── solid-body rotation ─────────────────────────────────────────────────────
def _integrate(scheme, steps):
    """One revolution of dz/dt = i omega z by explicit stepping, in real arithmetic."""
    w = C.RH_OMEGA
    dt = C.RH_PERIOD / steps
    f = lambda q: np.array([-w * q[1], w * q[0]])
    q = np.array([C.RH_X0, C.RH_Y0])
    angle, prev = 0.0, math.atan2(q[1], q[0])
    for _ in range(steps):
        if scheme == "euler":
            q = q + dt * f(q)
        elif scheme == "midpoint":
            q = q + dt * f(q + 0.5 * dt * f(q))
        else:
            k1 = f(q); k2 = f(q + 0.5 * dt * k1); k3 = f(q + 0.5 * dt * k2); k4 = f(q + dt * k3)
            q = q + dt / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
        now = math.atan2(q[1], q[0])
        angle += (now - prev + math.pi) % (2 * math.pi) - math.pi
        prev = now
    return math.hypot(*q) / C.RH_X0, angle - 2 * math.pi


@pytest.mark.parametrize("scheme", ["euler", "midpoint", "rk4"])
@pytest.mark.parametrize("steps", [12, 36, 120])
def test_radius_and_phase_drift_match_numerical_integration(scheme, steps):
    ratio, phase = _integrate(scheme, steps)
    assert ratio == pytest.approx(P.radius_after_revolution(scheme, steps), rel=1e-11)
    assert phase == pytest.approx(P.phase_error_after_revolution(scheme, steps),
                                  rel=1e-6, abs=1e-12)


def test_drift_orders_and_signs():
    h = 0.01
    assert P.radius_growth_per_step("euler", h) - 1 == pytest.approx(h * h / 2, rel=1e-3)
    assert P.radius_growth_per_step("midpoint", h) - 1 == pytest.approx(h ** 4 / 8, rel=1e-3)
    assert P.radius_growth_per_step("rk4", 0.1) - 1 == pytest.approx(-(0.1 ** 6) / 144, rel=1e-2)
    assert P.phase_error_per_step("euler", h) == pytest.approx(-h ** 3 / 3, rel=1e-3)
    assert P.phase_error_per_step("midpoint", h) == pytest.approx(h ** 3 / 6, rel=1e-3)
    assert P.phase_error_per_step("rk4", h) == pytest.approx(-h ** 5 / 120, rel=1e-3)
    with pytest.raises(ValueError):
        P.radius_growth_per_step("leapfrog", h)


def test_exact_path_is_a_circle_that_closes():
    w = C.RH_OMEGA
    for t in np.linspace(0.0, C.RH_PERIOD, 13):
        x, y = P.rotated_point(50.0, 0.0, float(t), w, 0.0, 0.0)
        assert math.hypot(x, y) == pytest.approx(50.0, rel=1e-14)
    assert P.rotated_point(30.0, 40.0, C.RH_PERIOD, w, 10.0, 5.0) == pytest.approx((30.0, 40.0), abs=1e-12)
