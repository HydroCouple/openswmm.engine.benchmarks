#!/usr/bin/env python3
"""Closed-form references for the additional transition cases (all SI).

Pure functions, no engine and no file access; ``litcases.py`` turns them into
case folders.  Each docstring says where the expression comes from.  "Derived
here" means it was obtained in this repository from the stated balance and is
checked by the unit tests in ``tests/test_ref_transitions.py`` against an
independent formula or a numerical integration.

Contents
    rigid-column oscillation between two shafts (frictionless and with Manning
    friction), pressure-wave speed and head rise in a Preissmann slot, the
    speed of a pipe-filling front into moving water, the quasi-steady
    depressurization front under a falling tailwater, and the full-flow
    friction slope of a closed rectangular section.
"""
from __future__ import annotations

import math

from . import config
from .analytic import circle_area, circle_full

G = config.GRAVITY


# ── geometry ────────────────────────────────────────────────────────────────
def circle_hydraulic_radius(h: float, d: float) -> float:
    """Hydraulic radius of a circular section at depth h (0 < h <= d)."""
    h = min(max(h, 0.0), d)
    theta = 2.0 * math.acos(1.0 - 2.0 * h / d)
    if theta <= 0.0:
        return 0.0
    return d / 4.0 * (1.0 - math.sin(theta) / theta)


def circle_froude(q: float, h: float, d: float) -> float:
    """Froude number V / sqrt(g A / T) of a part-full circular section."""
    area = circle_area(h, d)
    top = 2.0 * math.sqrt(h * (d - h))
    return q / area / math.sqrt(G * area / top)


def manning_flow(area: float, rh: float, n: float, slope: float) -> float:
    """Manning discharge, SI: Q = A R^(2/3) sqrt(S) / n."""
    return area * rh ** (2.0 / 3.0) * math.sqrt(slope) / n


def friction_slope_section(q: float, n: float, area: float, rh: float) -> float:
    """Manning friction slope of any full section, SI: (n Q / (A R^(2/3)))^2."""
    return (n * q / (area * rh ** (2.0 / 3.0))) ** 2


def rect_closed_full(width: float, height: float) -> tuple[float, float]:
    """(A, R) of a closed rectangular section running full.

    The wetted perimeter includes the soffit: P = 2 (b + h).
    """
    area = width * height
    return area, area / (2.0 * (width + height))


def circle_normal_depth(q: float, n: float, d: float, slope: float) -> float:
    """Normal depth of a circular pipe on the rising branch of its rating.

    Manning discharge in a circular section peaks near h = 0.938 d, so the
    root is sought below that depth; a discharge above the peak has no root
    and raises ``ValueError``.
    """
    hi = 0.938 * d
    if q > manning_flow(circle_area(hi, d), circle_hydraulic_radius(hi, d), n, slope):
        raise ValueError("discharge exceeds the open-channel capacity of the pipe")
    lo = 0.0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        qm = manning_flow(circle_area(mid, d), circle_hydraulic_radius(mid, d), n, slope)
        if qm < q:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


# ── rigid-column oscillation between two shafts ─────────────────────────────
def utube_effective_area(a1: float, a2: float) -> float:
    """A_e = A1 A2 / (A1 + A2): shaft area seen by the head difference."""
    return a1 * a2 / (a1 + a2)


def utube_omega(a_pipe: float, length: float, a1: float, a2: float) -> float:
    """Angular frequency of the frictionless oscillation.

    Derived here. Rigid water column in a full pipe of area A and length L
    between two vertical shafts of areas A1 and A2, z = h1 - h2:

        (L / (g A)) dQ/dt = z          momentum of the column
        dz/dt = -Q / A_e               continuity of both shafts

    so  d2z/dt2 = -(g A / (L A_e)) z  and  omega = sqrt(g A / (L A_e)).
    Shaft inertia and all losses are neglected.
    """
    return math.sqrt(G * a_pipe / (length * utube_effective_area(a1, a2)))


def utube_period(a_pipe: float, length: float, a1: float, a2: float) -> float:
    return 2.0 * math.pi / utube_omega(a_pipe, length, a1, a2)


def utube_state(t: float, z0: float, a_pipe: float, length: float,
                a1: float, a2: float) -> tuple[float, float]:
    """(z, Q) of the frictionless oscillation released from rest at z = z0.

    z = z0 cos(omega t),  Q = A_e z0 omega sin(omega t)  (positive from shaft 1).
    """
    w = utube_omega(a_pipe, length, a1, a2)
    return z0 * math.cos(w * t), utube_effective_area(a1, a2) * z0 * w * math.sin(w * t)


def utube_friction_k(n: float, length: float, area: float, rh: float) -> float:
    """k in the head loss h_f = k Q |Q| of a full pipe, Manning, SI."""
    return n * n * length / (area * area * rh ** (4.0 / 3.0))


def utube_damping_m(n: float, area: float, rh: float, a1: float, a2: float) -> float:
    """m = 2 g A_e n^2 / (A R^(4/3))  [1/m], the damping parameter.

    Derived here. With Manning friction the column obeys
    (L / (g A)) dQ/dt = z - k Q|Q|. Over one swing (Q of one sign) E = Q^2
    as a function of z satisfies the linear equation

        dE/dz = -beta z + m E,   beta = 2 g A A_e / L,   m = beta k,

    whose pipe length cancels out of m.
    """
    return 2.0 * G * utube_effective_area(a1, a2) * n * n / (area * rh ** (4.0 / 3.0))


def utube_flow_squared(z: float, z_start: float, m: float, k: float) -> float:
    """Q^2 during the swing that starts from rest at z_start > 0.

    Solution of the linear equation in :func:`utube_damping_m` with Q = 0 at
    z = z_start:   Q^2 = [ (z + 1/m) - (z_start + 1/m) exp(m (z - z_start)) ] / k.
    """
    return ((z + 1.0 / m) - (z_start + 1.0 / m) * math.exp(m * (z - z_start))) / k


def _log1p_minus_x(x: float) -> float:
    """log(1 + x) - x without cancellation for small |x|."""
    if abs(x) < 1e-2:
        total, term = 0.0, x
        for k in range(2, 12):
            term *= -x                      # (-1)^(k+1) x^k
            total += term / k
        return total
    return math.log1p(x) - x


def utube_next_extreme(z_start: float, m: float) -> float:
    """Magnitude y of the head difference at the end of a swing from z_start.

    Q returns to zero at z = -y, where  (1 - m y) exp(m y) = (1 + m z_start)
    exp(-m z_start).  In logarithms, with u = m y and a = m z_start:
    log(1 - u) + u = log(1 + a) - a. The left side falls from 0 to minus
    infinity on [0, 1), so the root is unique; it is found by bisection.
    For small a, u = a - 2 a^2 / 3 + ..., so y -> z_start as friction vanishes.
    """
    a = m * z_start
    rhs = _log1p_minus_x(a)
    lo, hi = 0.0, 1.0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if mid < 1.0 and _log1p_minus_x(-mid) > rhs:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi) / m


def utube_peak_flow(z_start: float, m: float, k: float) -> tuple[float, float]:
    """(z at peak flow, peak |Q|) of the swing from z_start.

    dE/dz = 0 where z = k E, which gives z* = z_start - ln(1 + m z_start) / m
    and Q_max = sqrt(z* / k).
    """
    z_star = z_start - math.log1p(m * z_start) / m
    return z_star, math.sqrt(z_star / k)


# ── pressure wave in a Preissmann slot ──────────────────────────────────────
def slot_area(a_full: float, slot_width: float, head_above_crown: float) -> float:
    """Flow area with the water surface in a slot of constant width."""
    return a_full + slot_width * head_above_crown


def slot_celerity(area: float, slot_width: float) -> float:
    """Small-amplitude wave speed with the free surface in the slot.

    c = sqrt(g A / T): the gravity-wave celerity of the Saint-Venant equations
    for a section of area A and surface width T, here T = slot width. Standard
    result; the slot idea is credited to Preissmann (Cunge and Wegner 1964).
    """
    return math.sqrt(G * area / slot_width)


def joukowsky_rise(celerity: float, dv: float) -> float:
    """Head rise for a sudden velocity change dv:  dH = c dv / g.

    Standard water-hammer relation. It is the small-amplitude limit of
    :func:`slot_bore`, which the tests confirm.
    """
    return celerity * dv / G


def slot_bore(q: float, a_full: float, slot_width: float,
              head_above_crown: float) -> tuple[float, float]:
    """(head rise, front speed) of a bore sent into still water in a slot.

    Derived here from mass and momentum across the front (frictionless,
    horizontal pipe, water ahead at rest with area A1, discharge q behind):

        s (A2 - A1) = q
        s q = q^2 / A2 + g (I2 - I1),   I2 - I1 = dh (A1 + A2) / 2

    with A2 = A1 + T dh.  Eliminating s:

        dh^2 = 2 q^2 A1 / (g T A2 (A1 + A2)),      s = q / (T dh).

    The left side minus the right is increasing in dh, so bisection is safe.
    As q -> 0 this tends to dh = c q / (g A1) and s = c with c = sqrt(g A1 / T).
    """
    a1 = slot_area(a_full, slot_width, head_above_crown)
    lo, hi = 0.0, 1.0
    f = lambda dh: (dh * dh * G * slot_width * (a1 + slot_width * dh)
                    * (2.0 * a1 + slot_width * dh) - 2.0 * q * q * a1)
    while f(hi) < 0.0:
        hi *= 2.0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if f(mid) < 0.0:
            lo = mid
        else:
            hi = mid
    dh = 0.5 * (lo + hi)
    return dh, q / (slot_width * dh)


# ── pipe-filling front ──────────────────────────────────────────────────────
def filling_front_speed(q_behind: float, q_ahead: float,
                        a_full: float, a_ahead: float) -> float:
    """Speed of a front that fills the pipe, from mass conservation alone.

    w = (Q_behind - Q_ahead) / (A_full - A_ahead).

    Derived here: in the frame of a front of constant shape the mass flux is
    the same on both sides. With water at rest ahead it reduces to the
    expression the existing ``rapid-fill`` case uses, w = Q / (A_full - A0).
    It says nothing about the pressure behind the front.
    """
    return (q_behind - q_ahead) / (a_full - a_ahead)


# ── quasi-steady depressurization front ─────────────────────────────────────
def pressurized_length(stage: float, crown_dn: float, s0: float, sf: float,
                       length: float) -> float:
    """Length of pipe, measured up from the outfall, that runs full.

    Derived here. A pipe of slope S0 carries a steady discharge whose
    full-flow friction slope is Sf < S0, into a tailwater of level `stage`.
    Where the pipe is full the grade line rises upstream at Sf and the crown
    at S0, so they meet a distance (stage - crown_dn) / (S0 - Sf) above the
    outfall. Exact for steady flow; see :func:`quasi_steady_error` for a
    slowly falling tailwater.
    """
    if sf >= s0:
        raise ValueError("needs Sf < S0: otherwise the whole pipe stays full")
    return min(max((stage - crown_dn) / (s0 - sf), 0.0), length)


def quasi_steady_error(fall_rate: float, s0: float, sf: float, q: float,
                       a_full: float, a_normal: float) -> float:
    """Bound on the relative change of discharge caused by the moving front.

    The front moves at fall_rate / (S0 - Sf); the pipe behind it empties from
    A_full towards the normal-depth area, releasing at most
    (A_full - A_normal) times that speed. The ratio to q is the measure of how
    far the flow is from steady.
    """
    return (a_full - a_normal) * fall_rate / ((s0 - sf) * q)


# ── pipe-filling bore: momentum across the front ────────────────────────────
def circle_first_moment(h: float, d: float) -> float:
    """First moment of the flow area about the free surface, I = A * ybar.

    For a circular segment of depth h in a pipe of radius r, with half-angle
    phi (cos phi = 1 - h / r):   I = r^3 (sin phi - sin^3 phi / 3 - phi cos phi).
    Half full gives 2 r^3 / 3 and full gives pi r^3. Standard geometry; the
    tests check it against direct numerical integration.
    """
    r = 0.5 * d
    h = min(max(h, 0.0), d)
    phi = math.acos(1.0 - h / r)
    s = math.sin(phi)
    return r ** 3 * (s - s ** 3 / 3.0 - phi * math.cos(phi))


def filling_bore_head(q_behind: float, q_ahead: float, depth_ahead: float,
                      d: float) -> float:
    """Pressure head above the crown just behind a pipe-filling bore.

    Derived here from mass and momentum across the front, neglecting friction
    and the weight component along the slope over the length of the front.
    In the frame of the front, with relative approach speed (w - V0) ahead:

        g (I_full + A_full h_p - I_0) = A0 (w - V0)^2 (1 - A0 / A_full)

    A negative result means no pipe-filling bore exists for these values: the
    front is then a free-surface bore that leaves the pipe part full, and
    :func:`filling_front_speed` does not apply to it.
    """
    a_full, _ = circle_full(d)
    a0 = circle_area(depth_ahead, d)
    w = filling_front_speed(q_behind, q_ahead, a_full, a0)
    v0 = q_ahead / a0
    lhs = a0 * (w - v0) ** 2 * (1.0 - a0 / a_full) / G
    return (lhs - (circle_first_moment(d, d) - circle_first_moment(depth_ahead, d))) / a_full


def filling_bore_threshold(depth_ahead: float, d: float) -> float:
    """Smallest inflow into still water that makes the bore fill the pipe.

    Setting h_p = 0 in :func:`filling_bore_head` with water at rest ahead:
    Q_min^2 = g (I_full - I_0) A_full (A_full - A0) / A0.  Below it the
    frictionless jump conditions give a free-surface bore.
    """
    a_full, _ = circle_full(d)
    a0 = circle_area(depth_ahead, d)
    di = circle_first_moment(d, d) - circle_first_moment(depth_ahead, d)
    return math.sqrt(G * di * a_full * (a_full - a0) / a0)


def free_surface_bore(q: float, depth_ahead: float, d: float) -> tuple[float, float]:
    """(depth behind, speed) of a free-surface bore into still water.

    Mass and momentum across the front with both sides part full:
    q^2 A0 / (A1 (A1 - A0)) = g (I1 - I0),  s = q / (A1 - A0). Valid only for
    q below :func:`filling_bore_threshold`.
    """
    if q >= filling_bore_threshold(depth_ahead, d):
        raise ValueError("inflow at or above the pipe-filling threshold")
    a0 = circle_area(depth_ahead, d)
    i0 = circle_first_moment(depth_ahead, d)
    lo, hi = depth_ahead, d
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        a1 = circle_area(mid, d)
        f = G * (circle_first_moment(mid, d) - i0) * a1 * (a1 - a0) - q * q * a0
        if f < 0.0:
            lo = mid
        else:
            hi = mid
    y1 = 0.5 * (lo + hi)
    return y1, q / (circle_area(y1, d) - a0)
