#!/usr/bin/env python3
"""Closed-form groundwater references (SI; no engine, no file access).

    Theis transient radial drawdown
    Dupuit steady water table between two fixed heads with recharge
    Boussinesq drainage recession, nonlinear late-time similarity form
    Step change in boundary head, linearised (erfc)
    Advancing front of a linearly sorbing solute (retarded Ogata-Banks)

Standard library and numpy only, plus the Ogata-Banks solution of the
transport suite. Each docstring says where the expression
comes from; "derived here" means it was obtained in this repository and is
checked in ``tests/test_ref_groundwater.py`` against the governing equation
or an independent evaluation.
"""
from __future__ import annotations

import math

import numpy as np

from suites.analytical.transport import references as transport

EULER_GAMMA = 0.5772156649015329


# ── exponential integral ────────────────────────────────────────────────────
def exp1(x: float) -> float:
    """Exponential integral E1(x) = integral from x to infinity of exp(-s)/s ds.

    Power series for x <= 1 and the modified-Lentz continued fraction above
    (both standard). The tests compare it with direct quadrature of the
    integral and check dE1/dx = -exp(-x)/x.
    """
    if x <= 0.0:
        raise ValueError("E1 needs x > 0")
    if x <= 1.0:
        total, term = 0.0, 1.0
        for k in range(1, 60):
            term *= -x / k                       # (-x)^k / k!
            total -= term / k
            if abs(term) < 1e-18 * abs(total):
                break
        return -EULER_GAMMA - math.log(x) + total
    tiny = 1e-300
    b = x + 1.0
    c = 1.0 / tiny
    d = 1.0 / b
    h = d
    for i in range(1, 500):
        a = -i * i
        b += 2.0
        d = 1.0 / (a * d + b)
        c = b + a / c
        delta = c * d
        h *= delta
        if abs(delta - 1.0) < 1e-16:
            break
    return h * math.exp(-x)


# ── Theis ───────────────────────────────────────────────────────────────────
def theis_u(r: float, t: float, transmissivity: float, storativity: float) -> float:
    return r * r * storativity / (4.0 * transmissivity * t)


def theis_drawdown(q: float, transmissivity: float, storativity: float,
                   r: float, t: float) -> float:
    """Drawdown s = Q / (4 pi T) W(u),  u = r^2 S / (4 T t),  W = E1.

    Theis (1935): a well of constant discharge Q in an infinite, homogeneous,
    isotropic aquifer of constant transmissivity T and storativity S, with
    water released from storage instantly. It solves
    S ds/dt = T (d2s/dr2 + (1/r) ds/dr) with s = 0 initially and far away.
    """
    if t <= 0.0:
        return 0.0
    return q / (4.0 * math.pi * transmissivity) * exp1(
        theis_u(r, t, transmissivity, storativity))


def theis_late_time(q: float, transmissivity: float, storativity: float,
                    r: float, t: float) -> float:
    """Leading terms of the Theis solution for small u: Q/(4 pi T) (-gamma - ln u).

    The first two terms of the series of E1; used by the tests as a second,
    independent evaluation. Error is of order u.
    """
    u = theis_u(r, t, transmissivity, storativity)
    return q / (4.0 * math.pi * transmissivity) * (-EULER_GAMMA - math.log(u))


def theis_volume_removed(q: float, t: float) -> float:
    """Water released from storage up to time t; all of it left through the well."""
    return q * t


# ── Dupuit steady flow with recharge ────────────────────────────────────────
def dupuit_head(x: float, h1: float, h2: float, length: float,
                recharge: float, k: float) -> float:
    """Water-table height above a horizontal base, 0 <= x <= L.

        h^2 = h1^2 - (h1^2 - h2^2) x / L + (N / K) x (L - x)

    Derived here by integrating d/dx (K h dh/dx) + N = 0 twice with
    h(0) = h1 and h(L) = h2 (the Dupuit assumption of horizontal flow). The
    classical result; the catalogue did not search for the original.
    """
    return math.sqrt(h1 * h1 - (h1 * h1 - h2 * h2) * x / length
                     + recharge / k * x * (length - x))


def dupuit_flow(x: float, h1: float, h2: float, length: float,
                recharge: float, k: float) -> float:
    """Discharge per unit width in the +x direction, q = -K h dh/dx.

        q(x) = K (h1^2 - h2^2) / (2 L) - N (L / 2 - x)
    """
    return k * (h1 * h1 - h2 * h2) / (2.0 * length) - recharge * (0.5 * length - x)


def dupuit_divide(h1: float, h2: float, length: float,
                  recharge: float, k: float) -> float | None:
    """Location of the water-table crest (q = 0), or None if outside (0, L)."""
    if recharge <= 0.0:
        return None
    x = 0.5 * length - k * (h1 * h1 - h2 * h2) / (2.0 * recharge * length)
    return x if 0.0 < x < length else None


# ── Boussinesq recession, nonlinear late-time similarity form ───────────────
BETA_23_12 = math.gamma(2.0 / 3.0) * math.gamma(0.5) / math.gamma(7.0 / 6.0)
"""Euler beta function B(2/3, 1/2) = 2.5871..."""

_GL_X, _GL_W = np.polynomial.legendre.leggauss(64)


def _shape_integral(phi: float) -> float:
    """I(phi) = integral from 0 to phi of s ds / sqrt(1 - s^3).

    With s^3 = sin^2(theta) and theta = v^3 the integrand becomes
    2 v^2 sin(v^3)^(1/3), which is smooth, so Gauss-Legendre converges fast.
    I(1) = B(2/3, 1/2) / 3.
    """
    phi = min(max(phi, 0.0), 1.0)
    v_hi = math.asin(phi ** 1.5) ** (1.0 / 3.0)
    v = 0.5 * v_hi * (_GL_X + 1.0)
    return float(v_hi * np.sum(_GL_W * v * v * np.sin(v ** 3) ** (1.0 / 3.0)))


def boussinesq_xi(phi: float) -> float:
    """Relative distance from the drain at which the relative head is phi."""
    return _shape_integral(phi) / (BETA_23_12 / 3.0)


def boussinesq_shape(xi: float) -> float:
    """Relative water-table height phi(x / B), phi(0) = 0, phi(1) = 1.

    Derived here. A separable solution h = D phi(x/B) / (1 + a t) of
    f dh/dt = K d/dx (h dh/dx) needs (phi phi')' = -c phi, whose first
    integral with phi'(1) = 0 is  phi phi' = sqrt(2 c / 3) sqrt(1 - phi^3).
    Integrating once more with phi(0) = 0 and phi(1) = 1 gives the profile
    implicitly, xi = I(phi) / I(1), and fixes c = B(2/3, 1/2)^2 / 6.
    Inverted here by bisection.
    """
    if xi <= 0.0:
        return 0.0
    if xi >= 1.0:
        return 1.0
    lo, hi = 0.0, 1.0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if boussinesq_xi(mid) < xi:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


BOUSSINESQ_C = BETA_23_12 ** 2 / 6.0          # 1.1155...
BOUSSINESQ_Q = BETA_23_12 / 3.0               # 0.8624...
BOUSSINESQ_MEAN = 2.0 / BETA_23_12            # 0.7731..., mean of phi over (0, 1)


def boussinesq_rate(k: float, d: float, drainable_porosity: float,
                    breadth: float) -> float:
    """a = c K D / (f B^2) [1/s], c = B(2/3,1/2)^2 / 6 = 1.1155."""
    return BOUSSINESQ_C * k * d / (drainable_porosity * breadth * breadth)


def boussinesq_head(x: float, t: float, k: float, d: float,
                    drainable_porosity: float, breadth: float) -> float:
    """h(x, t) = D phi(x / B) / (1 + a t), D the head at the divide at t = 0."""
    a = boussinesq_rate(k, d, drainable_porosity, breadth)
    return d * boussinesq_shape(x / breadth) / (1.0 + a * t)


def boussinesq_outflow(t: float, k: float, d: float,
                       drainable_porosity: float, breadth: float) -> float:
    """Outflow to the drain per unit length of drain, from one side.

    q = (B(2/3,1/2) / 3) K D^2 / B / (1 + a t)^2 = 0.8624 K D^2 / (B (1 + a t)^2),
    which is K h dh/dx at x = 0 for the profile above.
    """
    a = boussinesq_rate(k, d, drainable_porosity, breadth)
    return BOUSSINESQ_Q * k * d * d / breadth / (1.0 + a * t) ** 2


def boussinesq_storage(t: float, k: float, d: float,
                       drainable_porosity: float, breadth: float) -> float:
    """Drainable water per unit length of drain on one side: f D B mean(phi) / (1 + a t)."""
    a = boussinesq_rate(k, d, drainable_porosity, breadth)
    return drainable_porosity * d * breadth * BOUSSINESQ_MEAN / (1.0 + a * t)


def boussinesq_recession_constant(k: float, drainable_porosity: float,
                                  breadth: float) -> float:
    """k_r in  -dq/dt = k_r q^(3/2)  for the outflow above.

    k_r = 2 c / sqrt(B(2/3,1/2) / 3) * sqrt(K) / (f B^(3/2))
        = 2.4025 sqrt(K) / (f B^(3/2)).
    For a basin of area A drained from both sides by a channel of length L
    (B = A / (2 L), Q = 2 L q) this is  -dQ/dt = 4.805 sqrt(K) L / (f A^(3/2))
    Q^(3/2), the late-time form used in recession analysis.
    """
    return (2.0 * BOUSSINESQ_C / math.sqrt(BOUSSINESQ_Q) * math.sqrt(k)
            / (drainable_porosity * breadth ** 1.5))


# ── step change in boundary head, linearised ────────────────────────────────
def diffusivity(transmissivity: float, storativity: float) -> float:
    return transmissivity / storativity


def step_head(x: float, t: float, h0: float, dh: float,
              transmissivity: float, storativity: float) -> float:
    """h = h0 + dh erfc(x / (2 sqrt(D t))),  D = T / S.

    The solution of S dh/dt = T d2h/dx2 on x > 0 for a head raised by dh at
    x = 0 at t = 0, uniform h0 before. Standard result for the linear
    diffusion equation; the tests check the equation, the boundary values and
    the water balance. For an unconfined aquifer T = K b and S = specific
    yield, valid for dh much smaller than the saturated thickness b.
    """
    if t <= 0.0:
        return h0 + (dh if x <= 0.0 else 0.0)
    d = diffusivity(transmissivity, storativity)
    return h0 + dh * math.erfc(x / (2.0 * math.sqrt(d * t)))


def step_inflow(t: float, dh: float, transmissivity: float, storativity: float) -> float:
    """Flow into the aquifer at x = 0 per unit width: dh sqrt(T S / (pi t))."""
    return dh * math.sqrt(transmissivity * storativity / (math.pi * t))


def step_volume(t: float, dh: float, transmissivity: float, storativity: float) -> float:
    """Cumulative inflow per unit width: 2 dh sqrt(T S t / pi)."""
    return 2.0 * dh * math.sqrt(transmissivity * storativity * t / math.pi)


# ── sorbing solute in uniform flow ──────────────────────────────────────────
def retardation_factor(kd: float, bulk_density: float, water_content: float) -> float:
    """R = 1 + Kd rho_bulk / theta (Kd in m3/kg, rho_bulk in kg/m3).

    Derived here from the engine's sorption relation C = M / (V_water +
    Kd rho_bulk V_bulk) (the engine's design note
    docs/design/groundwater-transport.md): the mass in a bulk volume V_bulk
    is M = C (theta + Kd rho_bulk) V_bulk = R theta V_bulk C, so the storage
    term of the transport equation is R theta dC/dt while only the dissolved
    part moves. With rho_bulk = (1 - n) rho_s and theta = n this is the
    R_f = 1 + (1 - n) rho_s Kd / n of the engine manual's equation 11-1.
    """
    return 1.0 + kd * bulk_density / water_content


def sorbing_front(x: float, t: float, v: float, d: float, r: float) -> float:
    """C / C0 for a linearly sorbing solute behind a constant-concentration inlet.

    Solves R dC/dt + v dC/dx = D d2C/dx2 on x > 0 with C(0, t) = C0 and a
    clean column at t = 0; v is the seepage velocity (Darcy flux over water
    content) and D the dispersion coefficient of the dissolved phase.
    Dividing by R gives the conservative equation with v / R and D / R, so

        C / C0 = OgataBanks(x, t; v / R, D / R)

    The conservative solution is that of Ogata and Banks (1961), evaluated by
    the transport suite's ``ogata_banks``; the scaling by R was derived here.
    Equivalently C_R(x, t) = C_1(x, t / R): the retarded front is the
    conservative one seen R times later.
    """
    return transport.ogata_banks(x, t, v / r, d / r)


def sorbing_front_flux_inlet(x: float, t: float, v: float, d: float, r: float) -> float:
    """C / C0 for a linearly sorbing solute behind an inlet of fixed solute FLUX.

    Solves R dC/dt + v dC/dx = D d2C/dx2 on x > 0 with v C - D dC/dx = v C0 at
    x = 0 and a clean column at t = 0: solute enters with the inflowing water
    and nothing disperses back across the boundary. With
    a = (R x - v t) / (2 sqrt(D R t)), b = (R x + v t) / (2 sqrt(D R t)) and
    P = v^2 t / (D R):

        C / C0 = 1/2 erfc(a) + sqrt(P / pi) exp(-a^2)
                 - 1/2 (1 + v x / D + P) exp(v x / D) erfc(b)

    This is the inlet the engine has (first engine run, 2026-12-22), so it is
    the reference the engine is graded against. The expression is the
    standard one for a third-type inlet, usually attributed to Lindstrom et
    al. (1967); it was not taken from that paper. The tests check it against
    the equation, the inlet condition and the mass v C0 t that enters. Far
    from the inlet it is :func:`sorbing_front` moved back by about D / v.
    As there, C_R(x, t) = C_1(x, t / R).
    """
    if t <= 0.0:
        return 0.0
    root = 2.0 * math.sqrt(d * r * t)
    a, b = (r * x - v * t) / root, (r * x + v * t) / root
    p = v * v * t / (d * r)
    tail = 0.0
    erfc_b = math.erfc(b)
    if erfc_b > 0.0:        # exp() of the sum, so a large v x / D cannot overflow
        tail = 0.5 * (1.0 + v * x / d + p) * math.exp(v * x / d + math.log(erfc_b))
    # far ahead of the front the three terms cancel to rounding (about 1e-280)
    return max(0.0, 0.5 * math.erfc(a) + math.sqrt(p / math.pi) * math.exp(-a * a) - tail)


def sorbing_front_total_mass(dissolved_integral: float, water_content: float,
                             r: float) -> float:
    """Dissolved plus sorbed mass per unit area and unit C0: R theta integral C dx."""
    return r * water_content * dissolved_integral
