#!/usr/bin/env python3
"""Engine input decks for the heat cases (deterministic text; no engine here).

One function per case returns a ``Deck``: the files of one engine run and the
numbers the grader needs about how it was built. The parameters come from the
case registry (``cases.py``) and the constants from ``references.py``; nothing
is read from a clock or a random source, so the same call gives the same text.

How each case is put into the engine (read from the engine's source, which
is named with each choice; ``ENGINE_RUN_REPORT.md`` has the detail):

    pond        a storage node with vertical sides and no inflow or outflow.
                Surface and radiative exchange act on storage nodes over
                node surface area and node volume (HeatFluxes.cpp), so area
                over volume is 1 / depth.
    two-body    one open rectangular conduit holding still water between two
                junctions at the same level. The bed's contact area is wetted
                perimeter times length (BedExchange.cpp), so the water-side
                capacity per unit bed area is rho c_p times hydraulic radius.
    daily       a flat reach held at a fixed level, fed at constant total flow
                by two inflows of constant, different temperature whose flows
                vary in opposition. [HEAT_SOURCES] refuses a time series and
                [INFLOWS] ignores a temperature row, so this is the only way
                an input file can make water temperature follow a sinusoid.
    ground      a two-triangle dry mesh over a saturated aquifer with the
                porous ground heat model and a prescribed surface-temperature
                series (experimental in the engine).

The network decks are in US units (FLOW_UNITS CFS): the climate state holds
air temperature in degF and wind in mph, and an SI deck's wind is divided by
1.608 on the way in, not 1.609344. The ground deck is SI, like the engine's
own mesh test decks.
"""
from __future__ import annotations

import datetime as _dt
import math
from dataclasses import dataclass, field
from pathlib import Path

from . import cases as C
from . import references as R

FT = 0.3048                      # m per ft (exact)
MPH = 0.44704                    # m/s per mph (exact; the engine's kMphToMs)
CFS = FT ** 3                    # m3/s per cfs
START = _dt.datetime(2026, 1, 1)
HEAT_COMPONENT = "org.hydrocouple.openswmm.heat"
SOLVERS = C.SOLVERS


@dataclass(frozen=True)
class Deck:
    name: str                    # stem of the .inp, .rpt and .out
    files: dict                  # file name -> text
    meta: dict = field(default_factory=dict)

    def write(self, folder: Path) -> Path:
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        for name, text in self.files.items():
            with open(folder / name, "w", newline="\n", encoding="utf-8") as fh:
                fh.write(text)
        return folder / f"{self.name}.inp"


def _g(x: float) -> str:
    return f"{x:.10g}"


def _hms(seconds: float) -> str:
    s = int(round(seconds))
    return f"{s // 3600:02d}:{s % 3600 // 60:02d}:{s % 60:02d}"


def _options(solver: str, days: int, routing_step: float, report_step: float,
             units: str = "CFS", extra: str = "", report_from_day: int = 0) -> str:
    end = START + _dt.timedelta(days=days)
    rep = START + _dt.timedelta(days=report_from_day)
    if routing_step > 300.0:
        # the engine caps the routing step at WET_STEP, 5 minutes by default
        extra += f"WET_STEP {_hms(routing_step)}\n"
    return (f"[OPTIONS]\nFLOW_UNITS {units}\nFLOW_ROUTING DYNWAVE\n"
            f"QUALITY_SOLVER {solver}\nHEAT_TRANSPORT ON\n"
            f"START_DATE {START:%m/%d/%Y}\nSTART_TIME 00:00:00\n"
            f"REPORT_START_DATE {rep:%m/%d/%Y}\nREPORT_START_TIME 00:00:00\n"
            f"END_DATE {end:%m/%d/%Y}\nEND_TIME 00:00:00\n"
            f"ROUTING_STEP {_g(routing_step)}\nREPORT_STEP {_hms(report_step)}\n"
            f"{extra}\n")


_REPORT = "[REPORT]\nINPUT NO\nNODES ALL\nLINKS ALL\n"


# ── 1. pond ─────────────────────────────────────────────────────────────────
POND_AREA_FT2 = 1000.0
POND_DAYS = 30                   # 11.9 time constants of the slowest set
POND_STEP = 60.0                 # routing step of the graded run, s
POND_SWEEP = (14400.0, 3600.0, 900.0, 10.0)  # other steps, for the dependence
POND_REPORT = 3600.0             # the report step cannot be below the routing step


def pond(forcing: str, solver: str = "LEGACY", routing_step: float = POND_STEP,
         days: int = POND_DAYS) -> Deck:
    """A still pond ``cases.POND_DEPTH`` deep under one of ``cases.POND_SETS``."""
    f, t0 = C.POND_SETS[forcing]
    name = "pond"
    depth_ft = C.POND_DEPTH / FT
    air_f = f.air_temp_c * 9.0 / 5.0 + 32.0
    wind = " ".join([_g(f.wind_m_per_s / MPH)] * 12)
    last = START + _dt.timedelta(days=days + 1)
    inp = (f"[TITLE]\nheat: pond-equilibrium-temperature, {forcing}, {solver}, "
           f"routing step {_g(routing_step)} s\n\n"
           + _options(solver, days, routing_step, max(POND_REPORT, routing_step))
           + f"[TEMPERATURE]\nTIMESERIES AIR\nWINDSPEED MONTHLY {wind}\n"
             f"HUMIDITY {_g(f.rel_humidity_pct)}\n\n"
             f"[TIMESERIES]\nAIR {START:%m/%d/%Y} 00:00 {_g(air_f)}\n"
             f"AIR {last:%m/%d/%Y} 00:00 {_g(air_f)}\n\n"
             ";; vertical sides: surface area over volume is 1 / depth\n"
             f"[STORAGE]\nPond 0 {_g(2 * depth_ft)} {_g(depth_ft)} FUNCTIONAL 0 0 "
             f"{_g(POND_AREA_FT2)} 0 0\n\n"
             ";; the engine needs an outlet; its inlet is above the water\n"
             "[OUTFALLS]\nOut 0 FREE NO\n\n"
             f"[CONDUITS]\nSpill Pond Out 100 0.013 {_g(1.8 * depth_ft)} 0 0\n\n"
             "[XSECTIONS]\nSpill CIRCULAR 0.5 0 0 0\n\n"
             f"[PROCESS_COMPONENTS]\n{HEAT_COMPONENT} config=\"{name}.heat\"\n\n"
           + _REPORT)
    heat = (f"[HEAT_SOURCES]\nINITIAL_STATE GLOBAL {_g(t0)}\n\n"
            "[HEAT_FLUXES]\nSURFACE_EXCHANGE ON\nRADIATIVE_EXCHANGE ON\n\n"
            "[RADIATIVE_FLUXES]\n"
            f"SHORTWAVE GLOBAL {_g(f.shortwave_w_per_m2)}\n"
            f"ALBEDO GLOBAL {_g(f.albedo)}\n"
            f"SHADE_FACTOR GLOBAL {_g(f.shade_factor)}\n"
            f"SKY_VIEW GLOBAL {_g(f.sky_view)}\n"
            f"EMISS_WATER GLOBAL {_g(f.emiss_water)}\n"
            f"EMISS_LANDCOVER GLOBAL {_g(f.emiss_landcover)}\n"
            f"ATM_EMISS_COEFF GLOBAL {_g(f.atm_emiss_coeff)}\n"
            f"ATM_LW_REFLECTION GLOBAL {_g(f.atm_lw_reflection)}\n")
    if f.cloud_fraction > 0.0:
        heat += ("\n[CLOUD_COVER]\n"
                 f"FRACTION GLOBAL {_g(f.cloud_fraction)}\n"
                 f"SW_ATTEN_K GLOBAL {_g(f.sw_atten_k)}\n"
                 f"SW_ATTEN_N GLOBAL {_g(f.sw_atten_n)}\n"
                 f"LW_CLOUD_K GLOBAL {_g(f.lw_cloud_k)}\n")
    return Deck(name, {f"{name}.inp": inp, f"{name}.heat": heat},
                {"node": "Pond", "report_step_s": max(POND_REPORT, routing_step), "days": days,
                 "routing_step_s": routing_step, "forcing": forcing, "solver": solver})


# ── 2. two-body relaxation ──────────────────────────────────────────────────
BED_WIDTH = 1.0                  # m; with BED_DEPTH the hydraulic radius is 0.25 m
BED_DEPTH = 0.5                  # m
BED_LENGTH = 100.0               # m
BED_DAYS = 30
BED_STEP = 60.0
BED_SWEEP = (3600.0, 5.0)
BED_REPORT = 600.0               # ten minutes, for the implied bed temperature;
#                                  the routing step when that is longer


def bed_hydraulic_radius() -> float:
    return BED_WIDTH * BED_DEPTH / (BED_WIDTH + 2.0 * BED_DEPTH)


def _sediment(y_bed: float, v_hyp: float) -> str:
    return ("[SEDIMENT_EXCHANGE]\n"
            f"GROUND_TEMPERATURE GLOBAL {_g(C.BED_TGR)}\n"
            f"BED_THICKNESS GLOBAL {_g(y_bed)}\n"
            f"HYPORHEIC_VELOCITY GLOBAL {_g(v_hyp)}\n")


def two_body(v_hyp: float, solver: str = "LEGACY", routing_step: float = BED_STEP,
             days: int = BED_DAYS) -> Deck:
    """Still water of hydraulic radius ``cases.BED_R`` over the default bed.

    The bed starts at its default, the ground temperature, as the case says.
    """
    assert abs(bed_hydraulic_radius() - C.BED_R) < 1e-12
    assert C.BED_TB0 == C.BED_TGR
    name = "bed"
    d, w, length = BED_DEPTH / FT, BED_WIDTH / FT, BED_LENGTH / FT
    inp = (f"[TITLE]\nheat: bed-two-body-relaxation, v_hyp {_g(v_hyp)} m/s, {solver}, "
           f"routing step {_g(routing_step)} s\n\n"
           + _options(solver, days, routing_step, max(BED_REPORT, routing_step))
           + ";; two junctions at one level hold the water in the reach still\n"
             f"[JUNCTIONS]\nA 0 {_g(4 * d)} {_g(d)} 0 0\nB 0 {_g(4 * d)} {_g(d)} 0 0\n\n"
             "[OUTFALLS]\nOut 0 FREE NO\n\n"
             f"[CONDUITS]\nReach A B {_g(length)} 0.013 0 0 0\n"
             f"Spill B Out 100 0.013 {_g(3 * d)} 0 0\n\n"
             f"[XSECTIONS]\nReach RECT_OPEN {_g(4 * d)} {_g(w)} 0 0\n"
             "Spill CIRCULAR 0.5 0 0 0\n\n"
             f"[PROCESS_COMPONENTS]\n{HEAT_COMPONENT} config=\"{name}.heat\"\n\n"
           + _REPORT)
    heat = (f"[HEAT_SOURCES]\nINITIAL_STATE GLOBAL {_g(C.BED_TW0)}\n\n"
            "[HEAT_FLUXES]\nSEDIMENT_EXCHANGE ON\n\n"
            + _sediment(R.BED_THICKNESS, v_hyp))
    return Deck(name, {f"{name}.inp": inp, f"{name}.heat": heat},
                {"link": "Reach", "report_step_s": max(BED_REPORT, routing_step), "days": days,
                 "routing_step_s": routing_step, "v_hyp": v_hyp, "solver": solver})


# ── 3. bed under a daily water-temperature cycle ────────────────────────────
DS_WIDTH = 2.0                   # m
DS_DEPTH = 0.10                  # m, held by the fixed stage at the outfall
DS_LENGTH = 500.0                # m
DS_FLOW = 0.008                  # m3/s, total; constant
DS_DAYS = 30                     # 13 start-up time constants of the slowest bed
DS_FIT_DAYS = 2                  # the sine fit uses the last whole days
DS_STEP = 1.0
DS_SWEEP = (10.0,)               # LEGACY, one variant: the step dependence
DS_REPORT = 300.0
DS_KNOT = 300.0                  # spacing of the inflow series


def daily_signal(y_bed: float, v_hyp: float, solver: str = "LEGACY",
                 routing_step: float = DS_STEP, days: int = DS_DAYS,
                 bed: bool = True) -> Deck:
    """A flat reach whose water follows T_m + dT sin(omega t), over a bed.

    ``bed=False`` switches the bed off: the control run that shows how well
    the heat balance of the water closes when nothing is exchanged.
    """
    name = "daily"
    d, w, length = DS_DEPTH / FT, DS_WIDTH / FT, DS_LENGTH / FT
    hot, cold = C.DS_TM + C.DS_DT, C.DS_TM - C.DS_DT
    rows = []
    n = int(round(days * R.DAY / DS_KNOT)) + 2          # one knot past the end
    for series, sign in (("QHOT", 1.0), ("QCOLD", -1.0)):
        for k in range(n):
            t = k * DS_KNOT
            when = START + _dt.timedelta(seconds=t)
            q = 0.5 * DS_FLOW * (1.0 + sign * math.sin(R.OMEGA_DAY * t)) / CFS
            rows.append(f"{series} {when:%m/%d/%Y} {when:%H:%M:%S} {q:.9f}")
    inp = (f"[TITLE]\nheat: bed-daily-signal, bed thickness {_g(y_bed)} m, v_hyp "
           f"{_g(v_hyp)} m/s, bed {'on' if bed else 'off'}, {solver}, routing step "
           f"{_g(routing_step)} s\n\n"
           + _options(solver, days, routing_step, DS_REPORT,
                      report_from_day=days - DS_FIT_DAYS)
           + ";; Hot and Cold carry water of constant temperature; their flows\n"
             ";; vary in opposition, so Mix receives a constant flow whose\n"
             ";; temperature is a sinusoid\n"
             f"[JUNCTIONS]\nHot 0 {_g(10 * d)} 0 0 0\nCold 0 {_g(10 * d)} 0 0 0\n"
             f"Mix 0 {_g(10 * d)} {_g(d)} 0 0\n\n"
             f"[OUTFALLS]\nOut 0 FIXED {_g(d)} NO\n\n"
             "[CONDUITS]\nFeedHot Hot Mix 10 0.013 0 0 0\n"
             "FeedCold Cold Mix 10 0.013 0 0 0\n"
             f"Reach Mix Out {_g(length)} 0.013 0 0 0\n\n"
             "[XSECTIONS]\nFeedHot DUMMY 0 0 0 0\nFeedCold DUMMY 0 0 0 0\n"
             f"Reach RECT_OPEN {_g(10 * d)} {_g(w)} 0 0\n\n"
             "[INFLOWS]\nHot FLOW QHOT FLOW 1.0 1.0\nCold FLOW QCOLD FLOW 1.0 1.0\n\n"
             f"[PROCESS_COMPONENTS]\n{HEAT_COMPONENT} config=\"{name}.heat\"\n\n"
           + _REPORT + "\n[TIMESERIES]\n" + "\n".join(rows) + "\n")
    heat = (f"[HEAT_SOURCES]\nINITIAL_STATE GLOBAL {_g(C.DS_TM)}\n"
            f"EXTERNAL_INFLOW GLOBAL {_g(C.DS_TM)}\n"
            f"EXTERNAL_INFLOW NODE Hot {_g(hot)}\n"
            f"EXTERNAL_INFLOW NODE Cold {_g(cold)}\n\n"
            f"[HEAT_FLUXES]\nSEDIMENT_EXCHANGE {'ON' if bed else 'OFF'}\n\n"
            + _sediment(y_bed, v_hyp))
    return Deck(name, {f"{name}.inp": inp, f"{name}.heat": heat},
                {"link": "Reach", "node": "Mix", "report_step_s": DS_REPORT,
                 "days": days, "fit_days": DS_FIT_DAYS, "routing_step_s": routing_step,
                 "y_bed": y_bed, "v_hyp": v_hyp, "solver": solver, "bed": bed,
                 "width_m": DS_WIDTH, "length_m": DS_LENGTH})


# ── 4. ground column ────────────────────────────────────────────────────────
GC_POROSITY = 0.40
GC_GRAIN_DENSITY = 2650.0        # kg/m3   (engine default, GwTransportData.hpp)
GC_GRAIN_SPECIFIC_HEAT = 880.0   # J/kg/K  (engine default)
GC_WATER_CONDUCTIVITY = 0.606    # W/m/K   (engine default)
GC_LAYERS = 128                  # the engine's maximum
GC_THICKNESS = 1.28              # m: 1 cm layers, which the engine makes uniform
GC_DAYS = 20
GC_STEP = 15.0
GC_SWEEP = (60.0, 300.0)         # at one diffusivity: the step dependence
GC_REPORT = 300.0
GC_KNOT = 300.0


def ground_capacity() -> float:
    """Volumetric heat capacity of the saturated column, J/m3/K.

    The engine's rule (PorousHeat.cpp): grains plus water, no air term.
    """
    return ((1.0 - GC_POROSITY) * GC_GRAIN_DENSITY * GC_GRAIN_SPECIFIC_HEAT
            + GC_POROSITY * R.WATER_DENSITY * R.WATER_SPECIFIC_HEAT)


def ground_grain_conductivity(alpha: float) -> float:
    """Grain conductivity that gives the column the diffusivity ``alpha``.

    The engine's ARITHMETIC mixing for a saturated layer is
    lambda = (1 - n) lambda_s + n lambda_w; this inverts it for lambda_s.
    """
    return ((alpha * ground_capacity() - GC_POROSITY * GC_WATER_CONDUCTIVITY)
            / (1.0 - GC_POROSITY))


def ground_column(alpha: float, routing_step: float = GC_STEP,
                  days: int = GC_DAYS) -> Deck:
    """A saturated ground column under ``cases.GC_TM`` +- ``cases.GC_DT`` degC."""
    name = "ground"
    end = START + _dt.timedelta(days=days)
    rep = START + _dt.timedelta(days=days - 1)
    rows = []
    n = int(round(days * R.DAY / GC_KNOT)) + 2
    for k in range(n):
        t = k * GC_KNOT
        when = START + _dt.timedelta(seconds=t)
        value = C.GC_TM + C.GC_DT * math.sin(R.OMEGA_DAY * t)
        rows.append(f"TSURF {when:%m/%d/%Y} {when:%H:%M:%S} {value:.9f}")
    inp = (f"[TITLE]\nheat: ground-column-daily-signal, diffusivity {_g(alpha)} m2/s, "
           f"routing step {_g(routing_step)} s\n\n"
           "[OPTIONS]\nFLOW_UNITS CMS\nFLOW_ROUTING DYNWAVE\nHEAT_TRANSPORT YES\n"
           "IGNORE_2D NO\n"
           f"START_DATE {START:%m/%d/%Y}\nSTART_TIME 00:00:00\n"
           f"REPORT_START_DATE {rep:%m/%d/%Y}\nREPORT_START_TIME 00:00:00\n"
           f"END_DATE {end:%m/%d/%Y}\nEND_TIME 00:00:00\n"
           f"ROUTING_STEP {_g(routing_step)}\nREPORT_STEP {_hms(GC_REPORT)}\n\n"
           "[2D_OPTIONS]\nMOMENTUM_EQUATION LOCAL_INERTIAL\n"
           f"MAX_TIMESTEP {_g(routing_step)}\nLTS_TIERS 1\nEVAPORATION NO\n"
           f"INFILTRATION NO\nREPORT_2D YES\nOUTPUT_FILE {name}.2d.h5\n"
           "OUTPUT_PRECISION FLOAT64\nREPORT_2D_VARIABLES DEPTH GROUNDWATER HEAT\n\n"
           ";; a flat, dry mesh of two triangles\n"
           "[2D_VERTICES]\n0 0 0\n10 0 0\n10 10 0\n0 10 0\n\n"
           "[2D_TRIANGLES]\n0 1 2 .03 0\n0 2 3 .03 0\n\n"
           "[2D_AQUIFER_OPTIONS]\nCLOSURE CLOSED_FORM\nGW_ET NONE\nLINK_SEEPAGE NONE\n\n"
           ";; water table at the surface: every layer is saturated and at rest\n"
           f"[2D_AQUIFER]\n* 36 {_g(GC_THICKNESS)} {_g(GC_POROSITY)} .1 2 HG0 "
           f"{_g(GC_THICKNESS)} C_LOSS 0\n\n"
           "[GW_TRANSPORT_OPTIONS]\nTHERMAL_MODEL POROUS_EQUILIBRIUM\n"
           f"THERMAL_LAYERS {GC_LAYERS}\nTHERMAL_MIXING ARITHMETIC\n"
           f"THERMAL_MAX_STEP {_g(routing_step)}\nCONDUCTION YES\n"
           "LATERAL_CONDUCTION NO\nDISPERSION NO\nSOIL_ET_HEAT SENSIBLE_ONLY\n"
           "SURFACE_THERMAL_BC TIMESERIES TSURF\nDEEP_THERMAL_BC ADIABATIC\n\n"
           ";; grain density, specific heat, conductivity\n"
           f"[GW_TRANSPORT_PARAMS]\n* {_g(GC_GRAIN_DENSITY)} {_g(GC_GRAIN_SPECIFIC_HEAT)} "
           f"{ground_grain_conductivity(alpha):.9g}\n\n"
           f"[GW_INITIAL_QUALITY]\n* SAT __TEMPERATURE__ {_g(C.GC_TM)}\n"
           f"* UNSAT __TEMPERATURE__ {_g(C.GC_TM)}\n\n"
           "[TIMESERIES]\n" + "\n".join(rows) + "\n")
    return Deck(name, {f"{name}.inp": inp},
                {"h5": f"{name}.2d.h5", "report_step_s": GC_REPORT, "days": days,
                 "routing_step_s": routing_step, "alpha": alpha,
                 "layer_thickness_m": GC_THICKNESS / GC_LAYERS})
