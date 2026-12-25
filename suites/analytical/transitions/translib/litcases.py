#!/usr/bin/env python3
"""Additional transition cases drawn from the literature (reference only).

These sit beside the three engine-run cases of ``cases.py`` and are NOT in its
``CASES`` list, so the sweep does not run them: each has a definition, a
provenance record and (unless planned) a reference table generated from
``litrefs.py``, and none has been run against an engine.  Every one is meant
for the suite's own solver columns (SWMM 5 dynamic wave, the refactored
dynamic wave with EXTRAN and with the slot, and the finite-volume solver with
and without local time stepping), which is what ``SOLVER_COLUMNS`` records.

``rapid-fill-deep`` is also given as a ``cases.Case`` in ``DECK_READY``: the
suite's deck generator already builds its input file for all five columns. The
other cases need elements the generator does not write yet (storage shafts, a
step inflow timed to the second, a tailwater time series, a rectangular
section).

    python -c "from suites.analytical.transitions import suite; suite.gen_literature_refs()"
"""
from __future__ import annotations

import math

import numpy as np

from suites.analytical import refkit
from suites.analytical.refkit import Formula, RefCase, Table, sig

from . import config, litrefs as R
from .analytic import circle_area, circle_full, friction_slope
from .cases import ANALYTIC_ALL, Case, Pipe
from .solvers import SOLVERS

SUITE = "analytical/transitions"
GENERATOR = ("python -c \"from suites.analytical.transitions import suite; "
             "suite.gen_literature_refs()\"")
SOLVER_COLUMNS = tuple(s.id for s in SOLVERS)
DOMAIN = "open-channel to pressurized transitions"

_COLUMNS_NOTE = (
    "`dw-legacy` is SWMM 5 dynamic wave (EXTRAN surcharge), `dw` the refactored "
    "dynamic wave with EXTRAN, `dw-slot` the same with `SURCHARGE_METHOD SLOT`, "
    "`fv` and `fv-lts` the finite-volume solver without and with local time "
    "stepping. Options are those of `translib/solvers.py`.")

# ── U-tube: two shafts joined by a full pipe ────────────────────────────────
UT_D, UT_L, UT_A1, UT_A2 = 1.0, 400.0, 4.0, 4.0
UT_Z0, UT_HEQ, UT_N = 2.0, 5.0, 0.013
UT_A, UT_RH = circle_full(UT_D)
UT_AE = R.utube_effective_area(UT_A1, UT_A2)
UT_T = R.utube_period(UT_A, UT_L, UT_A1, UT_A2)
UT_K = R.utube_friction_k(UT_N, UT_L, UT_A, UT_RH)
UT_M = R.utube_damping_m(UT_N, UT_A, UT_RH, UT_A1, UT_A2)

_UT_MODEL = f"""
Two storage nodes of constant plan area ({UT_A1:g} and {UT_A2:g} m2, invert 0 m)
joined by one circular pipe of diameter {UT_D:g} m and length {UT_L:g} m laid
flat at invert 0 m, with no entrance or exit loss. Initial depths
{UT_HEQ + UT_Z0 * UT_A2 / (UT_A1 + UT_A2):g} m and
{UT_HEQ - UT_Z0 * UT_A1 / (UT_A1 + UT_A2):g} m, zero initial flow, no inflow.
The pipe stays full: the lower shaft never falls within 3 m of the crown.
SWMM 5 requires an outfall, so the deck carries an unconnected dummy one, as
the closed-basin SWASHES decks do. The suite's deck generator does not write
storage nodes yet.

{_COLUMNS_NOTE}
"""


def _utube_frictionless() -> Table:
    rows = []
    for t in np.arange(0.0, 130.0, 2.0):
        z, q = R.utube_state(float(t), UT_Z0, UT_A, UT_L, UT_A1, UT_A2)
        rows.append((float(t), z, q,
                     UT_HEQ + z * UT_A2 / (UT_A1 + UT_A2),
                     UT_HEQ - z * UT_A1 / (UT_A1 + UT_A2)))
    return Table(("t_s", "z_m", "q_m3_per_s", "h1_m", "h2_m"), rows,
                 (f"period {UT_T:.9g} s, omega {2 * math.pi / UT_T:.9g} rad/s, "
                  f"peak flow {UT_AE * UT_Z0 * 2 * math.pi / UT_T:.9g} m3/s",))


def _utube_damped() -> Table:
    rows, z = [], UT_Z0
    for swing in range(10):
        y = R.utube_next_extreme(z, UT_M)
        z_star, q_peak = R.utube_peak_flow(z, UT_M, UT_K)
        sign = 1.0 if swing % 2 == 0 else -1.0
        rows.append((swing, sign * z, -sign * y, sign * z_star, sign * q_peak, y / z))
        z = y
    return Table(("swing", "z_start_m", "z_end_m", "z_at_peak_flow_m",
                  "q_peak_m3_per_s", "amplitude_ratio"), rows,
                 (f"m = {UT_M:.9g} 1/m, k = {UT_K:.9g} s2/m5",))


# ── pressure wave in a slot ─────────────────────────────────────────────────
SL_D, SL_L, SL_H1C, SL_Q, SL_X = 1.0, 2000.0, 1.0, 0.2, 1000.0
SL_WIDTHS = (0.001, 0.002, 0.005, 0.01, 0.02, 0.05)       # m, = fractions of D
SL_AF, _ = circle_full(SL_D)


def _slot_wave() -> Table:
    rows = []
    for ts in SL_WIDTHS:
        a1 = R.slot_area(SL_AF, ts, SL_H1C)
        c = R.slot_celerity(a1, ts)
        dh, s = R.slot_bore(SL_Q, SL_AF, ts, SL_H1C)
        rows.append((ts, a1, c, R.joukowsky_rise(c, SL_Q / a1), dh, s, SL_X / s,
                     2.0 * SL_L / c))
    return Table(("slot_width_m", "area_m2", "celerity_m_per_s", "joukowsky_rise_m",
                  "bore_rise_m", "bore_speed_m_per_s", "arrival_x1000_s",
                  "reflection_return_s"), rows)


# ── pipe-filling bores (deck-ready with the suite's generator) ──────────────
RF_DEEP = Case(
    id="rapid-fill-deep",
    title="Pipe-filling bore into half-full still water (front speed and head)",
    pipes=(Pipe(500.0, 1.0, 0.010, 0.0, 0.0, 25),),
    outfall_stage=0.5, init_depth=0.5, inflow_const=2.5,
    t_end=300.0, dt_routing=0.25, report_step=2.0,
    snapshot_times=(20.0, 40.0, 60.0), front_stations=(250.0, 450.0),
    q_grade=2.5, max_depth=12.0, modes=ANALYTIC_ALL,
    tols={"front_speed_frac": 0.10, "bore_head": 0.15, "mass_pct": 0.5},
    notes="Inflow above the pipe-filling threshold, so the frictionless jump "
          "conditions give one front that fills the pipe.")

RS_S0, RS_Q0, RS_Q1, RS_N = 0.002, 0.5, 3.5, 0.013
RS_YN = R.circle_normal_depth(RS_Q0, RS_N, 1.0, RS_S0)
RF_SLOPED = Case(
    id="rapid-fill-sloped",
    title="Pipe-filling bore into uniform flow on a slope (front speed and head)",
    pipes=(Pipe(500.0, 1.0, RS_N, 1.0, 0.0, 25),),
    outfall_stage=sig(RS_YN, 6), init_depth=sig(RS_YN, 6),
    inflow_const=RS_Q0,
    t_end=2100.0, dt_routing=0.25, report_step=2.0,
    snapshot_times=(1820.0, 1840.0, 1860.0), front_stations=(250.0, 450.0),
    q_grade=RS_Q1, max_depth=15.0, modes=ANALYTIC_ALL,
    tols={"front_speed_frac": 0.10, "bore_head": 0.15, "mass_pct": 0.5},
    notes="Geometry and base flow only. The step to the filling discharge at "
          "t = 1800 s needs a time series written to the second, which the "
          "generator does not do: this Case is not deck-ready.")
RS_T_STEP = 1800.0

DECK_READY: list[Case] = [RF_DEEP]


def _front_table(case: Case, q_ahead: float, t0: float) -> Table:
    p = case.pipes[0]
    a_full, _ = circle_full(p.diam)
    a0 = circle_area(case.init_depth, p.diam)
    w = R.filling_front_speed(case.q_grade, q_ahead, a_full, a0)
    hp = R.filling_bore_head(case.q_grade, q_ahead, case.init_depth, p.diam)
    assert hp > 0.0, f"{case.id}: not a pipe-filling bore (h_p = {hp:.3f} m)"
    sf = friction_slope(case.q_grade, p.n, p.diam)
    rows = []
    for t in np.arange(0.0, case.L / w + 10.0, 5.0):
        x = min(w * float(t), case.L)
        rows.append((t0 + float(t), x))
    return Table(("t_s", "x_front_m"), rows,
                 (f"front speed {w:.9g} m/s, pressure head above the crown "
                  f"behind the front {hp:.9g} m",
                  f"full-flow friction slope behind the front {sf:.9g}",
                  f"times count from the start of the run; the front leaves "
                  f"x = 0 at t = {t0:g} s plus its formation time"))


def _bore_params(case: Case, q_ahead: float) -> dict:
    p = case.pipes[0]
    a_full, _ = circle_full(p.diam)
    a0 = circle_area(case.init_depth, p.diam)
    return {
        "diameter_m": p.diam, "length_m": p.length, "manning_n": p.n,
        "bed_slope": (p.z_up - p.z_dn) / p.length,
        "depth_ahead_m": case.init_depth,
        "flow_ahead_m3_per_s": q_ahead, "inflow_m3_per_s": case.q_grade,
        "front_speed_m_per_s": sig(R.filling_front_speed(case.q_grade, q_ahead, a_full, a0)),
        "head_above_crown_behind_front_m": sig(
            R.filling_bore_head(case.q_grade, q_ahead, case.init_depth, p.diam)),
        "pipe_filling_threshold_still_water_m3_per_s": sig(
            R.filling_bore_threshold(case.init_depth, p.diam)),
        "routing_step_s": case.dt_routing, "report_step_s": case.report_step,
    }


_BORE_FORMULAS = (
    Formula("Front speed",
            "w = (Q - Q0) / (A_full - A0)",
            "derived here from mass conservation across a front of constant "
            "shape; with Q0 = 0 it is the expression of the existing rapid-fill "
            "case."),
    Formula("Pressure head above the crown behind the front",
            "g (I_full + A_full h_p - I_0) = A0 (w - V0)^2 (1 - A0 / A_full)\n"
            "I = first moment of the flow area about the free surface",
            "derived here from momentum across the front, neglecting friction "
            "and the slope over the length of the front. Not taken from a "
            "paper; the configuration is the pipe-filling bore that Wiggert "
            "(1972) studied."),
    Formula("Condition for the bore to fill the pipe (still water ahead)",
            "Q^2 > g (I_full - I_0) A_full (A_full - A0) / A0",
            "derived here by setting h_p = 0. Below it the same jump conditions "
            "give a free-surface bore and this case does not apply."),
)

_BORE_MEASURED = (
    "Speed of the pressurization front (least-squares slope of front position "
    "against time over the middle of the pipe, as the existing rapid-fill "
    "grader does), and the head above the crown just behind the front. "
    "Continuity error is reported.")
_BORE_METRIC = (
    "Relative error of the front speed; absolute error of the head behind the "
    "front, read one diameter upstream of the front and corrected for the "
    "full-flow friction slope over that distance.")
_BORE_TOL = {
    "front_speed_frac": 0.10, "bore_head_m": 0.15, "mass_pct": 0.5,
    "basis": "front speed limit copied from the existing rapid-fill case; the "
             "head limit is a first proposal with no engine evidence behind "
             "it. The existing suite widens the speed limit for dw-slot "
             "because the slot stores water above the crown; expect the same "
             "here.",
}

# ── depressurization under a falling tailwater ──────────────────────────────
DP_D, DP_L, DP_N, DP_S0, DP_Q = 1.0, 600.0, 0.013, 0.002, 0.6
DP_STAGE0, DP_FALL_PER_H = 1.9, 0.1                # m, m per hour
DP_RATE = DP_FALL_PER_H / 3600.0
DP_AF, DP_RF = circle_full(DP_D)
DP_SF = R.friction_slope_section(DP_Q, DP_N, DP_AF, DP_RF)
DP_YN = R.circle_normal_depth(DP_Q, DP_N, DP_D, DP_S0)
DP_EPS = R.quasi_steady_error(DP_RATE, DP_S0, DP_SF, DP_Q, DP_AF,
                              circle_area(DP_YN, DP_D))
DP_FR = R.circle_froude(DP_Q, DP_YN, DP_D)
assert DP_FR < 1.0 and DP_SF < DP_S0


def _depressurization() -> Table:
    rows = []
    for t in np.arange(0.0, 9.0 * 3600.0 + 1.0, 1800.0):
        stage = DP_STAGE0 - DP_RATE * float(t)
        lp = R.pressurized_length(stage, DP_D, DP_S0, DP_SF, DP_L)
        rows.append((float(t), stage, lp, DP_L - lp))
    return Table(("t_s", "outfall_stage_m", "pressurized_length_m", "x_front_m"), rows,
                 (f"full-flow friction slope {DP_SF:.9g}, normal depth {DP_YN:.9g} m, "
                  f"front speed {DP_RATE / (DP_S0 - DP_SF):.9g} m/s",
                  f"quasi-steady parameter {DP_EPS:.6g}"))


# ── steady pressurized grade line, closed rectangular section ───────────────
RC_B, RC_H, RC_N, RC_L, RC_Q, RC_STAGE, RC_DX = 1.2, 0.8, 0.013, 400.0, 1.5, 2.0, 20.0
RC_A, RC_R = R.rect_closed_full(RC_B, RC_H)
RC_SF = R.friction_slope_section(RC_Q, RC_N, RC_A, RC_R)


def _rect_hgl() -> Table:
    rows = [(float(x), RC_STAGE + RC_SF * (RC_L - float(x)))
            for x in np.arange(0.0, RC_L + 1.0, RC_DX)]
    return Table(("node_x_m", "head_pressurized_m"), rows,
                 (f"A = {RC_A:.9g} m2, R = {RC_R:.9g} m, friction slope {RC_SF:.9g}",))


_SRC_SLOT = (
    ("cunge1964", "origin of the slot representation of a pressurized pipe, as "
                  "the catalogue records it; the paper was not read for the "
                  "celerity expression"),
    ("ghidaoui2005", "review of water-hammer theory, for the head rise on a "
                     "sudden velocity change"),
    ("tijsseling2007", "history and attribution of that relation"),
    ("sharior2023", "a recent treatment of the slot, for comparison of slot forms"),
    ("pachaly2022", "SWMM tested on closed-pipe transients: the published "
                    "comparison nearest to this case"),
)

CASES: list[RefCase] = [
    RefCase(
        id="utube-frictionless",
        title="Rigid-column oscillation between two shafts, no friction "
              "(period and amplitude)",
        domain=DOMAIN, status=refkit.STATUS_REFERENCE,
        statement=f"""
A full pipe joins two vertical shafts. The water levels start {UT_Z0:g} m apart
and at rest; the column then oscillates. Without losses the head difference is
a cosine of constant amplitude, and the period depends only on the pipe and
shaft areas and the pipe length. This is the simplest test of the inertia term
of a pressurized conduit and of whether a scheme adds or removes energy.
""",
        model=_UT_MODEL,
        formulas=(
            Formula("Period",
                    "omega = sqrt(g A / (L A_e)),  A_e = A1 A2 / (A1 + A2),  "
                    "T = 2 pi / omega",
                    "derived here from the momentum of a rigid column, "
                    "(L / (g A)) dQ/dt = h1 - h2, and continuity of the two "
                    "shafts. A textbook result; no textbook is in the confirmed "
                    "catalogue, so none is cited."),
            Formula("Trajectory",
                    "z(t) = z0 cos(omega t),   Q(t) = A_e z0 omega sin(omega t)\n"
                    "h1 = h_eq + z A2 / (A1 + A2),   h2 = h_eq - z A1 / (A1 + A2)",
                    "solution of the same two equations, released from rest."),
        ),
        parameters={
            "pipe_diameter_m": UT_D, "pipe_length_m": UT_L,
            "shaft_area_1_m2": UT_A1, "shaft_area_2_m2": UT_A2,
            "initial_head_difference_m": UT_Z0, "equilibrium_head_m": UT_HEQ,
            "gravity_m_per_s2": config.GRAVITY,
            "period_s": sig(UT_T), "peak_flow_m3_per_s": sig(UT_AE * UT_Z0 * 2 * math.pi / UT_T),
        },
        assumptions="""
Incompressible water and a rigid pipe, so the whole column moves as one. The
inertia of the water in the shafts, entrance and exit losses and wall friction
are zero. SWMM does not accept zero roughness: run with the smallest roughness
the engine takes and grade the period, which friction changes only at second
order; the amplitude is graded in `utube-manning-damping`.
""",
        measured="Period, from successive zero crossings of h1 - h2 over the "
                 "first two cycles; the amplitude of each extreme, reported.",
        metric="Relative error of the mean period. Amplitude ratio per half "
               "cycle is reported, not gated, because the run cannot be "
               "frictionless.",
        tolerance={"period_frac": 0.02,
                   "basis": "a first proposal: a scheme that keeps the inertia "
                            "term of a full conduit should reproduce the "
                            "period within the report step. No engine evidence."},
        sources=(("ghidaoui2005", "review of rigid-column and water-hammer "
                                  "theory; background, not the source of the formula"),
                 ("pachaly2022", "SWMM tested on closed-pipe transients")),
        columns={"t_s": "time", "z_m": "head difference h1 - h2",
                 "q_m3_per_s": "pipe flow, positive from shaft 1 to shaft 2",
                 "h1_m": "head in shaft 1", "h2_m": "head in shaft 2"},
        table=_utube_frictionless, solvers=SOLVER_COLUMNS,
    ),
    RefCase(
        id="utube-manning-damping",
        title="Rigid-column oscillation between two shafts with Manning "
              "friction (successive extremes)",
        domain=DOMAIN, status=refkit.STATUS_REFERENCE,
        statement=f"""
The same two shafts and pipe as `utube-frictionless`, with Manning roughness
{UT_N:g}. Friction proportional to Q|Q| has no closed-form trajectory in time,
but the flow as a function of the head difference does: over each swing Q^2
solves a linear equation in z. That gives the head difference at every
turning point and the peak flow of every swing exactly, so the decay of the
oscillation can be graded.
""",
        model=_UT_MODEL,
        formulas=(
            Formula("Flow during a swing that starts from rest at z_start",
                    "Q^2 = [ (z + 1/m) - (z_start + 1/m) exp(m (z - z_start)) ] / k\n"
                    "k = n^2 L / (A^2 R^(4/3)),   m = 2 g A_e n^2 / (A R^(4/3))",
                    "derived here: with (L / (g A)) dQ/dt = z - k Q|Q| and "
                    "dz/dt = -Q / A_e, E = Q^2 obeys dE/dz = -(2 g A A_e / L) z "
                    "+ m E. The tests compare it with a Runge-Kutta "
                    "integration of the two equations."),
            Formula("Next turning point",
                    "(1 - m y) exp(m y) = (1 + m z_start) exp(-m z_start),   "
                    "z_end = -y",
                    "the same solution at Q = 0; solved by bisection."),
            Formula("Peak flow of the swing",
                    "z* = z_start - ln(1 + m z_start) / m,   Q_max = sqrt(z* / k)",
                    "the same solution at dE/dz = 0."),
        ),
        parameters={
            "pipe_diameter_m": UT_D, "pipe_length_m": UT_L, "manning_n": UT_N,
            "shaft_area_1_m2": UT_A1, "shaft_area_2_m2": UT_A2,
            "initial_head_difference_m": UT_Z0, "equilibrium_head_m": UT_HEQ,
            "k_s2_per_m5": sig(UT_K), "m_per_m": sig(UT_M),
        },
        assumptions="""
As `utube-frictionless`, with wall friction by Manning's equation for the full
section and no other loss. The times of the turning points are not given:
they have no closed form.
""",
        measured="The head difference at each of the first ten turning points "
                 "and the peak flow of each swing.",
        metric="Relative error of each turning-point magnitude and of each "
               "peak flow; the amplitude ratio per swing is the summary figure.",
        tolerance={"extreme_frac": 0.05, "peak_flow_frac": 0.05,
                   "basis": "a first proposal with no engine evidence. A scheme "
                            "with numerical damping shows as amplitude ratios "
                            "below the reference; one that gains energy, above."},
        sources=(("ghidaoui2005", "review of rigid-column and water-hammer "
                                  "theory; background, not the source of the formula"),
                 ("pachaly2022", "SWMM tested on closed-pipe transients")),
        columns={"swing": "index of the half cycle, from 0",
                 "z_start_m": "head difference h1 - h2 at the start of the swing",
                 "z_end_m": "head difference at its end (opposite sign)",
                 "z_at_peak_flow_m": "head difference when |Q| peaks",
                 "q_peak_m3_per_s": "peak flow, signed (positive from shaft 1)",
                 "amplitude_ratio": "|z_end| / |z_start|"},
        table=_utube_damped, solvers=SOLVER_COLUMNS,
    ),
    RefCase(
        id="slot-pressure-wave",
        title="Pressure-wave speed and head rise in a Preissmann slot of given width",
        domain=DOMAIN, status=refkit.STATUS_REFERENCE,
        statement=f"""
A pipe of diameter {SL_D:g} m and length {SL_L:g} m is full and at rest under
{SL_H1C:g} m of head above its crown. At t = 0 a discharge of {SL_Q:g} m3/s
enters the upstream end. In a slot model the disturbance travels as a gravity
wave on the narrow free surface in the slot: its speed and the head behind it
follow from the slot width alone. The table gives both for six slot widths, so
whatever width a solver uses can be looked up.
""",
        model=f"""
A chain of equal circular conduits, flat, between an upstream junction that
receives the step inflow and a downstream outfall held at
{SL_D + SL_H1C:g} m (crown plus {SL_H1C:g} m). Initial depth {SL_D + SL_H1C:g} m
at every node and zero flow. Stop before the wave returns from the outfall
(`reflection_return_s`). Wall friction changes the head by less than the
tolerance in that time and is not in the reference.

By design the columns differ, and the case is there to show it:

- `dw-legacy` and `dw` (EXTRAN surcharge) store no water above the crown, so
  the head rise appears along the whole pipe at once. They have no celerity to
  compare; report the rise time and mark the cell not applicable.
- `dw-slot`: SWMM's slot width varies with depth. The width at this surcharge
  must be read from the engine source before a row of the table is chosen;
  that value is not in the confirmed catalogue.
- `fv`, `fv-lts`: use the row for the slot width (or the wave speed) the
  solver is configured with.

{_COLUMNS_NOTE}
""",
        formulas=(
            Formula("Wave speed", "c = sqrt(g A1 / T_slot),   A1 = A_full + T_slot h1",
                    "the gravity-wave celerity of the Saint-Venant equations "
                    "with the surface width set to the slot width. Standard."),
            Formula("Head rise, small amplitude", "dH = c dV / g,   dV = Q / A1",
                    "the water-hammer relation for a sudden velocity change "
                    "(Ghidaoui et al. 2005 review it; Tijsseling and Anderson "
                    "2007 discuss its attribution). The original by Joukowsky "
                    "is known to the catalogue from a snippet only."),
            Formula("Head rise and front speed, finite amplitude",
                    "dh^2 = 2 Q^2 A1 / (g T_slot A2 (A1 + A2)),   A2 = A1 + T_slot dh\n"
                    "s = Q / (T_slot dh)",
                    "derived here from mass and momentum across the front in a "
                    "prismatic slot. It tends to the two expressions above as "
                    "Q -> 0, which the tests check."),
        ),
        parameters={
            "pipe_diameter_m": SL_D, "pipe_length_m": SL_L,
            "initial_head_above_crown_m": SL_H1C, "step_inflow_m3_per_s": SL_Q,
            "arrival_station_m": SL_X, "gravity_m_per_s2": config.GRAVITY,
        },
        assumptions="""
A slot of constant width above the crown; the slot's own area is counted.
Frictionless and horizontal over the travel time. The upstream junction's own
storage (SWMM's minimum node surface area) delays the front slightly and
should be made small.
""",
        measured="Arrival time of half the head rise at x = 1000 m and at two "
                 "other stations (wave speed from their spacing), and the head "
                 "rise on the plateau behind the front.",
        metric="Relative error of the wave speed and of the head rise against "
               "the finite-amplitude row for the solver's slot width.",
        tolerance={"speed_frac": 0.05, "rise_frac": 0.10,
                   "basis": "a first proposal with no engine evidence; the "
                            "finite-amplitude and small-amplitude values "
                            "differ by about 1 % here, so either can be used."},
        sources=_SRC_SLOT,
        columns={"slot_width_m": "slot width",
                 "area_m2": "flow area ahead of the front, slot included",
                 "celerity_m_per_s": "small-amplitude wave speed",
                 "joukowsky_rise_m": "small-amplitude head rise",
                 "bore_rise_m": "finite-amplitude head rise",
                 "bore_speed_m_per_s": "finite-amplitude front speed",
                 "arrival_x1000_s": "front arrival at x = 1000 m",
                 "reflection_return_s": "time for the wave to reach the outfall and return"},
        table=_slot_wave, solvers=SOLVER_COLUMNS,
    ),
    RefCase(
        id=RF_DEEP.id, title=RF_DEEP.title, domain=DOMAIN,
        status=refkit.STATUS_REFERENCE,
        statement="""
A horizontal pipe, half full and at rest, receives a sudden inflow large
enough that the bore it sends down the pipe fills the section. The front speed
follows from mass conservation and the pressure behind the front from
momentum. It is a variant of the existing `rapid-fill` case with a different
initial depth, chosen to lie above the pipe-filling threshold.

The existing `rapid-fill` case (0.2 m of water, 2.0 m3/s) lies below that
threshold, which is 4.22 m3/s for its depth. Without friction its jump
conditions give a free-surface bore to 0.69 of the diameter travelling at
4.27 m/s, and the pipe never fills. With the case's roughness the pipe fills
behind that bore by friction, and its graded speed of 2.97 m/s, the mass
balance for a single filling front, is then an approximation: an independent
Saint-Venant solution gives 3.08 m/s for the pressurisation front (3.6 % more),
and the value changes with roughness
(`tests/_work/vv_literature/rapid_fill_check/README.md`). In this case the mass
balance is exact: the same independent solution converges to it as the slot is
narrowed, whatever the roughness. This case is therefore the one on which the
front speed is graded; in `rapid-fill` the 10 % limit bounds the solvers and
does not rank them.
""",
        model=f"""
Built by the suite's own deck generator (`translib.gen.build_inp`) from the
`Case` in `litcases.DECK_READY`, for all five solver columns; the tests build
the decks. Not added to the sweep: the decks have not been run and the grader
for the head behind the front is not written.

{_COLUMNS_NOTE}
""",
        formulas=_BORE_FORMULAS, parameters=_bore_params(RF_DEEP, 0.0),
        assumptions="""
Rigid pipe, incompressible water, a front of constant shape. Friction acts
behind the front as a grade line rising upstream at the full-flow friction
slope; it is not part of the jump conditions. The front needs a formation
time after the step, which every solver shares and which is not graded.
""",
        measured=_BORE_MEASURED, metric=_BORE_METRIC, tolerance=_BORE_TOL,
        sources=(("wiggert1972", "laboratory study of the pipe-filling bore; "
                                 "the configuration, not the source of the formulas"),
                 ("vasconcelos2006", "regime-transition modelling this case tests"),
                 ("pachaly2020", "SWMM 5.1 surcharge options compared on "
                                 "unsteady sewer flows")),
        columns={"t_s": "time", "x_front_m": "chainage of the pressurization front"},
        table=lambda: _front_table(RF_DEEP, 0.0, 0.0), solvers=SOLVER_COLUMNS,
        related="`rapid-fill` (existing, engine-run): same pipe at 0.2 m "
                "initial depth; its front-speed reference is approximate, so "
                "the front-speed grade is carried by this case.",
    ),
    RefCase(
        id=RF_SLOPED.id, title=RF_SLOPED.title, domain=DOMAIN,
        status=refkit.STATUS_REFERENCE,
        statement=f"""
A pipe on a slope of {RS_S0:g} carries {RS_Q0:g} m3/s at normal depth. The inflow
then rises to {RS_Q1:g} m3/s, above what the pipe can carry part full, and a
front that fills the pipe travels down it into the moving water. The front
speed now depends on the flow ahead as well as the areas. It is the `rapid-fill`
idea with slope and base flow.
""",
        model=f"""
The suite's chain of circular conduits with the outfall held at the normal
depth and the same depth at every node initially; base flow for 30 minutes to
settle, then a step to the filling discharge. The front crosses the pipe in
about 70 s, so the step must be written to the second. The suite's deck
generator writes inflow series in whole minutes, and a one-minute ramp would
last as long as the passage: this case is not deck-ready.

{_COLUMNS_NOTE}
""",
        formulas=_BORE_FORMULAS, parameters=_bore_params(RF_SLOPED, RS_Q0),
        assumptions="""
As `rapid-fill-deep`, and the flow ahead is uniform at normal depth: a fixed
outfall stage at that depth gives this only approximately near the outlet.
The slope's weight component over the length of the front is neglected.
""",
        measured=_BORE_MEASURED, metric=_BORE_METRIC, tolerance=_BORE_TOL,
        sources=(("wiggert1972", "laboratory study of the pipe-filling bore; "
                                 "the configuration, not the source of the formulas"),
                 ("vasconcelos2006", "regime-transition modelling this case tests"),
                 ("pachaly2020", "SWMM 5.1 surcharge options compared on "
                                 "unsteady sewer flows")),
        columns={"t_s": "time from the start of the run",
                 "x_front_m": "chainage of the pressurization front"},
        table=lambda: _front_table(RF_SLOPED, RS_Q0, RS_T_STEP), solvers=SOLVER_COLUMNS,
        related="`rapid-fill` (existing, engine-run) and `rapid-fill-deep`.",
    ),
    RefCase(
        id="depressurization-tailwater",
        title="Depressurization front under a slowly falling tailwater "
              "(quasi-steady position)",
        domain=DOMAIN, status=refkit.STATUS_REFERENCE,
        statement=f"""
A pipe on a slope of {DP_S0:g} carries a steady {DP_Q:g} m3/s, less than its
full-flow capacity, into a tailwater that starts high enough to keep the whole
pipe full and falls at {DP_FALL_PER_H:g} m per hour. While the tailwater is high the pipe is full; as it
falls, the point where the grade line meets the crown moves down the pipe and
the reach above it returns to open-channel flow. For steady flow that point is
exact, and the tailwater falls slowly enough for the flow to stay close to
steady. This is the pressurized-to-free-surface direction, which the existing
cases grade only through the `surcharge-cycle` recession.
""",
        model=f"""
A chain of equal circular conduits (diameter {DP_D:g} m, Manning {DP_N:g},
length {DP_L:g} m, downstream invert 0 m), constant inflow at the top, and an
outfall whose stage follows a time series from {DP_STAGE0:g} m. Start from the
steady state for the initial stage. The suite's deck generator writes fixed
outfall stages only.

{_COLUMNS_NOTE}
""",
        formulas=(
            Formula("Pressurized length above the outfall",
                    "l_p(t) = (stage(t) - z_crown,dn) / (S0 - Sf),   0 <= l_p <= L\n"
                    "Sf = (n Q / (A_full R_full^(2/3)))^2,   x_front = L - l_p",
                    "derived here: in the full reach the grade line rises "
                    "upstream at Sf and the crown at S0."),
            Formula("How far from steady",
                    "eps = (A_full - A_normal) (-d stage/dt) / ((S0 - Sf) Q)",
                    "derived here: the front moves at (-d stage/dt) / (S0 - Sf) "
                    "and the pipe behind it releases at most the difference "
                    "between the full and normal-depth areas."),
        ),
        parameters={
            "diameter_m": DP_D, "length_m": DP_L, "manning_n": DP_N,
            "bed_slope": DP_S0, "discharge_m3_per_s": DP_Q,
            "initial_stage_m": DP_STAGE0, "stage_fall_m_per_h": DP_FALL_PER_H,
            "friction_slope_full": sig(DP_SF), "normal_depth_m": sig(DP_YN),
            "froude_number_at_normal_depth": sig(DP_FR, 3),
            "front_speed_m_per_s": sig(DP_RATE / (DP_S0 - DP_SF)),
            "quasi_steady_parameter": sig(DP_EPS, 3),
        },
        assumptions=f"""
The reference is the steady solution evaluated at each instant. The water
released as the pipe empties raises the discharge at the outfall by at most
the fraction `quasi_steady_parameter` ({DP_EPS:.3f}), which changes the
friction slope by about twice that and the front position by about
{2 * DP_EPS * DP_SF / (DP_S0 - DP_SF) * 100:.1f} % of the pressurized length.
Halving the fall rate halves the effect, which is how to confirm it in a run.
The velocity head is constant in the full reach and lost at the outfall.

The flow at normal depth is subcritical (Froude number {DP_FR:.2f}), so the
free-surface reach joins the full reach through a backwater curve and the
junction is where the grade line meets the crown. On a steep slope a hydraulic
jump would stand above the full reach and this reference would not apply.
""",
        measured="Chainage where the head equals the crown, at each report "
                 "time while the front is inside the pipe, and the time each "
                 "of three stations depressurizes.",
        metric="Absolute error of the front chainage as a fraction of the pipe "
               "length; continuity error reported.",
        tolerance={"front_position_frac_of_length": 0.05, "mass_pct": 0.5,
                   "basis": "a first proposal with no engine evidence; the "
                            "reference's own quasi-steady error is well "
                            "inside it (see the assumptions)."},
        sources=(("rossman2017rm2", "full-flow friction slope by Manning's "
                                    "equation, as the existing surcharge-cycle case cites"),
                 ("pachaly2020", "SWMM 5.1 surcharge options compared on "
                                 "unsteady sewer flows")),
        columns={"t_s": "time", "outfall_stage_m": "tailwater level",
                 "pressurized_length_m": "length running full, from the outfall",
                 "x_front_m": "chainage of the depressurization front from the upstream end"},
        table=_depressurization, solvers=SOLVER_COLUMNS,
        related="`surcharge-cycle` (existing, engine-run) grades the full "
                "grade line at the peak, not the relief.",
    ),
    RefCase(
        id="pressurized-hgl-rect",
        title="Steady pressurized grade line in a closed rectangular section",
        domain=DOMAIN, status=refkit.STATUS_REFERENCE,
        statement=f"""
A closed rectangular conduit {RC_B:g} m wide and {RC_H:g} m high runs full
under a tailwater above its soffit. The steady grade line is straight at the
full-flow friction slope. It repeats the `inverted-siphon` check for a section
that is not circular, where the full-flow hydraulic radius must include the
soffit.
""",
        model=f"""
A flat chain of {int(RC_L / RC_DX)} `RECT_CLOSED` conduits of {RC_DX:g} m,
Manning {RC_N:g}, constant inflow {RC_Q:g} m3/s, outfall held at {RC_STAGE:g} m.
Run to steady state and average the last half hour. The suite's deck generator
writes circular sections only.

{_COLUMNS_NOTE}
""",
        formulas=(
            Formula("Grade line",
                    "H(x) = stage + Sf (L - x),   Sf = (n Q / (A R^(2/3)))^2\n"
                    "A = b h,   R = b h / (2 (b + h))",
                    "the full-pipe energy balance of the existing "
                    "inverted-siphon case (SWMM Reference Manual Volume II), "
                    "with the geometry of a closed rectangle; uniform section, "
                    "so the velocity head is constant and drops out."),
        ),
        parameters={"width_m": RC_B, "height_m": RC_H, "manning_n": RC_N,
                    "length_m": RC_L, "discharge_m3_per_s": RC_Q,
                    "outfall_stage_m": RC_STAGE,
                    "area_m2": sig(RC_A), "hydraulic_radius_m": sig(RC_R),
                    "friction_slope": sig(RC_SF)},
        assumptions="Steady, fully pressurized, no minor losses.",
        measured="Head at every node, time-averaged over the final window.",
        metric="Maximum absolute head error over the nodes; continuity error reported.",
        tolerance={"head_steady_m": 0.05, "mass_pct": 0.5,
                   "basis": "copied from the existing inverted-siphon case, "
                            "which opens the head limit to 0.20 m for dw-slot."},
        sources=(("rossman2017rm2", "Manning friction slope of a full conduit"),),
        columns={"node_x_m": "chainage from the upstream end",
                 "head_pressurized_m": "steady hydraulic head"},
        table=_rect_hgl, solvers=SOLVER_COLUMNS,
        related="`inverted-siphon` and `surcharge-cycle` (existing, engine-run, circular).",
    ),
    RefCase(
        id="trajkovic-1999-lab",
        title="Laboratory transition from free-surface to pressurized flow in "
              "a circular pipe (Trajkovic et al. 1999)",
        domain=DOMAIN, status=refkit.STATUS_PLANNED, reference_class="observed",
        statement="""
The laboratory experiment of Trajkovic et al. (1999) on the transition from
free-surface to pressurized flow in a circular pipe. It would be the suite's
first measured reference: the analytic cases test parts of the transition,
the experiment tests the whole.
""",
        model=f"""
To be written from the paper: pipe geometry, slope, roughness, boundary
operation and measuring stations. None of these is recorded here, because the
catalogue confirmed the bibliographic record only.

{_COLUMNS_NOTE}
""",
        measured="Depth or pressure histories at the paper's stations, and the "
                 "arrival of the pressurization front.",
        metric="Observed fit, reported and not gated: root-mean-square and "
               "peak error of each history, and front arrival error.",
        tolerance={"gate": "report",
                   "basis": "a measured reference supports validation, with "
                            "the measurement uncertainty stated; no limit is "
                            "proposed before the data are in hand."},
        sources=(("trajkovic1999", "the experiment"),
                 ("vasconcelos2006", "a model paper on the same regime transition"),
                 ("leon2009", "Godunov-type schemes applied to transient mixed flows")),
        planned={
            "data": "not held here; the paper's figures would have to be "
                    "digitised, or the data obtained from the authors",
            "licence": "unverified (journal article; no open dataset is "
                       "recorded in the catalogue)",
            "needs": "the paper itself, to set up the model and to state the "
                     "measurement uncertainty",
        },
        solvers=SOLVER_COLUMNS,
    ),
    RefCase(
        id="aureli-2015-lab",
        title="Laboratory transient mixed flow test case (Aureli et al. 2015)",
        domain=DOMAIN, status=refkit.STATUS_PLANNED, reference_class="observed",
        statement="""
The laboratory test case of Aureli et al. (2015), published to validate
single-equation (slot) and two-equation models of transient mixed flow. Its
title names exactly the comparison this suite makes between a slot method and
other closures.
""",
        model=f"""
To be written from the paper: geometry, initial and boundary conditions and
measuring stations. None of these is recorded here, because the catalogue
confirmed the bibliographic record only.

{_COLUMNS_NOTE}
""",
        measured="Pressure or depth histories at the paper's stations.",
        metric="Observed fit, reported and not gated: root-mean-square and "
               "peak error of each history.",
        tolerance={"gate": "report",
                   "basis": "a measured reference supports validation, with "
                            "the measurement uncertainty stated; no limit is "
                            "proposed before the data are in hand."},
        sources=(("aureli2015", "the experiment"),
                 ("kerger2011", "exact Riemann solver for slot-type mixed flow")),
        planned={
            "data": "not held here; the paper's figures would have to be "
                    "digitised, or the data obtained from the authors",
            "licence": "unverified (journal article; no open dataset is "
                       "recorded in the catalogue)",
            "needs": "the paper itself, to set up the model and to state the "
                     "measurement uncertainty",
        },
        solvers=SOLVER_COLUMNS,
    ),
]


def gen_refs(check: bool = False) -> list[str]:
    return refkit.gen_refs(config.CASES_DIR, CASES, SUITE, GENERATOR, check=check)
