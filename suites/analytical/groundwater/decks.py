#!/usr/bin/env python3
"""Engine input decks for the groundwater suite's engine-run cases.

One case has a deck: ``sorbing-front-retarded``. The deck is a strip of
quadrilateral cells one cell wide under the engine's 2D mesh aquifer
(``[2D_AQUIFER]``), with a fixed head on the edge at each end, a pollutant
entering with the inflow at a fixed concentration, longitudinal dispersion and
linear sorption. Every number comes from the case registry (``cases.py``);
nothing here is tuned.

How the registry's parameters map to the engine's input (engine source at
``openswmm.engine`` commit 01f61490, file and line in ENGINE_RUN_REPORT.md):

* ``[2D_AQUIFER]`` Ks is in mm/hr in an SI project, so K m/s is written
  times 3.6e6.
* ``[GW_TRANSPORT_PARAMS]`` takes the GRAIN density; the engine forms the
  bulk density as rho_s (1 - theta_s). The deck writes
  rho_s = rho_bulk / (1 - theta_s).
* ``[GW_SORPTION]`` Kd is in L/kg.
* The inlet is a ``[2D_AQUIFER_BOUNDARIES]`` HEAD edge with a
  ``[GW_BOUNDARY_QUALITY]`` CONC row: inflowing water carries the
  concentration. This is a flux inlet, not a fixed concentration.

The functions are pure: the same arguments give the same text.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from . import cases as C
from . import references as R

CASE_ID = "sorbing-front-retarded"
SPECIES = "Tracer"
C0 = 100.0                    # inflow concentration, mg/L (results are C / C0)
WIDTH = 2.5                   # strip width, m (one cell; the sides are no-flow)
SOIL_COLUMN = 21.0            # ground surface above the aquifer bottom, m
# The case states nothing about the unsaturated zone. These two set its
# equilibrium water content, and with it the specific yield the engine's
# explicit aquifer step is proportional to; the steady saturated flow and the
# solute do not depend on them (checked: see ENGINE_RUN_REPORT.md).
THETA_R = 0.0                 # residual water content
SORPTIVE_NUMBER = 50.0        # 1/m; a thin capillary fringe above the table
MM_PER_HR = 3.6e6             # m/s -> mm/hr
START = "01/01/2026"
END = "03/02/2026"            # 60 days after START
REPORT_STEP_H = 24
MAX_TIMESTEP = 60.0           # s; the aquifer's own stability step binds first


@dataclass(frozen=True)
class Strip:
    """One variant of the sorbing-front deck."""
    r: float                  # retardation factor asked for
    dx: float                 # cell length along the flow, m

    @property
    def n_cells(self) -> int:
        n = C.SF_L / self.dx
        if abs(n - round(n)) > 1e-9:
            raise ValueError(f"dx = {self.dx} does not divide {C.SF_L} m")
        return int(round(n))

    @property
    def kd_l_per_kg(self) -> float:
        return (self.r - 1.0) * C.SF_N / C.SF_RHO_B * 1000.0

    @property
    def grain_density(self) -> float:
        return C.SF_RHO_B / (1.0 - C.SF_N)

    @property
    def engine_r(self) -> float:
        """R as the engine forms it from the deck's numbers."""
        rho_b = self.grain_density * (1.0 - C.SF_N)
        return R.retardation_factor(self.kd_l_per_kg * 1.0e-3, rho_b, C.SF_N)

    @property
    def tag(self) -> str:
        return f"r{self.r:g}_dx{self.dx:g}".replace(".", "p")

    def centres(self) -> list[float]:
        return [(i + 0.5) * self.dx for i in range(self.n_cells)]


def boundary_heads() -> tuple[float, float]:
    """Heads at x = 0 and x = L: mean thickness SF_B, gradient SF_GRAD."""
    half = 0.5 * C.SF_GRAD * C.SF_L
    return C.SF_B + half, C.SF_B - half


def steady_head(x: float) -> float:
    """Steady water table between the two heads (the suite's Dupuit form)."""
    h1, h2 = boundary_heads()
    return R.dupuit_head(x, h1, h2, C.SF_L, 0.0, C.SF_K)


def seepage_velocity(x: float) -> float:
    """Seepage velocity of the steady unconfined strip at x, m/s."""
    h1, h2 = boundary_heads()
    return R.dupuit_flow(x, h1, h2, C.SF_L, 0.0, C.SF_K) / (C.SF_N * steady_head(x))


def build(strip: Strip, h5_name: str = "strip.h5") -> str:
    """The engine input file for one variant."""
    n = strip.n_cells
    h1, h2 = boundary_heads()
    L: list[str] = []
    add = L.append
    add("[TITLE]")
    add(f";; analytical/groundwater {CASE_ID}: R = {strip.r:g}, dx = {strip.dx:g} m, "
        f"{n} cells")
    add("")
    add("[OPTIONS]")
    for k, v in {
        "FLOW_UNITS": "CMS", "INFILTRATION": "HORTON", "FLOW_ROUTING": "DYNWAVE",
        "LINK_OFFSETS": "DEPTH", "MIN_SLOPE": "0", "ALLOW_PONDING": "NO",
        "SKIP_STEADY_STATE": "NO", "THREADS": "1", "IGNORE_QUALITY": "NO",
        "START_DATE": START, "START_TIME": "00:00:00",
        "REPORT_START_DATE": START, "REPORT_START_TIME": "00:00:00",
        "END_DATE": END, "END_TIME": "00:00:00",
        "REPORT_STEP": f"{REPORT_STEP_H:02d}:00:00",
        "WET_STEP": "01:00:00", "DRY_STEP": "01:00:00",
        "ROUTING_STEP": f"{MAX_TIMESTEP:g}",
    }.items():
        add(f"{k:<20s} {v}")
    add("")
    add("[POLLUTANTS]")
    add(";;Name Units Crain Cgw Crdii Kdecay SnowOnly CoPollut CoFrac Cdwf Cinit")
    add(f"{SPECIES}  MG/L  0  0  0  0  NO  *  0  0")
    add("")
    # A dry 1D network far from the strip: the routing parser needs one.
    add("[JUNCTIONS]")
    add("JD1     0     10        0          0         0")
    add("")
    add("[OUTFALLS]")
    add("OD1     0     FREE          NO")
    add("")
    add("[CONDUITS]")
    add("CD1     JD1   OD1  100     0.01   0   0   0")
    add("")
    add("[XSECTIONS]")
    add("CD1     CIRCULAR  1.0    0      0      0      1")
    add("")
    add("[COORDINATES]")
    add("JD1     -500   -500")
    add("OD1     -600   -500")
    add("")
    add("[2D_OPTIONS]")
    for k, v in {
        "INTEGRATOR": "EXPLICIT", "LTS_TIERS": "1",
        "MAX_TIMESTEP": f"{MAX_TIMESTEP:g}",
        "RAINFALL_MODE": "NONE", "EVAPORATION": "NO", "INFILTRATION": "NO",
        "REPORT_2D": "NO", "REPORT_2D_VARIABLES": "DEPTH GROUNDWATER",
        "OUTPUT_FILE": h5_name,
    }.items():
        add(f"{k:<22s} {v}")
    add("")
    add("[2D_VERTICES]")
    add(";;X  Y  Z   (ground surface; the aquifer bottom is at Z - Zs = 0)")
    for j in (0, 1):
        for i in range(n + 1):
            add(f"{i * strip.dx:.10g} {j * WIDTH:.10g} {SOIL_COLUMN:.10g}")
    add("")
    add("[2D_QUADS]")
    add(";;V1 V2 V3 V4 MANNINGS_N INIT_DEPTH   (counter-clockwise from the lower left)")
    for i in range(n):
        add(f"{i} {i + 1} {n + 1 + i + 1} {n + 1 + i} 0.03 0")
    add("")
    add("[2D_AQUIFER_OPTIONS]")
    add("CLOSURE CLOSED_FORM")
    add("GW_ET NONE")
    add("LINK_SEEPAGE NONE")
    add("")
    add("[2D_AQUIFER]")
    add(";;Scope Ks(mm/hr) Zs(m) ThetaS ThetaR Alpha(1/m) HG0(m)")
    soil = (f"{C.SF_K * MM_PER_HR:.10g}  {SOIL_COLUMN:.10g}  {C.SF_N:.10g}  "
            f"{THETA_R:.10g}  {SORPTIVE_NUMBER:.10g}")
    for i, x in enumerate(strip.centres(), start=1):
        add(f"CELL {i}  {soil}  HG0 {steady_head(x):.12g}")
    add("")
    add("[2D_AQUIFER_BOUNDARIES]")
    add(";; quad edge e joins local vertices (e+1)%4 and (e+2)%4: edge 2 is the")
    add(";; x = x_left side of a cell, edge 0 its x = x_right side")
    add(f"CELL 1 EDGE 2 HEAD CONST {h1:.12g}")
    add(f"CELL {n} EDGE 0 HEAD CONST {h2:.12g}")
    add("")
    add("[GW_TRANSPORT_OPTIONS]")
    add("TRANSPORT_POLLUTANTS YES")
    add("TRANSPORT_MSX NO")
    add("TRANSPORT_AGE NO")
    add("TRANSPORT_TEMPERATURE NO")
    add("DISPERSION YES")
    add("")
    add("[GW_TRANSPORT_PARAMS]")
    add(";;Scope RhoS Cs LambdaS As AlphaL AlphaT Dm")
    add(f"*  {strip.grain_density:.12g}  -  -  -  {C.SF_ALPHA_L:.10g}  0  0")
    add("")
    add("[GW_SORPTION]")
    add(";;Scope Species Kd(L/kg) Decay(1/day)")
    add(f"*  {SPECIES}  {strip.kd_l_per_kg:.12g}  0")
    add("")
    add("[GW_INITIAL_QUALITY]")
    add(f"*  SAT    {SPECIES}  0")
    add(f"*  UNSAT  {SPECIES}  0")
    add("")
    add("[GW_BOUNDARY_QUALITY]")
    add(";;Cell Edge Species CONC Value")
    add(f"1  2  {SPECIES}  CONC  {C0:.10g}")
    add(f"{n}  0  {SPECIES}  CONC  0")
    add("")
    add("[REPORT]")
    add("INPUT NO")
    add("CONTROLS NO")
    add("")
    return "\n".join(L)


def report_times_days() -> list[float]:
    """Days at which the deck writes a 2D report record (record 0 is t = 0)."""
    total = int(round((C.SF_DAYS[-1]) * 24 / REPORT_STEP_H))
    return [k * REPORT_STEP_H / 24.0 for k in range(total + 1)]


assert math.isclose(boundary_heads()[0] - boundary_heads()[1], C.SF_GRAD * C.SF_L)
