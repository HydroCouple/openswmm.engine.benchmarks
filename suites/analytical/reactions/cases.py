#!/usr/bin/env python3
"""Case registry of the reactions suite (the engine runs are in ``engine_runs``).

Multi-species reaction cases first, then water age.
"""
from __future__ import annotations

import math
from pathlib import Path

from suites.analytical import refkit
from suites.analytical.refkit import Formula, RefCase, Table

from . import references as R

SUITE = "analytical/reactions"
GENERATOR = "python -m suites.analytical.reactions.suite --gen-refs"
CASES_DIR = Path(__file__).resolve().parent / "cases"
REACTIONS = "multi-species reactions"
AGE = "water age"
HOUR = 3600.0

#: The engine's three transport solvers, by their [OPTIONS] QUALITY_SOLVER token.
SOLVERS = ("LEGACY", "EULERIAN_ARD", "LAGRANGIAN")
INTEGRATORS = ("EUL", "RK5", "ROS2", "BDF2")
RX_NOTE = ("the engine's `QUALITY_SOLVER` options, to which the reaction "
           "system is bound (engine manual, section 8.5)")
AGE_NOTE = ("the engine's `QUALITY_SOLVER` options, all of which carry water "
            "age (engine manual, section 9.4)")

_RX_ENGINE = """
The target is the engine's multi-species reaction system (process component
`org.hydrocouple.openswmm.reactions`), described in the OpenSWMM Engine Water
Quality Reference Manual, Chapter 8. What is said here about expression
forms and integrators was taken from that manual, not from the engine's
source; the manual lags the code in places, so the source and the input
reference must be checked when the deck is written. No deck has been written.
"""
_AGE_ENGINE = """
The target is the engine's water age (`WATER_AGE`, the reserved species
`__WATER_AGE__`), described in the OpenSWMM Engine Water Quality Reference
Manual, section 9.2: every element's age advances by the routing step and
then mixes by volume like a concentration. That description was taken from
the manual, not from the engine's source, which must be checked when the
deck is written. The engine reports age in hours. No deck has been written.
"""
_NO_EVIDENCE = "a first proposal with no engine evidence."
_RM3 = ("rossmanhuber2016rm3", "SWMM's mixing equations: the reactor balance "
                               "and conduits as completely mixed reactors in series")
_DANCKWERTS = ("danckwerts1953", "residence-time and age distributions in "
                                 "steady flow systems; background, the paper "
                                 "was not read")

# ── 1. chain in plug flow ───────────────────────────────────────────────────
CH_L, CH_U = 1000.0, 0.5
CH_TAU = CH_L / CH_U
CH_K1TAU = (0.5, 1.0, 2.0, 5.0)
CH_RATIO = (0.2, 1.0, 5.0)
CH_TANKS = (1, 5, 20)


def _chain() -> Table:
    rows = []
    for k1t in CH_K1TAU:
        for ratio in CH_RATIO:
            k1, k2 = k1t / CH_TAU, ratio * k1t / CH_TAU
            row = (k1t, ratio * k1t) + R.chain_plug_flow(k1, k2, CH_TAU)
            for n in CH_TANKS:
                row += R.chain_tanks(k1, k2, CH_TAU, n)
            rows.append(row)
    cols = ("k1_tau", "k2_tau", "a_plug", "b_plug", "c_plug")
    for n in CH_TANKS:
        cols += tuple(f"{s}_{n}_tank{'s' if n > 1 else ''}" for s in "abc")
    return Table(cols, rows,
                 ("outlet concentrations as fractions of the inlet "
                  "concentration of A; A + B + C = 1 in every model",
                  f"travel time {CH_TAU:g} s"))


# ── 2. reversible reaction, stiffness ladder ────────────────────────────────
RV_DT, RV_K, RV_A0, RV_B0 = 60.0, 3.0, 1.0, 0.0
RV_LADDER = tuple(10.0 ** e for e in range(-2, 7))
RV_STEPS = (1, 10, 100)


def _reversible() -> Table:
    rows = []
    a_eq, b_eq = R.reversible_equilibrium(RV_A0, RV_B0, RV_K, 1.0)
    for s in RV_LADDER:
        rate = s / RV_DT
        kf, kr = rate * RV_K / (1.0 + RV_K), rate / (1.0 + RV_K)
        rows.append((s, kf, kr)
                    + tuple(R.reversible(n * RV_DT, RV_A0, RV_B0, kf, kr)[0] for n in RV_STEPS)
                    + (a_eq, b_eq) + tuple(_euler(n, s, a_eq) for n in RV_STEPS))
    return Table(("rate_times_step", "kf_per_s", "kr_per_s")
                 + tuple(f"a_after_{n}_step{'s' if n > 1 else ''}" for n in RV_STEPS)
                 + ("a_equilibrium", "b_equilibrium")
                 + tuple(f"a_explicit_euler_{n}_step{'s' if n > 1 else ''}" for n in RV_STEPS),
                 rows,
                 (f"step {RV_DT:g} s, kf / kr = {RV_K:g}, A(0) = {RV_A0:g}, B(0) = {RV_B0:g}; "
                  "B = 1 - A throughout",
                  "a_explicit_euler_*: explicit Euler with one step per reaction step. The "
                  "EUL integrator is graded against these columns up to a rate-times-step "
                  "of 0.1; above 2 the method is unstable and the values grow without "
                  "limit (inf where they pass 1e300)"))


def _euler(n: int, s: float, a_eq: float) -> float:
    try:
        return R.reversible_explicit_euler(n, s, RV_A0, a_eq)
    except OverflowError:
        return math.inf


# ── 3. water age in a tank ──────────────────────────────────────────────────
AT_TAU_H = 2.0
AT_SETS = (("fresh_inflow", 0.0, 0.0), ("aged_inflow", 4.0, 0.0), ("standing_water", 0.0, 10.0))


def _age_tank() -> Table:
    rows = []
    for i in range(0, 25):
        t = 0.5 * i
        rows.append((t,) + tuple(R.age_tank(t, a0, a_in, AT_TAU_H) for _, a_in, a0 in AT_SETS))
    return Table(("t_h",) + tuple(f"age_{name}_h" for name, _, _ in AT_SETS), rows,
                 (f"residence time {AT_TAU_H:g} h; steady ages "
                  + ", ".join(f"{name} {R.age_tank_steady(a_in, AT_TAU_H):g} h"
                              for name, a_in, _ in AT_SETS),))


# ── 4. water age along a conduit ────────────────────────────────────────────
AC_L, AC_U, AC_AIN_H = 1000.0, 0.5, 1.0
AC_TAU = AC_L / AC_U
#: None coincides with the arrival of the initial water at a node (500, 1000,
#: 1500, 2000 s), where the plug-flow age with aged inflow jumps.
AC_TIMES = (250.0, 750.0, 1250.0, 1750.0, 2500.0, 4000.0, 6000.0, 10000.0)
AC_X = (250.0, 500.0, 750.0, 1000.0)
AC_TANKS = (4, 20)


def _age_conduit() -> Table:
    rows = []
    a_in = AC_AIN_H * HOUR
    for t in AC_TIMES:
        for x in AC_X:
            row = (t, x, R.age_plug_flow(x, t, AC_U) / HOUR)
            for n in AC_TANKS:
                j = round(x / AC_L * n)
                row += (R.age_tanks_in_series(j, n, t, AC_TAU) / HOUR,)
            row += (R.age_plug_flow(x, t, AC_U, a_in) / HOUR,
                    R.age_tanks_in_series(round(x / AC_L * AC_TANKS[0]), AC_TANKS[0],
                                          t, AC_TAU, a_in) / HOUR)
            rows.append(row)
    return Table(("t_s", "x_m", "age_plug_h")
                 + tuple(f"age_{n}_tanks_h" for n in AC_TANKS)
                 + ("age_plug_aged_inflow_h", f"age_{AC_TANKS[0]}_tanks_aged_inflow_h"), rows,
                 (f"travel time {AC_TAU:g} s; water in the conduit at t = 0 has age zero",
                  "steady profile, every model: inflow age + x / u ("
                  + ", ".join(f"{x:g} m: {x / AC_U / HOUR:.9g} h" for x in AC_X)
                  + " for fresh inflow)"))


#: First run on an engine; the suite's ENGINE_RUN_REPORT.md has the results.
ENGINE_RUN = "2026-12-22 (openswmm.engine 6.0.0-alpha.4, the build of 2026-12-21)"

CASES: list[RefCase] = [
    RefCase(
        id="chain-plug-flow",
        title="First-order reaction chain A -> B -> C in a conduit: plug "
              "flow against mixed tanks in series",
        domain=REACTIONS, status=refkit.STATUS_REFERENCE,
        statement=f"""
Species A enters a conduit in steady flow and decays to B at rate k1; B
decays to C at rate k2; C is inert. With a travel time of {CH_TAU:g} s the
outlet holds a mixture of the three that depends on how the transport scheme
represents the conduit. In ideal plug flow every parcel reacts for exactly
the travel time. In one completely mixed tank, or a few in series, parcels
leave after a spread of residence times and the outlet differs, most of all
for the intermediate B. All of these outlets are known exactly, so the case
shows what each transport solver should give and separates a formulation
difference from an error. The three concentrations must add up to the inlet
concentration of A in every model.
""",
        model=_RX_ENGINE + f"""
A uniform channel {CH_L:g} m long in steady uniform flow at {CH_U:g} m/s,
dispersion off, inlet held at a constant concentration of A and none of B or
C. Three `BULK` species in the same mass units with `RATE` expressions in
`[REACTION_PIPES]`: `-k1*A`, `k1*A - k2*B`, `k2*B`. Run to steady state and
read the outlet. Which column applies:

- `LEGACY` treats each conduit as a completely mixed tank (manual Chapters 5
  and 7): one conduit gives the 1-tank columns, the channel split into 5 or
  20 equal conduits the 5- and 20-tank columns.
- `EULERIAN_ARD` with dispersion off and `LAGRANGIAN` resolve position along
  the conduit and should approach the plug-flow columns: the Eulerian scheme
  as its cells shorten, the Lagrangian one directly.

The tank columns are steady balances with reaction and through-flow acting
together. The manual says `LEGACY` evaluates reactions after mixing, which
is a split step: its steady outlet approaches these columns as the routing
step shortens against 1 / k and against the conduit's residence time.
""",
        formulas=(
            Formula("Plug flow (travel time tau)",
                    "A = A0 exp(-k1 tau)\n"
                    "B = A0 k1 (exp(-k1 tau) - exp(-k2 tau)) / (k2 - k1)      "
                    "(k1 = k2 = k:  B = A0 k tau exp(-k tau))\n"
                    "C = A0 - A - B",
                    "the solution of a linear decay chain, usually credited "
                    "to Bateman (1910); record not confirmed. Derived here "
                    "by integrating dA/dt = -k1 A, dB/dt = k1 A - k2 B, "
                    "dC/dt = k2 B over the travel time, which is what a "
                    "parcel in steady plug flow experiences."),
            Formula("N completely mixed tanks in series, a = k1 tau / N, b = k2 tau / N",
                    "A_N = A0 (1 + a)^-N\n"
                    "B_N = A0 a ((1 + a)^-N - (1 + b)^-N) / (b - a)      "
                    "(a = b:  B_N = A0 N a (1 + a)^-(N + 1))\n"
                    "C_N = A0 - A_N - B_N",
                    "derived here from the steady balance of each tank, "
                    "0 = (c_in - c) N / tau + reaction, by induction over "
                    "the tanks. N = 1 is one completely mixed tank. The "
                    "reactor balance is that of Rossman and Huber (2016); "
                    "the chain result is not taken from it."),
            Formula("Peak of the intermediate in plug flow",
                    "tau* = ln(k2 / k1) / (k2 - k1)      (k1 = k2 = k:  tau* = 1 / k)",
                    "derived here from dB/dt = 0."),
        ),
        parameters={"length_m": CH_L, "velocity_m_per_s": CH_U, "travel_time_s": CH_TAU,
                    "k1_tau_values": "0.5, 1, 2, 5", "k2_over_k1_values": "0.2, 1, 5",
                    "tank_counts": "1, 5, 20"},
        assumptions="""
Steady flow, no dispersion, rates independent of temperature and
concentration, equal mass units and unit yields (so the sum is conserved),
steady state reached (several travel times, or several residence times for
the tank models).
""",
        measured="Steady outlet concentrations of A, B and C.",
        metric="Absolute error of each species as a fraction of the inlet "
               "concentration of A, against the columns that match the "
               "solver's representation; the other columns show the "
               "formulation difference. A + B + C against the inlet "
               "concentration.",
        tolerance={"c_frac_of_inlet": 0.01, "c_frac_of_inlet_eulerian": 0.02,
                   "mass_sum_frac": 1.0e-6,
                   "basis": _NO_EVIDENCE + " The Eulerian limit is wider "
                            "because numerical diffusion moves its outlet "
                            "from the plug-flow values towards the tank "
                            "values; the mass sum is a conservation "
                            "requirement."},
        sources=(_RM3, ("chapra1997", "textbook treatment of plug-flow and "
                                      "mixed-flow reactors; background")),
        columns={"k1_tau": "first rate times travel time",
                 "k2_tau": "second rate times travel time",
                 "a_plug": "A, plug flow", "b_plug": "B, plug flow", "c_plug": "C, plug flow",
                 "a_1_tank": "A, one mixed tank", "b_1_tank": "B, one mixed tank",
                 "c_1_tank": "C, one mixed tank",
                 "a_5_tanks": "A, 5 tanks in series", "b_5_tanks": "B, 5 tanks in series",
                 "c_5_tanks": "C, 5 tanks in series",
                 "a_20_tanks": "A, 20 tanks in series", "b_20_tanks": "B, 20 tanks in series",
                 "c_20_tanks": "C, 20 tanks in series"},
        table=_chain, solvers=SOLVERS, solver_note=RX_NOTE,
        engine_run=ENGINE_RUN,
        related="`quality/reactions` runs the engine on a single step A -> B "
                "in a closed reactor against exp(-k t), for all three "
                "solvers. This case adds a second step and through-flow.",
    ),
    RefCase(
        id="reversible-equilibrium-stiff",
        title="Reversible reaction A <-> B in a batch: relaxation to "
              "equilibrium over a ladder of stiffness",
        domain=REACTIONS, status=refkit.STATUS_REFERENCE,
        statement=f"""
A and B convert into each other in a closed, mixed volume, forward at kf and
back at kr. The mixture relaxes exponentially to the equilibrium where the
two rates balance, at the combined rate kf + kr. The table steps the
combined rate so that its product with a {RV_DT:g} s step runs from 0.01
(slow against the step) to a million (equilibrium reached within a
millionth of a step). The exact answer is known at every rung, so each
error-controlled integrator the engine offers can be graded on accuracy at
the slow end and on stability at the stiff end, and the equilibrium
(`EQUIL`) form can be checked against the algebraic limit. The integrators
are {", ".join(INTEGRATORS)}.

`EUL` is graded differently (regraded on 2026-12-22, after the first engine
run). It takes one explicit Euler step per quality step and has no error
control, so its distance from the exact answer is a property of the method
at the chosen step, not of the engine. It is graded on whether it is the
method it says it is: against the explicit Euler columns, at the slow
rungs. Its distance from the exact answer is reported beside that.
""",
        model=_RX_ENGINE + f"""
Still water in a storage node, or in a conduit with no flow, so that
transport does nothing and every transport solver should give the same
answer. Two `BULK` species in the same mass units, A = {RV_A0:g} and
B = {RV_B0:g} initially, routing step and reaction `TIMESTEP` {RV_DT:g} s.

- Rate form: `RATE A -kf*A + kr*B` and `RATE B kf*A - kr*B`, run once with
  each `SOLVER`. The manual says `EUL` does no error control. The first
  engine run showed that it takes one step per quality step and does not
  substep; the last three columns give that method's values.
- Equilibrium form: a conserved total as a third, inert species, A given by
  an `EQUIL` residual such as `kf*A - kr*(TOT - A)`, and B by the `FORMULA`
  `TOT - A`. This arrangement was written from the manual's description of
  the three forms (section 8.3) and has not been tried.
""",
        formulas=(
            Formula("Relaxation",
                    "dA/dt = -kf A + kr B,   dB/dt = kf A - kr B,   A + B = A0 + B0\n"
                    "A(t) = A_eq + (A0 - A_eq) exp(-(kf + kr) t)",
                    "derived here: eliminating B gives dA/dt = -(kf + kr) "
                    "(A - A_eq), a linear equation with constant "
                    "coefficients."),
            Formula("Equilibrium",
                    "kf A_eq = kr B_eq:   A_eq = kr (A0 + B0) / (kf + kr),   "
                    "B_eq = kf (A0 + B0) / (kf + kr)",
                    "derived here; it is the root of the residual an `EQUIL` "
                    "expression drives to zero (engine manual, section 8.3) "
                    "together with conservation of A + B."),
            Formula("Explicit Euler, one step per reaction step, s = (kf + kr) dt",
                    "A_n = A_eq + (A0 - A_eq) (1 - s)^n",
                    "derived here from the amplification factor of explicit "
                    "Euler for a linear equation. Stability limits of this "
                    "kind are the subject of Hairer and Wanner (1996), which "
                    "the engine manual cites for its stiff integrators; the "
                    "expression was not taken from the book."),
        ),
        parameters={"step_s": RV_DT, "kf_over_kr": RV_K, "a_initial": RV_A0,
                    "b_initial": RV_B0, "rate_times_step_values": "1e-2 to 1e6 by decades",
                    "integrators": ", ".join(INTEGRATORS)},
        assumptions="""
A closed, completely mixed volume at constant temperature, equal mass units.
From a rate-times-step of 100 upward the exact answer after one step is the
equilibrium to within double precision, so those rungs test whether an
integrator reaches it and stays there, not how it gets there.
""",
        measured="A and B after 1, 10 and 100 steps at every rung, for each "
                 "integrator, and for the equilibrium form.",
        metric="Absolute error of A (as a fraction of A0 + B0) after 1, 10 "
               "and 100 steps; A + B against its initial value; no negative "
               "concentration. Report, per integrator, the highest rung at "
               "which the error limit is met. For `EUL` the error of A is "
               "taken against the explicit Euler columns.",
        tolerance={"a_abs": 0.001, "sum_frac": 1.0e-9, "equil_form_abs": 1.0e-6,
                   "explicit_euler_abs": 1.0e-6,
                   "explicit_euler": "against the explicit Euler columns, for "
                                     "rate_times_step <= 0.1 only",
                   "basis": "first proposals. The limit on A is 0.1 % of "
                            "the total, for the error-controlled integrators "
                            "at their default `RTOL` and `ATOL`. One explicit "
                            "Euler step per quality step is 0.14 % and 1.4 % "
                            "from the exact answer at rate-times-step 0.01 "
                            "and 0.1, so that limit cannot be met by the "
                            "method; `EUL` is instead held to its own "
                            "recurrence within 1e-6 of the total, which is "
                            "about ten times the resolution of the "
                            "single-precision output (the first run measured "
                            "1.6e-8). The limit was added on 2026-12-22; no "
                            "other limit was changed. Above a rate-times-step "
                            "of 2 the method is unstable; that is the "
                            "method, not a defect."},
        sources=(("hairer1996", "stiff integrators (Rosenbrock, backward "
                                "differentiation), cited by the engine manual; "
                                "the book was not read"),),
        columns={"rate_times_step": "(kf + kr) times the step",
                 "kf_per_s": "forward rate", "kr_per_s": "reverse rate",
                 "a_after_1_step": "exact A after one step",
                 "a_after_10_steps": "exact A after ten steps",
                 "a_after_100_steps": "exact A after a hundred steps",
                 "a_equilibrium": "A at equilibrium", "b_equilibrium": "B at equilibrium",
                 "a_explicit_euler_1_step": "A after one explicit Euler step without "
                                            "substeps (the reference for `EUL`)",
                 "a_explicit_euler_10_steps": "A after ten such steps",
                 "a_explicit_euler_100_steps": "A after a hundred such steps"},
        table=_reversible, solvers=SOLVERS, solver_note=RX_NOTE,
        engine_run=ENGINE_RUN,
        related="`quality/reactions` runs the engine on irreversible A -> B "
                "with all three solvers and four rate units; the engine's "
                "unit tests cover the integrators. Neither grades a "
                "reversible or stiff system against a closed form.",
    ),
    RefCase(
        id="water-age-tank",
        title="Water age in a completely mixed tank at constant flow",
        domain=AGE, status=refkit.STATUS_REFERENCE,
        statement=f"""
A tank of constant volume V receives a constant flow Q of water whose age is
a_in. The water in it grows one hour older per hour, while inflow replaces
it at the rate Q / V. The age rises or falls exponentially to the inflow age
plus the residence time V / Q ({AT_TAU_H:g} h here). The case tests the aging
term and volume-weighted mixing together, for fresh inflow, for inflow that
arrives already aged, and for a tank that starts with old water.
""",
        model=_AGE_ENGINE + f"""
One storage node of constant volume with steady inflow and outflow,
V / Q = {AT_TAU_H:g} h (for example 720 m3 and 0.1 m3/s); `WATER_AGE` on; the
inflow age from `[WATER_AGE_SOURCES]` for the inflow's pathway (0 or 4 h),
the starting age from `INITIAL_STATE` (0 or 10 h).
""",
        formulas=(
            Formula("Age balance of a mixed tank",
                    "da/dt = 1 - (Q / V) (a - a_in)",
                    "derived here from the balance of age times volume, "
                    "d(V a)/dt = Q a_in - Q a + V, which is the continuous "
                    "form of the manual's two steps (advance by the step, "
                    "then mix by volume; section 9.2.1)."),
            Formula("Solution",
                    "a(t) = a_in + V / Q + (a_0 - a_in - V / Q) exp(-Q t / V)\n"
                    "steady:  a = a_in + V / Q",
                    "exact solution of the linear equation above, derived "
                    "here. That the mean age of the contents of a mixed "
                    "vessel is V / Q is the standard result of "
                    "residence-time theory (Danckwerts 1953; the paper was "
                    "not read)."),
        ),
        parameters={"residence_time_h": AT_TAU_H, "inflow_ages_h": "0, 4, 0",
                    "initial_ages_h": "0, 0, 10"},
        assumptions="""
Constant volume and flow, instant complete mixing. The engine advances age
by whole routing steps before mixing, so its steady value may differ from
a_in + V / Q by up to one routing step depending on whether the inflow of a
step is aged with the tank; the tolerance allows for that.
""",
        measured="Age in the node every half hour for 12 hours.",
        metric="Maximum absolute error of the age; error of the steady value.",
        tolerance={"age_abs_h": 0.02, "steady_abs_h": 0.02,
                   "basis": _NO_EVIDENCE + " 0.02 h is 72 s: one routing "
                            "step of up to a minute plus the time "
                            "discretisation of the transient."},
        sources=(_DANCKWERTS, _RM3),
        columns={"t_h": "time",
                 "age_fresh_inflow_h": "age, inflow age 0, initial age 0",
                 "age_aged_inflow_h": "age, inflow age 4 h, initial age 0",
                 "age_standing_water_h": "age, inflow age 0, initial age 10 h"},
        table=_age_tank, solvers=SOLVERS, solver_note=AGE_NOTE,
        engine_run=ENGINE_RUN,
    ),
    RefCase(
        id="water-age-conduit",
        title="Water age along a conduit at constant velocity: plug flow "
              "against mixed tanks in series",
        domain=AGE, status=refkit.STATUS_REFERENCE,
        statement=f"""
Water flows down a conduit {AC_L:g} m long at {AC_U:g} m/s. At the start the
conduit holds water of age zero; the inflow has a fixed age (zero, or
{AC_AIN_H:g} h in the last two columns). In plug flow the age at a point
grows with time until the water that entered at the start arrives, and from
then on it is the inflow age plus the travel time to that point. A scheme
that treats each conduit as a mixed tank reaches the same steady age at
every node, but approaches it smoothly; both are tabulated. The case tests
aging during travel and shows the transient that separates the transport
representations.
""",
        model=_AGE_ENGINE + f"""
A uniform channel {AC_L:g} m long in steady uniform flow at {AC_U:g} m/s,
split into 4 equal conduits (and into 20 for the finer tank column), so that
there are nodes at 250, 500, 750 and 1000 m; `WATER_AGE` on with
`INITIAL_STATE` 0 and the inflow age 0 or {AC_AIN_H:g} h. `LEGACY` should
follow the tank columns for the number of conduits used; `EULERIAN_ARD` with
dispersion off and `LAGRANGIAN` should follow the plug-flow column, the
Eulerian scheme with its front smeared by numerical diffusion.
""",
        formulas=(
            Formula("Plug flow",
                    "x >  u t:   a = a_init + t\n"
                    "x <= u t:   a = a_in + x / u\n"
                    "steady:     a = a_in + x / u",
                    "derived here by following parcels (da/dt = 1 along "
                    "dx/dt = u). It equals a_in + min(t, x / u) only when "
                    "the water initially in the conduit has the age of the "
                    "inflow."),
            Formula("Node j of N mixed tanks in series, s = N t / tau, tau = L / u",
                    "da_j/dt = 1 - (N / tau) (a_j - a_{j-1}),   a_0 = a_in,   a_j(0) = a_init\n"
                    "a_j(t) = (tau / N) sum_{i=1..j} P(i, s) + a_in P(j, s) + a_init (1 - P(j, s))\n"
                    "P(i, s) = 1 - exp(-s) sum_{m<i} s^m / m!\n"
                    "steady:  a_j = a_in + j tau / N",
                    "derived here from the cascade of tank age balances (see "
                    "`water-age-tank`); the tests integrate the cascade "
                    "numerically and compare. The tanks-in-series "
                    "representation is that of Rossman and Huber (2016); "
                    "the age result is not taken from it."),
        ),
        parameters={"length_m": AC_L, "velocity_m_per_s": AC_U, "travel_time_s": AC_TAU,
                    "initial_age_h": 0.0, "inflow_ages_h": f"0, {AC_AIN_H:g}",
                    "tank_counts": "4, 20"},
        assumptions="""
Steady uniform flow, no dispersion, equal conduits. In plug flow the age has
a kink or a jump where the initial water ends (x = u t); a mesh scheme
smears it, which is the scheme's numerical diffusion and is reported, not
failed.
""",
        measured="Age at the four nodes at the tabulated times, and the "
                 "steady profile.",
        metric="Maximum absolute error of the age at each node against the "
               "column for the solver's representation, at times away from "
               "the arrival of the initial water (|x - u t| above two cell "
               "or conduit lengths) for the plug-flow column; error of the "
               "steady profile for every solver.",
        tolerance={"age_abs_h": 0.02, "steady_abs_h": 0.02,
                   "basis": _NO_EVIDENCE + " 0.02 h is 72 s against a "
                            "travel time of 2000 s; it allows one routing "
                            "step of up to a minute."},
        sources=(_DANCKWERTS, _RM3),
        columns={"t_s": "time", "x_m": "distance from the inlet",
                 "age_plug_h": "age, plug flow, fresh inflow",
                 "age_4_tanks_h": "age, 4 mixed tanks in series, fresh inflow",
                 "age_20_tanks_h": "age, 20 mixed tanks in series, fresh inflow",
                 "age_plug_aged_inflow_h": "age, plug flow, inflow age 1 h",
                 "age_4_tanks_aged_inflow_h": "age, 4 mixed tanks, inflow age 1 h"},
        table=_age_conduit, solvers=SOLVERS, solver_note=AGE_NOTE,
        engine_run=ENGINE_RUN,
        related="`tanks-in-series-rtd` in the transport suite gives the "
                "residence-time distribution of the same tank chain.",
    ),
]


def gen_refs(check: bool = False) -> list[str]:
    return refkit.gen_refs(CASES_DIR, CASES, SUITE, GENERATOR, check=check)
