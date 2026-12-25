#!/usr/bin/env python3
"""Closed-form references for LID units (no engine, no file access).

    drawdown of a storage layer through an underdrain
    steady flux balance of a unit under constant inflow
    a fill-and-drain event of a storage layer with seepage, by layer

Any consistent units; the cases use millimetres and hours. The underdrain law
assumed throughout is

    q = C (h - Hd)^n   for h > Hd, else 0

with h the water level in the storage layer above its bottom, Hd the drain
offset, and q a depth rate over the unit's area. C carries units that depend
on n. This is the orifice-type law the SWMM documentation describes for LID
underdrains; n = 0.5 is the orifice case.

Standard library only. "Derived here" means the expression was obtained in
this repository; ``tests/test_ref_lid.py`` checks each one against numerical
integration of the layer balance.
"""
from __future__ import annotations

import math


def void_fraction(void_ratio: float) -> float:
    """Voids per total volume from voids per solid volume: e / (1 + e)."""
    return void_ratio / (1.0 + void_ratio)


def drain_rate(h: float, c: float, n: float, offset: float) -> float:
    return c * (h - offset) ** n if h > offset else 0.0


# ── drawdown through the drain alone ────────────────────────────────────────
def drawdown_level(t: float, h0: float, c: float, n: float, offset: float,
                   phi: float) -> float:
    """Water level in a storage layer draining through its underdrain only.

    Derived here from phi dh/dt = -C (h - Hd)^n with h(0) = h0 > Hd. With
    y = h - Hd and y0 = h0 - Hd:

        n = 1:      y = y0 exp(-C t / phi)
        n != 1:     y^(1-n) = y0^(1-n) - (1 - n) C t / phi

    For n < 1 the level reaches the drain offset in the finite time
    :func:`drawdown_time` and stays there; for n = 0.5,
    sqrt(y) = sqrt(y0) - C t / (2 phi).
    """
    y0 = h0 - offset
    if y0 <= 0.0:
        return h0
    if n == 1.0:
        return offset + y0 * math.exp(-c * t / phi)
    base = y0 ** (1.0 - n) - (1.0 - n) * c * t / phi
    if n < 1.0:
        return offset + (base ** (1.0 / (1.0 - n)) if base > 0.0 else 0.0)
    return offset + base ** (1.0 / (1.0 - n))


def drawdown_time(h0: float, c: float, n: float, offset: float, phi: float) -> float:
    """Time for the level to fall to the drain offset (n < 1):
    phi (h0 - Hd)^(1-n) / ((1 - n) C); for n = 0.5, 2 phi sqrt(h0 - Hd) / C."""
    if n >= 1.0:
        return math.inf
    return phi * (h0 - offset) ** (1.0 - n) / ((1.0 - n) * c)


# ── steady balance under constant inflow ────────────────────────────────────
def steady_balance(inflow: float, ksat: float, seepage: float, c: float, n: float,
                   offset: float, thickness: float) -> dict:
    """Steady fluxes and storage level of a soil-over-storage unit.

    Derived here from continuity alone, layer by layer, with no evaporation:

        infiltration = min(inflow, Ksat)            the soil passes at most Ksat
        overflow     = inflow - infiltration        the surface spills the rest
        seepage      = min(infiltration, seepage capacity)
        drain        = infiltration - seepage
        level        = Hd + (drain / C)^(1/n)       where the drain law carries it

    A steady state needs the storage layer to carry the percolation without
    filling: the level must stay below the layer thickness, otherwise
    ``ValueError`` is raised (the unit then backs up and the balance above
    does not describe it).
    """
    infiltration = min(inflow, ksat)
    seep = min(infiltration, seepage)
    drain = infiltration - seep
    level = offset + (drain / c) ** (1.0 / n) if drain > 0.0 else 0.0
    if level > thickness:
        raise ValueError("storage layer cannot pass the percolation: it fills")
    return {"infiltration": infiltration, "overflow": inflow - infiltration,
            "seepage": seep, "drain": drain, "level": level}


def steady_soil_moisture(percolation: float, ksat: float, porosity: float,
                         slope: float) -> float:
    """Moisture at which percolation Ksat exp(-slope (porosity - theta)) equals a rate.

    theta = porosity - ln(Ksat / percolation) / slope. Conditional on that
    exponential form of the conductivity-moisture relation, which is an
    assumption of the case and must be confirmed against the engine.
    """
    return porosity - math.log(ksat / percolation) / slope


# ── fill and drain of a storage layer with seepage (n = 1/2) ────────────────
class StorageEvent:
    """Constant inflow for a while into an empty storage layer, then none.

    The layer has void fraction phi, constant seepage f through its bottom
    while it holds water, and an underdrain q = C sqrt(h - Hd). Inflow i > f
    for 0 <= t < t_rain. Derived here, with u = sqrt(h - Hd) above the offset:

        filling below the drain   phi dh/dt = i - f
        filling above it          2 phi u du/dt = (i - f) - C u
              t - t1 = (2 phi / C) [ -u - (a / C) ln(1 - C u / a) ],  a = i - f
        draining above the drain  2 phi u du/dt = -(f + C u)
              t - t_rain = (2 phi / C) [ (u_r - u) - (f / C) ln((f + C u_r) / (f + C u)) ]
        draining below it         phi dh/dt = -f

    The implicit relations are inverted by bisection. Requires the rain to
    last until the level is above the drain offset.
    """

    def __init__(self, inflow: float, t_rain: float, seepage: float, c: float,
                 offset: float, phi: float):
        if inflow <= seepage:
            raise ValueError("inflow must exceed seepage for the layer to fill")
        self.i, self.t_rain, self.f, self.c = inflow, t_rain, seepage, c
        self.hd, self.phi = offset, phi
        self.a = inflow - seepage
        self.t1 = phi * offset / self.a                 # level reaches the drain
        if t_rain <= self.t1:
            raise ValueError("rain ends before the level reaches the drain offset")
        self.u_rain = self._u_fill(t_rain)
        self.t2 = t_rain + self._t_drain(0.0)           # level back at the offset
        self.t3 = self.t2 + phi * offset / seepage if seepage > 0.0 else math.inf

    def _t_fill(self, u: float) -> float:
        k = self.c * u / self.a
        return self.t1 + 2.0 * self.phi / self.c * (-u - self.a / self.c * math.log1p(-k))

    def _u_fill(self, t: float) -> float:
        lo, hi = 0.0, self.a / self.c                   # asymptote
        for _ in range(200):
            mid = 0.5 * (lo + hi)
            if mid < hi and self._t_fill(mid) < t:
                lo = mid
            else:
                hi = mid
        return 0.5 * (lo + hi)

    def _t_drain(self, u: float) -> float:
        ur = self.u_rain
        if self.f == 0.0:
            return 2.0 * self.phi / self.c * (ur - u)
        return 2.0 * self.phi / self.c * (
            (ur - u) - self.f / self.c * math.log((self.f + self.c * ur) / (self.f + self.c * u)))

    def level(self, t: float) -> float:
        if t <= 0.0:
            return 0.0
        if t <= self.t1:
            return self.a * t / self.phi
        if t <= self.t_rain:
            return self.hd + self._u_fill(t) ** 2
        if t < self.t2:
            lo, hi = 0.0, self.u_rain
            for _ in range(200):
                mid = 0.5 * (lo + hi)
                if self._t_drain(mid) > t - self.t_rain:
                    lo = mid
                else:
                    hi = mid
            return self.hd + (0.5 * (lo + hi)) ** 2
        return max(0.0, self.hd - self.f * (t - self.t2) / self.phi)

    def drain_rate(self, t: float) -> float:
        return drain_rate(self.level(t), self.c, 0.5, self.hd)

    def budget(self, t: float) -> dict:
        """Cumulative depths at time t; drain volume closes the balance."""
        inflow = self.i * min(max(t, 0.0), self.t_rain)
        seep = self.f * min(max(t, 0.0), self.t3)
        stored = self.phi * self.level(t)
        return {"inflow": inflow, "seepage": seep, "stored": stored,
                "drain": inflow - seep - stored}
