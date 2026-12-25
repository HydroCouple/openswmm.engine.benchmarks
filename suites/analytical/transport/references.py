#!/usr/bin/env python3
"""Closed-form references for Eulerian pollutant transport (no engine).

    completely mixed reactor, square pulse (and N reactors in series)
    Ogata-Banks continuous injection; finite pulse with dispersion and decay
    pure advection of a square pulse
    first-order decay in plug flow
    tanks-in-series residence-time distribution
    2D instantaneous point source in uniform flow
    rotating Gaussian hill with diffusion

Standard library only. Each docstring says where the expression comes from;
"derived here" means it was obtained in this repository and is checked in
``tests/test_ref_transport.py`` against the governing equation, a conservation
statement or an independent evaluation.
"""
from __future__ import annotations

import math


# ── completely mixed reactor ────────────────────────────────────────────────
def cstr_square_pulse(t: float, c_in: float, t_pulse: float, tau: float,
                      k: float = 0.0, c0: float = 0.0) -> float:
    """Concentration in a completely mixed reactor of constant volume.

    dC/dt = (C_in(t) - C) / tau - k C,  with C_in = c_in for 0 <= t < t_pulse
    and 0 after; tau = V / Q. Exact solution of this linear ODE, derived
    here piecewise (r = 1 / tau + k):

        rise:  C = C_ss + (c0 - C_ss) exp(-r t),   C_ss = c_in / (1 + k tau)
        fall:  C = C(t_pulse) exp(-r (t - t_pulse))

    The reactor balance is Eq. 5-4 of the SWMM Reference Manual Volume III
    (Rossman and Huber 2016) for constant volume and flow.
    """
    r = 1.0 / tau + k
    c_ss = c_in / (1.0 + k * tau)
    if t <= t_pulse:
        return c_ss + (c0 - c_ss) * math.exp(-r * max(t, 0.0))
    c_end = c_ss + (c0 - c_ss) * math.exp(-r * t_pulse)
    return c_end * math.exp(-r * (t - t_pulse))


def _erlang_cdf(n: int, x: float) -> float:
    """P(n, x) = 1 - exp(-x) sum_{j<n} x^j / j!  (regularised lower gamma).

    For x well below n the complementary form loses digits, so the series
    exp(-x) sum_{j>=n} x^j / j! is summed directly there.
    """
    if x <= 0.0:
        return 0.0
    if x < n + 1.0:
        term = math.exp(-x + n * math.log(x) - math.lgamma(n + 1.0))
        total, j = 0.0, n
        while True:
            total += term
            j += 1
            term *= x / j
            if term < 1e-17 * total:
                return total
    # complementary sum, largest term (j = n - 1) first so nothing overflows
    term = math.exp(-x + (n - 1) * math.log(x) - math.lgamma(n))
    total = 0.0
    for j in range(n - 1, -1, -1):
        total += term
        term *= j / x
        if term < 1e-18 * total:
            break
    return 1.0 - total


# ── tanks in series ─────────────────────────────────────────────────────────
def tanks_rtd(t: float, n: int, tau: float) -> float:
    """Residence-time density of n equal completely mixed tanks in series.

        E(t) = (n / tau)^n t^(n-1) exp(-n t / tau) / (n - 1)!

    tau is the total mean residence time. Derived here: the outflow of n
    identical first-order reactors is the n-fold convolution of
    (n / tau) exp(-n t / tau), a gamma density. Its integral is 1, its mean
    tau and its variance tau^2 / n.
    """
    if t < 0.0:
        return 0.0
    if t == 0.0:
        return n / tau if n == 1 else 0.0
    a = n / tau
    return math.exp(n * math.log(a) + (n - 1) * math.log(t) - a * t - math.lgamma(n))


def tanks_step_response(t: float, n: int, tau: float) -> float:
    """Outlet concentration over inlet for a step input at t = 0.

    F(t) = 1 - exp(-n t / tau) sum_{j<n} (n t / tau)^j / j!, the integral of E.
    """
    return _erlang_cdf(n, n * t / tau)


def tanks_pulse_response(t: float, n: int, tau: float, t_pulse: float) -> float:
    """Outlet over inlet concentration for a square pulse of length t_pulse."""
    out = tanks_step_response(t, n, tau)
    if t > t_pulse:
        out -= tanks_step_response(t - t_pulse, n, tau)
    return out


def tanks_decay_steady(n: int, tau: float, k: float) -> float:
    """Steady outlet over inlet concentration with first-order decay k.

    (1 + k tau / n)^(-n): n reactors, each removing 1 / (1 + k tau / n).
    Tends to the plug-flow value exp(-k tau) as n grows.
    """
    return (1.0 + k * tau / n) ** (-n)


# ── plug flow ───────────────────────────────────────────────────────────────
def plug_flow_decay(x: float, c0: float, k: float, v: float) -> float:
    """Steady profile C = c0 exp(-k x / v): v dC/dx = -k C with C(0) = c0."""
    return c0 * math.exp(-k * x / v)


def square_pulse_advected(x: float, t: float, v: float, x_lo: float,
                          x_hi: float, c0: float) -> float:
    """C(x, t) = C(x - v t, 0) for a square pulse initially on [x_lo, x_hi)."""
    xi = x - v * t
    return c0 if x_lo <= xi < x_hi else 0.0


def square_pulse_cell_mean(x_a: float, x_b: float, t: float, v: float,
                           x_lo: float, x_hi: float, c0: float) -> float:
    """Mean of the advected pulse over the cell [x_a, x_b] (what a cell holds)."""
    lo, hi = x_lo + v * t, x_hi + v * t
    return c0 * max(0.0, min(x_b, hi) - max(x_a, lo)) / (x_b - x_a)


# ── advection-dispersion, constant-concentration inlet ──────────────────────
def _log_erfc(b: float) -> float:
    """log(erfc(b)), with the asymptotic series where erfc underflows."""
    if b < 25.0:
        return math.log(math.erfc(b))
    b2 = b * b
    return (-b2 - math.log(b * math.sqrt(math.pi))
            + math.log(1.0 - 0.5 / b2 + 0.75 / (b2 * b2) - 1.875 / b2 ** 3))


def ogata_banks(x: float, t: float, v: float, d: float, lam: float = 0.0) -> float:
    """C / C0 for continuous injection at x = 0 from t = 0 into a clean column.

    Solves dC/dt + v dC/dx = D d2C/dx2 - lam C on x > 0 with C(0, t) = C0,
    C(x, 0) = 0 and C bounded. With u = sqrt(v^2 + 4 lam D):

        C / C0 = 1/2 exp((v - u) x / (2 D)) erfc((x - u t) / (2 sqrt(D t)))
               + 1/2 exp((v + u) x / (2 D)) erfc((x + u t) / (2 sqrt(D t)))

    For lam = 0 this is the solution of Ogata and Banks (1961). The form with
    decay is the standard extension; the tests check both against the
    equation and its boundary values. The second term is evaluated in
    logarithms because its two factors overflow and underflow together.
    """
    if t <= 0.0:
        return 0.0
    if x <= 0.0:
        return 1.0
    u = math.sqrt(v * v + 4.0 * lam * d)
    root = 2.0 * math.sqrt(d * t)
    first = 0.5 * math.exp((v - u) * x / (2.0 * d)) * math.erfc((x - u * t) / root)
    second = 0.5 * math.exp((v + u) * x / (2.0 * d) + _log_erfc((x + u * t) / root))
    return first + second


def finite_pulse(x: float, t: float, v: float, d: float, t_pulse: float,
                 lam: float = 0.0) -> float:
    """C / C0 for an inlet held at C0 for 0 <= t < t_pulse and at 0 after.

    Superposition of two continuous injections (the equation is linear):
    A(x, t) - A(x, t - t_pulse) for t > t_pulse, with A = :func:`ogata_banks`.
    Derived here.
    """
    out = ogata_banks(x, t, v, d, lam)
    if t > t_pulse:
        out -= ogata_banks(x, t - t_pulse, v, d, lam)
    return out


# ── two dimensions ──────────────────────────────────────────────────────────
def point_source_2d(x: float, y: float, t: float, mass: float, depth: float,
                    u: float, d_l: float, d_t: float,
                    x0: float = 0.0, y0: float = 0.0) -> float:
    """Depth-averaged concentration after an instantaneous point release.

        C = M / (4 pi h t sqrt(D_L D_T))
            exp(-(x - x0 - u t)^2 / (4 D_L t) - (y - y0)^2 / (4 D_T t))

    Mass M released at (x0, y0) at t = 0 into uniform flow of depth h and
    velocity u along x, with constant longitudinal and transverse mixing
    coefficients, unbounded in x and y. The fundamental solution of the 2D
    advection-diffusion equation; of the kind given for rivers by Fischer et
    al. (1979) and for aquifers by Wexler (1992).
    """
    if t <= 0.0:
        return 0.0
    return (mass / (4.0 * math.pi * depth * t * math.sqrt(d_l * d_t))
            * math.exp(-(x - x0 - u * t) ** 2 / (4.0 * d_l * t)
                       - (y - y0) ** 2 / (4.0 * d_t * t)))


def rotated_point(x0: float, y0: float, t: float, omega: float,
                  xc: float = 0.0, yc: float = 0.0) -> tuple[float, float]:
    """Position at time t of a point carried by solid-body rotation about (xc, yc).

    Velocity field u = -omega (y - yc), v = omega (x - xc) (anticlockwise for
    omega > 0); the path is a circle traversed at constant angular speed.
    """
    c, s = math.cos(omega * t), math.sin(omega * t)
    dx, dy = x0 - xc, y0 - yc
    return xc + c * dx - s * dy, yc + s * dx + c * dy


def rotating_hill(x: float, y: float, t: float, omega: float, sigma0: float,
                  d: float, x0: float, y0: float,
                  xc: float = 0.0, yc: float = 0.0) -> float:
    """Gaussian hill of unit peak carried by solid-body rotation with diffusion.

        C = sigma0^2 / (sigma0^2 + 2 D t) exp(-r^2 / (2 (sigma0^2 + 2 D t)))

    with r the distance from the rotated centre. Derived here: rigid rotation
    carries any solution of the isotropic diffusion equation into another, and
    a Gaussian stays Gaussian under diffusion with variance growing by 2 D t
    per direction. With D = 0 the hill returns unchanged after one period.
    """
    cx, cy = rotated_point(x0, y0, t, omega, xc, yc)
    var = sigma0 * sigma0 + 2.0 * d * t
    return sigma0 * sigma0 / var * math.exp(-((x - cx) ** 2 + (y - cy) ** 2) / (2.0 * var))
