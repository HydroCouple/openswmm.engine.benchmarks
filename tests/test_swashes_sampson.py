#!/usr/bin/env python3
"""Sampson-Easton-Singh (2006) frictional parabolic canal: self-consistency.

Regime covered: under-damped only (tau < p, paper 4.1, eqs 43-50). The
over/critically damped solutions (4.2, 4.3) are not implemented.
Checks: (a) PDE residuals by finite differences, (b) tau -> 0 against the
independent Thacker 4.2.1 implementation and the paper's own frictionless
shoreline (26), (c) decay envelope exp(-tau t / 2), (d) shoreline function.
"""
from __future__ import annotations

import numpy as np
import pytest

from suites.analytical.swashes.swasheslib import analytic as an

G = an.G
KW = dict(a=an.SA_A, h0=an.SA_H0, B=an.SA_B, L=an.SA_L)
TAU = an.SA_TAU


# ── (a) PDE residuals ───────────────────────────────────────────────────────
def _fields(x, t, tau):
    h, u, _ = an.sampson_canal(x, 0.0 * x, t, tau=tau, **KW)
    return h, u


@pytest.mark.parametrize("tau", [TAU, 0.0, 4e-3])
@pytest.mark.parametrize("t", [100.0, 700.0, 1900.0, 3000.0])
def test_pde_residuals_by_finite_differences(tau, t):
    """Continuity h_t + (hu)_x = 0 and x-momentum
    u_t + u u_x + tau u + g (h + z)_x = 0 (paper (27), (29)); V == 0 so (28)
    is identically satisfied. Central differences, dx = 1 m, dt = 0.05 s."""
    x0, x1 = an.sampson_shore(t, tau=tau, **KW)
    # stay 150 m inside the shoreline (h -> 0 kink) and 1 m grid
    x = np.arange(x0 + 150.0, x1 - 150.0, 1.0)
    dx, dt = 1.0, 0.05
    z = an.sampson_z_raw(x, KW["a"], KW["h0"], KW["L"])
    hp, up = _fields(x, t + dt, tau)
    hm, um = _fields(x, t - dt, tau)
    h, u = _fields(x, t, tau)
    assert (h > 0).all()
    ht = (hp - hm) / (2 * dt)
    ut = (up - um) / (2 * dt)
    hu = h * u
    hux = np.gradient(hu, dx)
    eta = h + z
    etax = np.gradient(eta, dx)
    ux = np.gradient(u, dx)
    cont = ht + hux
    mom = ut + u * ux + tau * u + G * etax
    # scales: the largest individual term in each equation
    c_scale = max(np.abs(ht).max(), np.abs(hux).max(), 1e-12)
    m_scale = max(np.abs(ut).max(), np.abs(tau * u).max(),
                  np.abs(G * etax).max(), 1e-12)
    assert np.abs(cont[2:-2]).max() / c_scale < 1e-5
    assert np.abs(mom[2:-2]).max() / m_scale < 1e-5


def test_zeta0_obeys_its_ode_36():
    """(36): zeta0' + u0 zeta1 = 0 — tests the closed form (45) independently
    of the algebraic shortcut zeta0 = -a^2 zeta1^2 / (4 h0)."""
    for t in (50.0, 640.0, 1800.0, 3100.0):
        dt = 0.01
        _, _, z0p, _ = an.sampson_zeta(np.zeros(1), t + dt, **{
            k: KW[k] for k in ("a", "h0", "B")}, tau=TAU)
        _, _, z0m, _ = an.sampson_zeta(np.zeros(1), t - dt, **{
            k: KW[k] for k in ("a", "h0", "B")}, tau=TAU)
        _, u0, _, z1 = an.sampson_zeta(np.zeros(1), t, **{
            k: KW[k] for k in ("a", "h0", "B")}, tau=TAU)
        resid = (z0p - z0m) / (2 * dt) + u0 * z1
        assert abs(resid) < 1e-9 * max(1.0, abs(u0 * z1))
        # algebraic cross-check (shoreline separation == 2a, eq (50))
        _, _, z0, _ = an.sampson_zeta(np.zeros(1), t, **{
            k: KW[k] for k in ("a", "h0", "B")}, tau=TAU)
        assert abs(z0 + KW["a"] ** 2 * z1 ** 2 / (4 * KW["h0"])) < 1e-10


# ── (b) tau -> 0 ────────────────────────────────────────────────────────────
def test_frictionless_limit_matches_thacker_planar_1d():
    """The tau = 0 canal is SWASHES 4.2.1 (thacker_planar_1d), whose own
    amplitude B = omega/2 with u(0) = 0.  (thacker2d_planar is the PARABOLOID
    with orbital motion — a different bed; it is not this limit.)"""
    a, h0, L = an.TH_A, an.TH_H0, an.TH_L
    w = an.thacker_omega(a, h0)
    x = np.linspace(0.0, L, 801)
    for t in (0.0, 0.7, 2.0, 4.0, 10.0):
        hs, us, vs = an.sampson_canal(x, 0 * x, t, a=a, h0=h0, tau=0.0,
                                      B=0.5 * w, L=L)
        ht, ut = an.thacker_planar_1d(x, t, a, h0, L)
        np.testing.assert_allclose(hs, ht, atol=1e-12, rtol=0)
        np.testing.assert_allclose(us, ut, atol=1e-12, rtol=0)
        assert not vs.any()


def test_small_tau_converges_to_frictionless_linearly():
    x = np.linspace(0.0, KW["L"], 4001)
    h_ref, _, _ = an.sampson_canal(x, 0 * x, 1500.0, tau=0.0, **KW)
    errs = [np.abs(an.sampson_canal(x, 0 * x, 1500.0, tau=tau, **KW)[0]
                   - h_ref).max() for tau in (1e-4, 1e-5, 1e-6)]
    assert errs[0] / errs[1] == pytest.approx(10.0, rel=0.2)
    assert errs[1] / errs[2] == pytest.approx(10.0, rel=0.2)


def test_frictionless_shoreline_is_thackers_26():
    """Paper (26): x = G cos(Omega t) +/- a with u0 = -G Omega sin(Omega t);
    here B = -G Omega and Omega = s(tau = 0)."""
    a, h0, B = KW["a"], KW["h0"], KW["B"]
    Om = an.sampson_s(0.0, a, h0)
    Gc = -B / Om
    for t in (0.0, 311.0, 900.0, 2500.0):
        xl, xr = an.sampson_shore(t, tau=0.0, **KW)
        xc = KW["L"] / 2.0 + Gc * np.cos(Om * t)
        assert xl == pytest.approx(xc - a, abs=1e-9)
        assert xr == pytest.approx(xc + a, abs=1e-9)


# ── (c) decay envelope ──────────────────────────────────────────────────────
def test_decay_envelope_exp_minus_tau_t_over_2():
    a, h0, B = KW["a"], KW["h0"], KW["B"]
    s = an.sampson_s(TAU, a, h0)
    t = np.linspace(0.0, 3400.0, 340001)
    _, u0, _, z1 = an.sampson_zeta(np.zeros(1), t[:, None], a, h0, tau=TAU, B=B)
    u0 = u0.ravel()
    z1 = z1.ravel()
    env = np.exp(-0.5 * TAU * t)
    # u0 = B env sin(st) exactly: u0/(env sin) == B away from the zeros
    m = np.abs(np.sin(s * t)) > 0.5
    np.testing.assert_allclose(u0[m] / (env[m] * np.sin(s * t[m])), B,
                               rtol=1e-12)
    # zeta1 e^{tau t/2} is a pure sinusoid of constant amplitude A
    A = B / G * np.sqrt(s * s + 0.25 * TAU * TAU)
    y = z1 / env
    assert np.abs(y).max() == pytest.approx(A, rel=1e-6)
    # local maxima of |zeta1| per period shrink by exp(-tau T/2), T = pi/s
    T = np.pi / s
    k0 = int(round(1.0 * T / (t[1] - t[0])))
    pk = [np.abs(z1[i * k0:(i + 1) * k0]).max() for i in range(0, 4)]
    for i in range(3):
        assert pk[i + 1] / pk[i] == pytest.approx(np.exp(-0.5 * TAU * T),
                                                  rel=2e-3)


# ── (d) shoreline function ─────────────────────────────────────────────────
@pytest.mark.parametrize("t", [0.0, 250.0, 1000.0, 2222.0, 3400.0])
def test_shoreline_function_matches_wet_extent_and_width_2a(t):
    x = np.arange(0.0, KW["L"] + 0.25, 0.25)
    h, _, _ = an.sampson_canal(x, 0 * x, t, tau=TAU, **KW)
    wet = x[h > 0.0]
    xl, xr = an.sampson_shore(t, tau=TAU, **KW)
    assert wet.min() - 0.25 <= xl <= wet.min() + 1e-9
    assert wet.max() <= xr <= wet.max() + 0.25 + 1e-9
    assert xr - xl == pytest.approx(2.0 * KW["a"], abs=1e-9)   # (50)


def test_other_damping_regimes_are_not_implemented():
    with pytest.raises(NotImplementedError):
        an.sampson_s(an.sampson_p(KW["a"], KW["h0"]) * 1.0001, KW["a"],
                     KW["h0"])


# ── cross-check against the SWASHES §4.2.3 formulas ────────────────────────
def _swashes_423(x, t, tau, L=10000.0, a=3000.0, h0=10.0, B=5.0):
    """Transcribed by hand from Delestre et al. 2013 (arXiv:1110.0288) §4.2.3,
    "Planar surface in a parabola with friction": bed z = h0 (x-L/2)^2/a^2,
    s = sqrt(p^2 - tau^2)/2, p = sqrt(8 g h0/a^2); free surface (z+h)(t,x)
    = h0 + a^2 B^2 e^{-tau t}/(8 g^2 h0) (-s tau sin 2st + (tau^2/4 - s^2)
    cos 2st) - B^2 e^{-tau t}/(4g) - e^{-tau t/2}/g (B s cos st + tau B/2
    sin st)(x - L/2), u = B e^{-tau t/2} sin st; wet between
    x1,2 = a^2 e^{-tau t/2}/(2 g h0) (-B s cos st - tau B/2 sin st) -/+ a + L/2.
    Returns (depth, u, x1, x2). SWASHES' (z+h) is the surface elevation on its
    own datum (bed min = 0), so depth = (z+h) - z."""
    p = np.sqrt(8.0 * G * h0 / a ** 2)
    s = np.sqrt(p * p - tau * tau) / 2.0
    xm = x - L / 2.0
    z = h0 * xm ** 2 / a ** 2
    e = np.exp(-tau * t)
    surf = (h0 + a * a * B * B * e / (8 * G * G * h0)
            * (-s * tau * np.sin(2 * s * t)
               + (tau * tau / 4 - s * s) * np.cos(2 * s * t))
            - B * B * e / (4 * G)
            - np.exp(-tau * t / 2) / G
            * (B * s * np.cos(s * t) + tau * B / 2 * np.sin(s * t)) * xm)
    xc = (a * a * np.exp(-tau * t / 2) / (2 * G * h0)
          * (-B * s * np.cos(s * t) - tau * B / 2 * np.sin(s * t)))
    x1, x2 = xc - a + L / 2.0, xc + a + L / 2.0
    wet = (x >= x1) & (x <= x2)
    depth = np.where(wet, surf - z, 0.0)
    u = np.where(wet, B * np.exp(-tau * t / 2) * np.sin(s * t), 0.0)
    return depth, u, x1, x2


@pytest.mark.parametrize("tau", [1.0e-3, 0.0])
def test_agrees_with_swashes_4_2_3(tau):
    """SWASHES §4.2.3 uses L = 10 000 m; same a, h0, tau, B."""
    L = 10000.0
    x = np.linspace(0.0, L, 20001)
    for t in (0.0, 500.0, 1500.0, 3000.0, 6000.0):
        hs, us, x1, x2 = _swashes_423(x, t, tau)
        h, u, _ = an.sampson_canal(x, 0 * x, t, tau=tau, a=3000.0, h0=10.0,
                                   B=5.0, L=L)
        # depth differs only in the single sample straddling a shoreline
        assert np.abs(h - hs).max() < 1e-9
        assert np.abs(u - us)[h > 0].max() < 1e-12
        xl, xr = an.sampson_shore(t, tau=tau, a=3000.0, h0=10.0, B=5.0, L=L)
        assert xl == pytest.approx(x1, abs=1e-9)
        assert xr == pytest.approx(x2, abs=1e-9)


def test_tau_has_no_default():
    with pytest.raises(TypeError):
        an.sampson_canal(np.zeros(2), np.zeros(2), 0.0)
