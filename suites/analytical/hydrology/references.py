#!/usr/bin/env python3
"""Closed-form hydrology references (SI; no engine, no file access).

    kinematic-wave hydrograph of a plane under constant rainfall excess
    nonlinear reservoir (SWMM subcatchment) under constant rainfall
    Green-Ampt infiltration under steady rain, with Mein-Larson ponding time

Standard library only. "Derived here" in a docstring means the expression was
obtained in this repository; ``tests/test_ref_hydrology.py`` checks each one
against numerical integration of its governing equation.
"""
from __future__ import annotations

import math

M_MANNING = 5.0 / 3.0


# ── kinematic wave on a plane ───────────────────────────────────────────────
def plane_alpha(slope: float, n: float) -> float:
    """alpha in q = alpha h^(5/3) for a wide plane, Manning, SI: sqrt(S) / n."""
    return math.sqrt(slope) / n


def plane_time_to_equilibrium(length: float, rain: float, alpha: float,
                              m: float = M_MANNING) -> float:
    """t_e = (L / (alpha i^(m-1)))^(1/m).

    Derived here by the method of characteristics for dh/dt + d(alpha h^m)/dx
    = i on an initially dry plane with no inflow at the top: along a
    characteristic h = i t and x = alpha i^(m-1) t^m, and the one from x = 0
    reaches x = L at t_e. The kinematic-wave solution of overland flow under
    steady rainfall (Henderson and Wooding 1964).
    """
    return (length / (alpha * rain ** (m - 1.0))) ** (1.0 / m)


def plane_depth(x: float, t: float, rain: float, alpha: float,
                m: float = M_MANNING) -> float:
    """Depth during rainfall: i t where the wave from the top has not arrived,
    the steady profile (i x / alpha)^(1/m) where it has."""
    return min(rain * t, (rain * x / alpha) ** (1.0 / m))


def plane_outflow_rising(t: float, length: float, rain: float, alpha: float,
                         m: float = M_MANNING) -> float:
    """Outflow per unit width while it rains: alpha (i t)^m up to t_e, then i L."""
    te = plane_time_to_equilibrium(length, rain, alpha, m)
    return alpha * (rain * t) ** m if t < te else rain * length


def plane_outflow_recession(t_after: float, length: float, rain: float,
                            alpha: float, m: float = M_MANNING) -> float:
    """Outflow per unit width a time t_after after rain stops at equilibrium.

    Derived here: with no rain each depth of the steady profile keeps its
    value and travels at m alpha h^(m-1); the one that reaches x = L at
    t_after started at x0 = q / i, so

        q / i + m alpha^(1/m) q^((m-1)/m) t_after = L

    which is solved for q by bisection. Valid when the rain lasted at least
    t_e (Morris and Woolhiser 1980 treat the partial-equilibrium case, which
    is not included here).
    """
    if t_after <= 0.0:
        return rain * length
    lo, hi = 0.0, rain * length
    for _ in range(200):
        q = 0.5 * (lo + hi)
        if q / rain + m * alpha ** (1.0 / m) * q ** ((m - 1.0) / m) * t_after < length:
            lo = q
        else:
            hi = q
    return 0.5 * (lo + hi)


def plane_equilibrium_storage(length: float, rain: float, alpha: float,
                              m: float = M_MANNING) -> float:
    """Water on the plane per unit width at equilibrium:
    integral of (i x / alpha)^(1/m) dx = (i / alpha)^(1/m) L^(1+1/m) m / (m + 1)."""
    return (rain / alpha) ** (1.0 / m) * length ** (1.0 + 1.0 / m) * m / (m + 1.0)


def plane_outflow_volume_rising(t: float, length: float, rain: float, alpha: float,
                                m: float = M_MANNING) -> float:
    """Cumulative outflow per unit width while it rains."""
    te = plane_time_to_equilibrium(length, rain, alpha, m)
    rise = lambda s: alpha * rain ** m * s ** (m + 1.0) / (m + 1.0)
    return rise(t) if t <= te else rise(te) + rain * length * (t - te)


# ── nonlinear reservoir ─────────────────────────────────────────────────────
def reservoir_coefficient(width: float, area: float, slope: float, n: float) -> float:
    """a in q = a (d - ds)^(5/3), runoff per unit area, SI: W sqrt(S) / (A n).

    SWMM's subcatchment runoff: Manning flow over a rectangular plane of
    width W, expressed per unit of subcatchment area (Rossman and Huber 2016,
    Reference Manual Volume I).
    """
    return width * math.sqrt(slope) / (area * n)


def reservoir_equilibrium_depth(rain: float, a: float) -> float:
    """Depth above depression storage at which runoff equals rainfall: (i / a)^(3/5)."""
    return (rain / a) ** (1.0 / M_MANNING)


def reservoir_time_to_depth(y: float, rain: float, a: float) -> float:
    """Time for the depth above depression storage to rise from 0 to y.

    Derived here. dy/dt = i - a y^(5/3) separates to
    t = integral 0..y of dy' / (i - a y'^(5/3)); expanding the integrand as a
    geometric series in r = a y^(5/3) / i < 1 and integrating term by term:

        t = (y / i) sum_{k>=0} r^k / (1 + 5 k / 3)

    This is exact but not an elementary closed form: the series converges for
    every depth below equilibrium, slowly near it. Summed to rounding.
    """
    r = a * y ** M_MANNING / rain
    if not 0.0 <= r < 1.0:
        raise ValueError("depth must be below the equilibrium depth")
    total, power, k = 0.0, 1.0, 0
    while True:
        term = power / (1.0 + M_MANNING * k)
        total += term
        if term < 1e-17 * total:
            break
        power *= r
        k += 1
    return y / rain * total


# ── Green-Ampt with ponding (Mein-Larson) ───────────────────────────────────
def mein_larson_ponding(rain: float, ks: float, suction: float,
                        deficit: float) -> tuple[float, float] | None:
    """(t_p, F_p): time and cumulative infiltration at ponding under steady rain.

    Mein and Larson (1973): before ponding all rain infiltrates, and ponding
    starts when the Green-Ampt capacity Ks (1 + psi dtheta / F) has fallen to
    the rain rate:  F_p = Ks psi dtheta / (i - Ks),  t_p = F_p / i.
    Returns None for i <= Ks, when the surface never ponds.
    """
    if rain <= ks:
        return None
    fp = ks * suction * deficit / (rain - ks)
    return fp / rain, fp


def green_ampt_time(f_cum: float, rain: float, ks: float, suction: float,
                    deficit: float) -> float:
    """Time at which cumulative infiltration reaches f_cum under steady rain.

    Before ponding t = F / i. After it, integrating dF/dt = Ks (1 + c / F),
    c = psi dtheta, from (t_p, F_p):

        Ks (t - t_p) = F - F_p - c ln((F + c) / (F_p + c))

    Green and Ampt (1911) with the ponding condition of Mein and Larson
    (1973). For ponding from the start (F_p = 0) it is the form the existing
    manufactured case ``grnampt-saturated-trajectory`` tabulates.
    """
    pond = mein_larson_ponding(rain, ks, suction, deficit)
    if pond is None or f_cum <= pond[1]:
        return f_cum / rain
    tp, fp = pond
    c = suction * deficit
    return tp + (f_cum - fp - c * math.log((f_cum + c) / (fp + c))) / ks


def green_ampt_cumulative(t: float, rain: float, ks: float, suction: float,
                          deficit: float) -> float:
    """Cumulative infiltration at time t (inverse of :func:`green_ampt_time`)."""
    pond = mein_larson_ponding(rain, ks, suction, deficit)
    if pond is None or t <= pond[0]:
        return rain * t
    lo, hi = pond[1], rain * t          # infiltration cannot exceed rainfall
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if green_ampt_time(mid, rain, ks, suction, deficit) < t:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def green_ampt_rate(f_cum: float, rain: float, ks: float, suction: float,
                    deficit: float) -> float:
    """Infiltration rate at cumulative infiltration f_cum: min(i, Ks (1 + c / F))."""
    if f_cum <= 0.0:
        return rain
    return min(rain, ks * (1.0 + suction * deficit / f_cum))
