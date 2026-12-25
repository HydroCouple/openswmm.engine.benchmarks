#!/usr/bin/env python3
"""Closed-form references for multi-species reactions and water age (no engine).

    first-order chain A -> B -> C: plug flow, one mixed tank, N tanks in series
    reversible reaction A <-> B in a batch: relaxation and equilibrium
    water age in a completely mixed tank
    water age along a conduit: plug flow and N tanks in series

Standard library only, plus the Erlang distribution of the transport suite.
Each docstring says where the expression comes from; "derived here" means it
was obtained in this repository and is checked in
``tests/test_ref_reactions.py`` against the governing equation, a
conservation statement or an independent evaluation.
"""
from __future__ import annotations

import math

from suites.analytical.transport import references as transport


# ── first-order chain A -> B -> C ───────────────────────────────────────────
def _decay_difference(k1: float, k2: float, t: float) -> float:
    """(exp(-k1 t) - exp(-k2 t)) / (k2 - k1), finite when k1 = k2 (t exp(-k t))."""
    x = (k2 - k1) * t
    if abs(x) < 1e-8:
        return t * math.exp(-k1 * t) * (1.0 - 0.5 * x)
    return math.exp(-k1 * t) * -math.expm1(-x) / (k2 - k1)


def chain_plug_flow(k1: float, k2: float, tau: float, a0: float = 1.0,
                    b0: float = 0.0, c0: float = 0.0) -> tuple[float, float, float]:
    """(A, B, C) after a travel (or batch) time tau.

        dA/dt = -k1 A,   dB/dt = k1 A - k2 B,   dC/dt = k2 B
        A = a0 exp(-k1 tau)
        B = b0 exp(-k2 tau) + a0 k1 (exp(-k1 tau) - exp(-k2 tau)) / (k2 - k1)
        C = a0 + b0 + c0 - A - B
    with B = b0 exp(-k tau) + a0 k tau exp(-k tau) when k1 = k2 = k.

    The solution of a linear decay chain, usually credited to Bateman (1910),
    a record that was not confirmed; derived here by integrating the three
    equations in turn. In steady plug flow a parcel is a batch reactor that
    has reacted for its travel time, so the same expressions give the outlet.
    """
    a = a0 * math.exp(-k1 * tau)
    b = b0 * math.exp(-k2 * tau) + a0 * k1 * _decay_difference(k1, k2, tau)
    return a, b, a0 + b0 + c0 - a - b


def chain_peak_time(k1: float, k2: float) -> float:
    """Time at which B peaks when b0 = 0: ln(k2 / k1) / (k2 - k1), or 1 / k if equal.

    Derived here from dB/dt = 0.
    """
    if abs(k2 - k1) < 1e-12 * max(k1, k2):
        return 1.0 / k1
    return math.log(k2 / k1) / (k2 - k1)


def chain_tanks(k1: float, k2: float, tau: float, n: int,
                a0: float = 1.0) -> tuple[float, float, float]:
    """Steady outlet (A, B, C) of n equal completely mixed tanks in series.

    tau is the total residence time. Each tank's steady balance, with
    a = k1 tau / n and b = k2 tau / n:

        A_j = A_{j-1} / (1 + a)
        B_j = (B_{j-1} + a A_j) / (1 + b)
        C_j = C_{j-1} + b B_j

    Derived here from 0 = (c_in - c) / (tau / n) + reaction. n = 1 is a
    single completely mixed tank.
    """
    a, b = k1 * tau / n, k2 * tau / n
    ca, cb, cc = a0, 0.0, 0.0
    for _ in range(n):
        ca = ca / (1.0 + a)
        cb = (cb + a * ca) / (1.0 + b)
        cc = cc + b * cb
    return ca, cb, cc


def chain_tanks_closed(k1: float, k2: float, tau: float, n: int,
                       a0: float = 1.0) -> tuple[float, float]:
    """Closed form of the recursion above for (A_n, B_n).

        A_n = a0 (1 + a)^-n
        B_n = a0 a ((1 + a)^-n - (1 + b)^-n) / (b - a)     (a != b)
        B_n = a0 n a (1 + a)^-(n + 1)                      (a = b)

    Derived here by induction on the recursion; it tends to the plug-flow
    solution as n grows.
    """
    a, b = k1 * tau / n, k2 * tau / n
    ca = a0 * (1.0 + a) ** (-n)
    if abs(b - a) < 1e-12 * max(a, b):
        return ca, a0 * n * a * (1.0 + a) ** (-(n + 1))
    return ca, a0 * a * ((1.0 + a) ** (-n) - (1.0 + b) ** (-n)) / (b - a)


# ── reversible reaction A <-> B ─────────────────────────────────────────────
def reversible_equilibrium(a0: float, b0: float, kf: float, kr: float) -> tuple[float, float]:
    """(A_eq, B_eq): kf A_eq = kr B_eq with A + B conserved.

        A_eq = kr (a0 + b0) / (kf + kr),   B_eq = kf (a0 + b0) / (kf + kr)

    Derived here; it is the root of the algebraic residual kf A - kr B = 0
    that an equilibrium (EQUIL) expression drives to zero.
    """
    total = a0 + b0
    return kr * total / (kf + kr), kf * total / (kf + kr)


def reversible(t: float, a0: float, b0: float, kf: float, kr: float) -> tuple[float, float]:
    """(A, B) at time t in a closed, mixed volume.

        dA/dt = -kf A + kr B,   dB/dt = kf A - kr B
        A(t) = A_eq + (a0 - A_eq) exp(-(kf + kr) t),   B = a0 + b0 - A

    Derived here: with B eliminated the equation is dA/dt = -(kf + kr)
    (A - A_eq).
    """
    a_eq, _ = reversible_equilibrium(a0, b0, kf, kr)
    a = a_eq + (a0 - a_eq) * math.exp(-(kf + kr) * t)
    return a, a0 + b0 - a


def reversible_explicit_euler(n: int, s: float, a0: float, a_eq: float) -> float:
    """A after n explicit Euler steps of size dt, s = (kf + kr) dt.

        A_n = A_eq + (a0 - A_eq) (1 - s)^n

    Derived here from the amplification factor of explicit Euler on a linear
    equation: accurate for s << 1, oscillating for 1 < s < 2, unstable above.
    """
    return a_eq + (a0 - a_eq) * (1.0 - s) ** n


# ── water age ───────────────────────────────────────────────────────────────
def age_tank(t: float, a0: float, a_in: float, tau: float) -> float:
    """Age in a completely mixed tank of residence time tau = V / Q.

        da/dt = 1 - (a - a_in) / tau
        a(t) = a_in + tau + (a0 - a_in - tau) exp(-t / tau)

    Derived here from the balance of age times volume, d(V a)/dt = Q a_in -
    Q a + V: every parcel ages one second per second, and inflow replaces
    tank water. The steady value a_in + tau is the mean age of the contents
    of a mixed vessel.
    """
    steady = a_in + tau
    return steady + (a0 - steady) * math.exp(-t / tau)


def age_tank_steady(a_in: float, tau: float) -> float:
    """a_in + V / Q."""
    return a_in + tau


def age_plug_flow(x: float, t: float, u: float, a_in: float = 0.0,
                  a_init: float = 0.0) -> float:
    """Age at chainage x and time t in plug flow at velocity u.

        x >  u t:   a = a_init + t        (water that was in the conduit at t = 0)
        x <= u t:   a = a_in + x / u      (water that entered at t - x / u)

    Derived here by following parcels: da/dt = 1 along dx/dt = u. Equal to
    a_in + min(t, x / u) only when the initial water has the age of the
    inflow. The steady profile is a_in + x / u.
    """
    if x > u * t:
        return a_init + t
    return a_in + x / u


def _erlang(i: int, s: float) -> float:
    """P(i, s) = 1 - exp(-s) sum_{j<i} s^j / j!, from the transport suite."""
    return transport.tanks_step_response(s, i, float(i))


def age_tanks_in_series(j: int, n: int, t: float, tau: float, a_in: float = 0.0,
                        a_init: float = 0.0) -> float:
    """Age in tank j of n equal mixed tanks in series, total residence time tau.

        da_j/dt = 1 - (n / tau) (a_j - a_{j-1}),   a_0 = a_in,   a_j(0) = a_init
        a_j(t) = (tau / n) sum_{i=1..j} P(i, s) + a_in P(j, s) + a_init (1 - P(j, s))
        s = n t / tau,   P(i, s) = 1 - exp(-s) sum_{m<i} s^m / m!

    Derived here: the forced part satisfies the cascade because dP(i, s)/ds
    is the Erlang density and their sum up to j is 1 - P(j, s); the two other
    terms are the step response and its complement. The steady value is
    a_in + j tau / n, the same as plug flow at the same point.
    """
    s = n * t / tau
    forced = sum(_erlang(i, s) for i in range(1, j + 1)) * tau / n
    step = _erlang(j, s)
    return forced + a_in * step + a_init * (1.0 - step)
