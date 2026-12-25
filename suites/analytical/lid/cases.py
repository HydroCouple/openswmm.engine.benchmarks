#!/usr/bin/env python3
"""Case registry of the LID suite (reference only; no engine runs).

Three cases with closed-form references and four planned comparisons with
open monitoring datasets. For the planned cases nothing is stored here but
the dataset's identifier, its licence as the catalogue states it, and what
would be compared; no data file was downloaded.
"""
from __future__ import annotations

from pathlib import Path

from suites.analytical import refkit
from suites.analytical.refkit import Formula, RefCase, Table, sig

from . import references as R

SUITE = "analytical/lid"
GENERATOR = "python -m suites.analytical.lid.suite --gen-refs"
CASES_DIR = Path(__file__).resolve().parent / "cases"
DOMAIN = "LID"
_NO_EVIDENCE = "a first proposal with no engine evidence."

_LAW = """
The underdrain law assumed is q = C (h - Hd)^n, with h the water level in the
storage layer above its bottom, Hd the drain offset and q a depth rate over
the unit's area: the orifice-type equation that Niazi et al. (2017) describe
for the SWMM LID module, in the form of the SWMM user's manual. C has units
that depend on n; here lengths are millimetres and times hours. How the engine
defines h for each unit type (and whether saturated soil above the storage
layer adds to it) must be checked when the deck is written.
"""

_NIAZI = ("niazi2017", "description of the SWMM LID module: layers, "
                       "exponential percolation, constant seepage, "
                       "orifice-type underdrain")
_ROSSMAN = ("rossman2010lid", "the SWMM LID representation")
_MANUAL = ("rossmansimon2022um", "LID control parameters, including the "
                                 "drain coefficient, exponent and offset")

# ── drawdown ────────────────────────────────────────────────────────────────
DD_H0, DD_HD, DD_PHI = 300.0, 50.0, 0.4
DD_C_HALF, DD_C_ONE = 2.0, 0.1
DD_T = R.drawdown_time(DD_H0, DD_C_HALF, 0.5, DD_HD, DD_PHI)


def _drawdown() -> Table:
    rows = []
    for i in range(0, 33):
        t = i * 0.25
        h_half = R.drawdown_level(t, DD_H0, DD_C_HALF, 0.5, DD_HD, DD_PHI)
        h_one = R.drawdown_level(t, DD_H0, DD_C_ONE, 1.0, DD_HD, DD_PHI)
        rows.append((t, h_half, R.drain_rate(h_half, DD_C_HALF, 0.5, DD_HD),
                     h_one, R.drain_rate(h_one, DD_C_ONE, 1.0, DD_HD)))
    return Table(("t_h", "level_n05_mm", "drain_n05_mm_per_h", "level_n1_mm",
                  "drain_n1_mm_per_h"), rows,
                 (f"n = 0.5: level reaches the drain offset at {DD_T:.9g} h",))


# ── steady balance ──────────────────────────────────────────────────────────
SB_KSAT, SB_SEEP, SB_C, SB_N, SB_HD, SB_THICK = 50.0, 2.0, 4.0, 0.5, 50.0, 400.0
SB_PORO, SB_SLOPE = 0.45, 40.0
SB_INFLOWS = (1.0, 5.0, 10.0, 20.0, 40.0, 50.0, 80.0, 160.0)


def _steady() -> Table:
    rows = []
    for i in SB_INFLOWS:
        b = R.steady_balance(i, SB_KSAT, SB_SEEP, SB_C, SB_N, SB_HD, SB_THICK)
        rows.append((i, b["infiltration"], b["overflow"], b["seepage"], b["drain"],
                     b["level"],
                     R.steady_soil_moisture(b["infiltration"], SB_KSAT, SB_PORO, SB_SLOPE)))
    return Table(("inflow_mm_per_h", "infiltration_mm_per_h", "overflow_mm_per_h",
                  "seepage_mm_per_h", "drain_mm_per_h", "storage_level_mm",
                  "soil_moisture_if_exponential"), rows)


# ── fill and drain event ────────────────────────────────────────────────────
EV_I, EV_TR, EV_F, EV_C, EV_HD, EV_PHI = 30.0, 3.0, 2.0, 4.0, 50.0, 0.4
EVENT = R.StorageEvent(EV_I, EV_TR, EV_F, EV_C, EV_HD, EV_PHI)


def _event() -> Table:
    rows = []
    t_end = 0.25 * (int(EVENT.t3 / 0.25) + 2)
    t = 0.0
    while t <= t_end + 1e-9:
        b = EVENT.budget(t)
        rows.append((t, EVENT.level(t), EVENT.drain_rate(t), b["inflow"],
                     b["seepage"], b["drain"], b["stored"]))
        t += 0.25
    return Table(("t_h", "level_mm", "drain_mm_per_h", "cum_inflow_mm",
                  "cum_seepage_mm", "cum_drain_mm", "stored_mm"), rows,
                 (f"level reaches the drain at {EVENT.t1:.9g} h, returns to it at "
                  f"{EVENT.t2:.9g} h, layer empty at {EVENT.t3:.9g} h",
                  f"level when the inflow stops: {EVENT.level(EV_TR):.9g} mm"))


def _planned(case_id, title, data_key, what, compare, unit, extra_sources=()):
    ref = refkit.literature.REFS[data_key]
    return RefCase(
        id=case_id, title=title, domain=DOMAIN, status=refkit.STATUS_PLANNED,
        reference_class="observed",
        statement=what,
        model=f"""
{unit} To be set up from the dataset's own documentation: geometry, layer
thicknesses and materials are not recorded here, because the catalogue
recorded what the dataset contains, not the design values. Parameters that
were not measured must be listed as calibrated, and calibration and
validation periods kept apart.
""",
        measured=compare,
        metric="Observed fit, reported and not gated: Nash-Sutcliffe "
               "efficiency and volume error per event and over the record, "
               "with the split between calibration and validation stated.",
        tolerance={"gate": "report",
                   "basis": "a monitoring dataset supports validation, not "
                            "verification; no limit is proposed before a "
                            "first comparison."},
        sources=((data_key, "the dataset"),) + tuple(extra_sources),
        planned={
            "dataset_doi": ref["doi"],
            "licence": ref["licence"],
            "data": "not downloaded; no file from the dataset is stored in "
                    "this repository",
            "needs": "download under the stated licence, a record of the "
                     "version used, and the site's design values",
        },
    )


CASES: list[RefCase] = [
    RefCase(
        id="storage-drawdown-underdrain",
        title="Storage-layer drawdown through an underdrain (orifice-type drain law)",
        domain=DOMAIN, status=refkit.STATUS_REFERENCE,
        statement=f"""
A storage layer starts with water {DD_H0:g} mm deep and empties through its
underdrain, with no inflow and no seepage. With the drain exponent 0.5 (an
orifice) the square root of the head on the drain falls linearly and the
level reaches the drain offset in a finite time; with exponent 1 it decays
exponentially. Both are tabulated. The case isolates the drain law and the
layer's void fraction from everything else in an LID unit.
""",
        model=_LAW + f"""
A unit with a storage layer only (a rain barrel, or an infiltration trench
with zero seepage), void fraction {DD_PHI:g} (void ratio
{DD_PHI / (1 - DD_PHI):.4g}), drain offset {DD_HD:g} mm, initial level
{DD_H0:g} mm, no rain. Whether the engine lets a storage layer start with
water in it must be checked; if not, fill it first and take t = 0 when the
inflow stops. No deck has been written.
""",
        formulas=(
            Formula("Drawdown",
                    "phi dh/dt = -C (h - Hd)^n\n"
                    "n = 0.5:  sqrt(h - Hd) = sqrt(h0 - Hd) - C t / (2 phi),   "
                    "T = 2 phi sqrt(h0 - Hd) / C\n"
                    "n = 1:    h - Hd = (h0 - Hd) exp(-C t / phi)",
                    "derived here by separating variables; exact for the "
                    "stated exponents. The tests compare both with a "
                    "Runge-Kutta integration."),
        ),
        parameters={"initial_level_mm": DD_H0, "drain_offset_mm": DD_HD,
                    "void_fraction": DD_PHI, "coefficient_n05": DD_C_HALF,
                    "coefficient_n1": DD_C_ONE, "emptying_time_n05_h": sig(DD_T)},
        assumptions="No inflow, seepage or evaporation; the drain law holds "
                    "down to the offset; water below the offset stays.",
        measured="Storage level and drain flow every 15 minutes for 8 hours.",
        metric="Maximum level error as a fraction of the initial head on the "
               "drain; error of the time the drain stops; drained volume "
               "against the change in storage.",
        tolerance={"level_frac_of_initial_head": 0.02, "emptying_time_frac": 0.03,
                   "volume_balance_frac": 0.001, "basis": _NO_EVIDENCE},
        sources=(_NIAZI, _MANUAL, _ROSSMAN),
        columns={"t_h": "time", "level_n05_mm": "storage level, exponent 0.5",
                 "drain_n05_mm_per_h": "drain flow, exponent 0.5",
                 "level_n1_mm": "storage level, exponent 1",
                 "drain_n1_mm_per_h": "drain flow, exponent 1"},
        table=_drawdown,
        related="`exfil-storage-constant-area` and the other exfiltration "
                "cases of the manufactured suite cover seepage from storage "
                "nodes, not LID units.",
    ),
    RefCase(
        id="steady-ponding-percolation-balance",
        title="Steady flux balance of a soil-over-storage unit under constant inflow",
        domain=DOMAIN, status=refkit.STATUS_REFERENCE,
        statement=f"""
A bioretention-type unit (surface, soil, storage with underdrain) receives a
constant inflow long enough to reach a steady state. Continuity then fixes
every flux: the soil passes the inflow up to its saturated conductivity
({SB_KSAT:g} mm/h), the surface spills the rest, the native soil takes its
seepage rate and the underdrain the remainder, at the storage level the drain
law needs for that flow. The table gives the fluxes for eight inflow rates,
below and above the soil's capacity.
""",
        model=_LAW + f"""
One LID unit occupying its whole subcatchment, with soil conductivity
{SB_KSAT:g} mm/h, seepage {SB_SEEP:g} mm/h, drain coefficient {SB_C:g},
exponent {SB_N:g}, offset {SB_HD:g} mm, storage thickness {SB_THICK:g} mm, no
evaporation. Constant rain at each tabulated rate until the fluxes stop
changing; a berm high enough that the surface reaches a steady ponded depth
and then spills. No deck has been written.
""",
        formulas=(
            Formula("Fluxes at steady state",
                    "infiltration = min(i, Ksat)\n"
                    "overflow     = i - infiltration\n"
                    "seepage      = min(infiltration, f_seep)\n"
                    "drain        = infiltration - seepage\n"
                    "level        = Hd + (drain / C)^(1/n)",
                    "derived here from continuity of each layer at steady "
                    "state, and the long-time limit of Green-Ampt "
                    "infiltration (rate tends to Ksat). No paper that checks "
                    "the SWMM LID module against a steady balance was found "
                    "by the catalogue."),
            Formula("Soil moisture, conditional",
                    "theta = porosity - ln(Ksat / infiltration) / slope",
                    "inverts percolation = Ksat exp(-slope (porosity - theta)). "
                    "Niazi et al. (2017) describe the relation as exponential "
                    "with a user conductivity slope; this exact form is an "
                    "assumption of the case, to be confirmed against the "
                    "engine before the column is used."),
        ),
        parameters={"ksat_mm_per_h": SB_KSAT, "seepage_mm_per_h": SB_SEEP,
                    "drain_coefficient": SB_C, "drain_exponent": SB_N,
                    "drain_offset_mm": SB_HD, "storage_thickness_mm": SB_THICK,
                    "soil_porosity": SB_PORO, "conductivity_slope": SB_SLOPE},
        assumptions="""
Steady state, no evaporation, storage able to carry the percolation without
filling (true for every row). The fluxes do not depend on layer thicknesses,
porosities or the suction head, which only set how long the steady state
takes to reach. The soil moisture column also needs moisture above field
capacity, where the engine may cut percolation off.
""",
        measured="Infiltration, surface overflow, seepage, drain flow and "
                 "storage level once steady, at each inflow rate.",
        metric="Each flux as a fraction of the inflow; the fluxes must sum "
               "to the inflow.",
        tolerance={"flux_frac_of_inflow": 0.01, "balance_frac": 0.001,
                   "storage_level_mm": 2.0, "basis": _NO_EVIDENCE},
        sources=(_NIAZI, _ROSSMAN, _MANUAL),
        columns={"inflow_mm_per_h": "constant inflow over the unit's area",
                 "infiltration_mm_per_h": "surface to soil",
                 "overflow_mm_per_h": "surface overflow",
                 "seepage_mm_per_h": "storage to native soil",
                 "drain_mm_per_h": "underdrain flow",
                 "storage_level_mm": "steady water level in the storage layer",
                 "soil_moisture_if_exponential": "steady soil moisture under the "
                                                 "assumed percolation law"},
        table=_steady,
    ),
    RefCase(
        id="storage-event-layer-balance",
        title="Fill-and-drain event of a storage layer with seepage and "
              "underdrain: level and mass balance",
        domain=DOMAIN, status=refkit.STATUS_REFERENCE,
        statement=f"""
An empty storage layer receives {EV_I:g} mm/h for {EV_TR:g} hours and then
nothing. It seeps to the native soil at {EV_F:g} mm/h whenever it holds water
and drains through an orifice-type underdrain once the level passes the drain
offset. Each of the four phases (filling below the drain, filling above it,
draining above it, seeping out below it) has a closed form, so the level and
the running totals of inflow, seepage, drain flow and storage are known
throughout. The case tests the layer's mass balance over a whole event,
including the two changes of regime at the drain offset.
""",
        model=_LAW + f"""
An infiltration-trench-type unit whose surface passes inflow straight to
storage: void fraction {EV_PHI:g}, seepage {EV_F:g} mm/h, drain coefficient
{EV_C:g}, exponent 0.5, offset {EV_HD:g} mm, thick enough not to fill (the
level peaks near {EVENT.level(EV_TR):.0f} mm). Recent SWMM builds satisfy
native-soil seepage before underdrain flow, which is what the balance here
does. No deck has been written.
""",
        formulas=(
            Formula("Level, with u = sqrt(h - Hd) and a = i - f",
                    "filling, h < Hd:   phi dh/dt = a\n"
                    "filling, h > Hd:   t - t1 = (2 phi / C) [-u - (a / C) ln(1 - C u / a)]\n"
                    "draining, h > Hd:  t - t_r = (2 phi / C) [(u_r - u) - (f / C) "
                    "ln((f + C u_r) / (f + C u))]\n"
                    "draining, h < Hd:  phi dh/dt = -f",
                    "derived here by separating variables in the layer "
                    "balance phi dh/dt = inflow - f - C sqrt(h - Hd); the "
                    "implicit forms are inverted by bisection. The tests "
                    "compare the level and the drained volume with a "
                    "Runge-Kutta integration."),
            Formula("Mass balance",
                    "cum_inflow = cum_seepage + cum_drain + stored",
                    "continuity; the drained volume in the table is obtained "
                    "from it and checked independently in the tests."),
        ),
        parameters={"inflow_mm_per_h": EV_I, "inflow_duration_h": EV_TR,
                    "seepage_mm_per_h": EV_F, "drain_coefficient": EV_C,
                    "drain_exponent": 0.5, "drain_offset_mm": EV_HD,
                    "void_fraction": EV_PHI,
                    "time_level_reaches_drain_h": sig(EVENT.t1),
                    "time_level_returns_to_drain_h": sig(EVENT.t2),
                    "time_empty_h": sig(EVENT.t3)},
        assumptions="Constant seepage while the layer holds water, no "
                    "evaporation, inflow reaching storage without delay.",
        measured="Storage level, drain flow and the cumulative inflow, "
                 "seepage and drain volumes every 15 minutes until the layer "
                 "is empty.",
        metric="Maximum level error; relative error of the total drained and "
               "seeped volumes; closure of the balance at every report time.",
        tolerance={"level_mm": 3.0, "total_volume_frac": 0.02, "balance_frac": 0.001,
                   "basis": _NO_EVIDENCE},
        sources=(_NIAZI, _MANUAL, _ROSSMAN),
        columns={"t_h": "time", "level_mm": "storage level",
                 "drain_mm_per_h": "underdrain flow",
                 "cum_inflow_mm": "cumulative inflow",
                 "cum_seepage_mm": "cumulative seepage to native soil",
                 "cum_drain_mm": "cumulative underdrain flow",
                 "stored_mm": "water held in the layer (void fraction times level)"},
        table=_event,
    ),
    _planned(
        "hadfield-green-roof-dataset",
        "Green roof test beds, Sheffield: the Hadfield 5-year dataset",
        "deville2020data",
        """
Nine green roof test-bed configurations monitored for five years at the
University of Sheffield: rainfall and runoff at one minute, soil moisture at
three depths for four beds, hourly climate, and a file flagging valid events.
It would test the green roof unit on retention over long periods and
detention within events.
""",
        "Runoff from a bed, per flagged event and over the record: event "
        "retention, peak and timing, and the annual retention; soil moisture "
        "where measured.",
        "The green roof LID unit, one model per test bed.",
        extra_sources=(("peng2017", "independent validation of the SWMM green "
                                    "roof module on a Sheffield test bed"),
                       ("broekhuizen2021", "green roof model comparison on "
                                           "full-scale field sites")),
    ),
    _planned(
        "usgs-omaha-bioretention-dataset",
        "Two bioretention gardens, Omaha, Nebraska: USGS water-balance data 2011-17",
        "usgsomahadata",
        """
Water-balance monitoring of two bioretention gardens by the U.S. Geological
Survey: inflow, outflow, overflow, subsurface storage, meteorology and
evapotranspiration, with event summaries. It would test the bioretention
unit on every term of its water balance at once.
""",
        "Outflow and overflow volumes per event, subsurface storage through "
        "events, and the water balance over the record.",
        "The bioretention cell LID unit, one model per garden.",
        extra_sources=(("platz2020", "testing of the SWMM LID modules "
                                     "against monitored sites"),),
    ),
    _planned(
        "usgs-madison-permeable-pavement-dataset",
        "Permeable pavement research facility, Madison, Wisconsin: USGS data 2014-16",
        "usgsmadisondata",
        """
Three permeable pavement plots (porous asphalt, pervious concrete, pavers)
monitored by the U.S. Geological Survey: influent, underdrain and overflow
volumes, with water-quality constituents. It would test the permeable
pavement unit's split between underdrain flow and surface overflow.
""",
        "Underdrain and overflow volumes per event for each surface type.",
        "The permeable pavement LID unit, one model per plot.",
        extra_sources=(("platz2020", "testing of the SWMM LID modules "
                                     "against monitored sites"),),
    ),
    _planned(
        "breuil-rain-gardens-dataset",
        "Breuil rain gardens, Paris: two lined cells, June 2024 to June 2025",
        "berthier2025data",
        """
Two lined 25 m2 rain-garden cells, each fed by a 75 m2 roof: rainfall,
inflow, drainage, soil water content and gravel storage at two minutes for a
year. Lined cells have no seepage, so the drainage hydrograph tests soil
percolation and the underdrain with one unknown fewer.
""",
        "Drainage flow, soil water content and gravel storage level through "
        "events, and event volumes.",
        "The bioretention cell LID unit with zero seepage, one model per cell.",
    ),
]


def gen_refs(check: bool = False) -> list[str]:
    return refkit.gen_refs(CASES_DIR, CASES, SUITE, GENERATOR, check=check)
