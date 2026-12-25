#!/usr/bin/env python3
"""Case registry of the groundwater suite (reference only; no engine runs)."""
from __future__ import annotations

import math
from pathlib import Path

from suites.analytical import refkit
from suites.analytical.refkit import Formula, RefCase, Table, sig

from . import references as R

SUITE = "analytical/groundwater"
GENERATOR = "python -m suites.analytical.groundwater.suite --gen-refs"
CASES_DIR = Path(__file__).resolve().parent / "cases"
DOMAIN = "2D groundwater"
DAY = 86400.0

_ENGINE = """
The target is the engine's 2D groundwater module: an unconfined aquifer on the
2D mesh whose lateral flux is Darcy flow through the saturated thickness, with
a specific yield for storage. The reference is for the saturated zone alone,
so the unsaturated zone must not delay or hold water (start it at equilibrium,
or use the engine's option that makes recharge reach the water table
directly). No deck has been written; the boundary and source features named
below must be matched to the engine's input sections when one is.
"""

# ── Theis ───────────────────────────────────────────────────────────────────
TH_K, TH_B, TH_SY, TH_Q = 1.0e-4, 20.0, 0.1, 1.0e-3
TH_T = TH_K * TH_B
TH_RADII = (10.0, 20.0, 50.0, 100.0, 200.0)
TH_DAYS = (0.5, 1.0, 2.0, 5.0, 10.0)
TH_RMAX = 1000.0


def _theis() -> Table:
    rows = [(d, r, R.theis_u(r, d * DAY, TH_T, TH_SY),
             R.theis_drawdown(TH_Q, TH_T, TH_SY, r, d * DAY))
            for d in TH_DAYS for r in TH_RADII]
    edge = R.theis_drawdown(TH_Q, TH_T, TH_SY, TH_RMAX, TH_DAYS[-1] * DAY)
    return Table(("t_days", "r_m", "u", "drawdown_m"), rows,
                 (f"T = {TH_T:g} m2/s, S = {TH_SY:g}, Q = {TH_Q:g} m3/s",
                  f"drawdown at r = {TH_RMAX:g} m after {TH_DAYS[-1]:g} days: {edge:.3e} m"))


# ── Dupuit ──────────────────────────────────────────────────────────────────
DU_L, DU_H1, DU_H2, DU_K, DU_N, DU_DX = 200.0, 6.0, 4.0, 1.0e-4, 1.0e-7, 10.0
DU_XD = R.dupuit_divide(DU_H1, DU_H2, DU_L, DU_N, DU_K)


def _dupuit() -> Table:
    rows = []
    for i in range(int(DU_L / DU_DX) + 1):
        x = i * DU_DX
        rows.append((x, R.dupuit_head(x, DU_H1, DU_H2, DU_L, DU_N, DU_K),
                     R.dupuit_flow(x, DU_H1, DU_H2, DU_L, DU_N, DU_K)))
    return Table(("x_m", "head_m", "flow_m2_per_s"), rows,
                 (f"crest at x = {DU_XD:.9g} m, height "
                  f"{R.dupuit_head(DU_XD, DU_H1, DU_H2, DU_L, DU_N, DU_K):.9g} m",
                  f"outflow at x = 0: {-R.dupuit_flow(0.0, DU_H1, DU_H2, DU_L, DU_N, DU_K):.9g} "
                  f"m2/s, at x = L: {R.dupuit_flow(DU_L, DU_H1, DU_H2, DU_L, DU_N, DU_K):.9g} m2/s"))


# ── Boussinesq ──────────────────────────────────────────────────────────────
BQ_B, BQ_D, BQ_K, BQ_F = 100.0, 2.0, 1.0e-4, 0.1
BQ_A = R.boussinesq_rate(BQ_K, BQ_D, BQ_F, BQ_B)


def _boussinesq_profile() -> Table:
    rows = []
    for i in range(21):
        xi = i / 20.0
        phi = R.boussinesq_shape(xi)
        rows.append((xi * BQ_B, phi, BQ_D * phi))
    return Table(("x_m", "phi", "head_t0_m"), rows,
                 ("initial water table; at time t every head is this one "
                  "divided by (1 + a t)", f"a = {BQ_A:.9g} 1/s"))


def _boussinesq_recession() -> Table:
    rows = []
    for d in range(0, 125, 5):
        t = d * DAY
        rows.append((float(d), BQ_D / (1.0 + BQ_A * t),
                     R.boussinesq_outflow(t, BQ_K, BQ_D, BQ_F, BQ_B),
                     R.boussinesq_storage(t, BQ_K, BQ_D, BQ_F, BQ_B)))
    return Table(("t_days", "head_at_divide_m", "outflow_m2_per_s", "storage_m2"), rows,
                 (f"a = {BQ_A:.9g} 1/s (1/a = {1.0 / BQ_A / DAY:.6g} days)",
                  f"-dq/dt = k q^1.5 with k = "
                  f"{R.boussinesq_recession_constant(BQ_K, BQ_F, BQ_B):.9g} m^-1 s^-0.5"))


# ── step head ───────────────────────────────────────────────────────────────
ST_K, ST_B, ST_SY, ST_DH = 1.0e-4, 20.0, 0.1, 0.2
ST_T = ST_K * ST_B
ST_DAYS = (1.0, 5.0, 20.0)
ST_LMIN = 1600.0


def _step() -> Table:
    rows = [(d, float(x), R.step_head(float(x), d * DAY, ST_B, ST_DH, ST_T, ST_SY))
            for d in ST_DAYS for x in range(0, 625, 25)]
    head = tuple(f"t = {d:g} days: inflow {R.step_inflow(d * DAY, ST_DH, ST_T, ST_SY):.9g} "
                 f"m2/s, cumulative {R.step_volume(d * DAY, ST_DH, ST_T, ST_SY):.9g} m2"
                 for d in ST_DAYS)
    return Table(("t_days", "x_m", "head_m"), rows, head)


# ── sorbing front ───────────────────────────────────────────────────────────
SF_V, SF_ALPHA_L, SF_N, SF_RHO_B = 1.0e-5, 1.0, 0.3, 1855.0
SF_D = SF_ALPHA_L * SF_V
SF_R = (1.0, 2.0, 5.0)
SF_KD = tuple((r - 1.0) * SF_N / SF_RHO_B for r in SF_R)        # m3/kg
SF_DAYS = (20.0, 40.0, 60.0)
SF_L, SF_DX = 120.0, 2.5
SF_K, SF_B, SF_GRAD = 2.0e-3, 20.0, 1.5e-3


def _sorbing_front() -> Table:
    rows = [(d, i * SF_DX)
            + tuple(R.sorbing_front(i * SF_DX, d * DAY, SF_V, SF_D, r) for r in SF_R)
            + tuple(R.sorbing_front_flux_inlet(i * SF_DX, d * DAY, SF_V, SF_D, r)
                    for r in SF_R)
            for d in SF_DAYS for i in range(int(SF_L / SF_DX) + 1)]
    head = tuple(f"R = {r:g}: Kd = {kd * 1000:.9g} L/kg; front (v t / R) at "
                 + ", ".join(f"{SF_V * d * DAY / r:.6g} m" for d in SF_DAYS)
                 for r, kd in zip(SF_R, SF_KD))
    head += ("c_over_c0_r*: fixed concentration at the inlet (Ogata-Banks), for "
             "comparison; c_flux_inlet_over_c0_r*: flux inlet, the reference an "
             "engine run is graded against",)
    return Table(("t_days", "x_m") + tuple(f"c_over_c0_r{r:g}" for r in SF_R)
                 + tuple(f"c_flux_inlet_over_c0_r{r:g}" for r in SF_R), rows, head)


_TROCH = ("troch2013", "review of hydraulic (Dupuit-Boussinesq) groundwater "
                       "theory; background, not the source of the formula")

#: First run on an engine; the suite's ENGINE_RUN_REPORT.md has the results.
ENGINE_RUN = "2026-12-22 (openswmm.engine 6.0.0-alpha.4, the build of 2026-12-21)"

CASES: list[RefCase] = [
    RefCase(
        id="theis-radial-drawdown",
        title="Transient radial drawdown to a well of constant discharge (Theis)",
        domain=DOMAIN, status=refkit.STATUS_REFERENCE,
        statement=f"""
A well pumps {TH_Q * 1000:g} L/s from a flat, uniform aquifer that is initially
level. The drawdown spreads radially; at radius r and time t it is given by
the Theis well function. The case tests lateral diffusion of the water table
on a 2D mesh, radial symmetry on a mesh that has none, and the storage term.
""",
        model=_ENGINE + f"""
A square or circular mesh reaching at least {TH_RMAX:g} m from the well in
every direction, refined towards it; hydraulic conductivity {TH_K:g} m/s,
saturated thickness {TH_B:g} m, specific yield {TH_SY:g}; a constant
withdrawal at the centre; fixed head or no-flow at the outer boundary (the
drawdown there is below 1e-8 m at the end, so either will do). The well is a
point in the reference: compare at radii of several cell sizes or more.
""",
        formulas=(
            Formula("Drawdown",
                    "s(r, t) = Q / (4 pi T) W(u),   u = r^2 S / (4 T t)\n"
                    "W(u) = E1(u) = integral from u to infinity of exp(-y) / y dy",
                    "Theis (1935). Evaluated here by the series and continued "
                    "fraction of E1; the tests check it against quadrature "
                    "and against the radial diffusion equation."),
        ),
        parameters={
            "hydraulic_conductivity_m_per_s": TH_K, "saturated_thickness_m": TH_B,
            "transmissivity_m2_per_s": TH_T, "specific_yield": TH_SY,
            "discharge_m3_per_s": TH_Q, "minimum_boundary_distance_m": TH_RMAX,
        },
        assumptions=f"""
Theis's aquifer has constant transmissivity. An unconfined aquifer's
transmissivity falls with the water table, so the reference holds for
drawdown much smaller than the saturated thickness: here the largest value in
the table is {max(r[3] for r in _theis().rows):.3f} m, about
{max(r[3] for r in _theis().rows) / TH_B * 100:.1f} % of {TH_B:g} m, and the
departure is of that relative order. Halving the discharge halves it, which
is how to separate it from discretisation error. Infinite extent, a fully
penetrating well of negligible radius, and instant release from storage.
""",
        measured="Drawdown at five radii and five times, averaged over the "
                 "cells at each radius; the spread around each ring (a "
                 "symmetry check); and the storage change against Q t.",
        metric="Relative error of the ring-mean drawdown at each (r, t) with "
               "drawdown above 0.01 m; maximum over those points.",
        tolerance={"drawdown_frac": 0.05, "ring_spread_frac": 0.02,
                   "storage_balance_frac": 0.001,
                   "basis": "a first proposal with no engine evidence. The "
                            "reference's own linearisation error is about 1 %."},
        sources=(("theis1935", "the solution"),),
        columns={"t_days": "time since pumping began", "r_m": "distance from the well",
                 "u": "Theis argument r^2 S / (4 T t)", "drawdown_m": "drawdown"},
        table=_theis,
    ),
    RefCase(
        id="dupuit-recharge-mound",
        title="Steady water table between two fixed heads with uniform recharge (Dupuit)",
        domain=DOMAIN, status=refkit.STATUS_REFERENCE,
        statement=f"""
A strip of unconfined aquifer {DU_L:g} m long lies between two water bodies
held at {DU_H1:g} m and {DU_H2:g} m above its flat base, and receives uniform
recharge. At steady state the square of the water-table height is a parabola
in x. With these values the recharge builds a crest {DU_XD:g} m from the
higher boundary, so water leaves through both sides. The case tests the
nonlinear lateral flux (conductivity times saturated thickness) and the
recharge source in one steady balance.
""",
        model=_ENGINE + f"""
A strip mesh {DU_L:g} m long (any width, no-flow sides), fixed heads at the
two ends, hydraulic conductivity {DU_K:g} m/s, recharge {DU_N:g} m/s applied
to the water table. Run to steady state from any initial level; specific
yield affects only how long that takes.
""",
        formulas=(
            Formula("Water table",
                    "h(x)^2 = h1^2 - (h1^2 - h2^2) x / L + (N / K) x (L - x)",
                    "derived here by integrating d/dx (K h dh/dx) + N = 0 with "
                    "the two fixed heads. The classical Dupuit result; the "
                    "catalogue did not search for the original, so none is cited."),
            Formula("Flow and crest",
                    "q(x) = K (h1^2 - h2^2) / (2 L) - N (L / 2 - x)\n"
                    "x_crest = L / 2 - K (h1^2 - h2^2) / (2 N L)",
                    "derived here from the same integration; q(L) - q(0) = N L."),
        ),
        parameters={
            "length_m": DU_L, "head_x0_m": DU_H1, "head_xL_m": DU_H2,
            "hydraulic_conductivity_m_per_s": DU_K, "recharge_m_per_s": DU_N,
            "crest_x_m": sig(DU_XD),
            "crest_head_m": sig(R.dupuit_head(DU_XD, DU_H1, DU_H2, DU_L, DU_N, DU_K)),
        },
        assumptions="""
Horizontal flow, uniform over the saturated thickness (the Dupuit
assumption), which is also what a depth-integrated model solves: for such a
model the reference is exact, and what remains is discretisation error. No
seepage face at the boundaries.
""",
        measured="Water-table height along the strip at steady state, and the "
                 "outflow through each end.",
        metric="Maximum absolute head error over the strip, as a fraction of "
               "h1 - h2; relative error of each boundary outflow; the two "
               "outflows must sum to N L.",
        tolerance={"head_frac_of_h1_minus_h2": 0.01, "outflow_frac": 0.02,
                   "balance_frac": 0.001,
                   "basis": "a first proposal with no engine evidence; the "
                            "balance limit is a conservation check and should "
                            "hold to solver tolerance."},
        sources=(_TROCH,
                 ("kirkham1958", "steady rainfall seepage to drains: a related "
                                 "steady-recharge problem")),
        columns={"x_m": "distance from the higher boundary",
                 "head_m": "water-table height above the base",
                 "flow_m2_per_s": "discharge per unit width in +x"},
        table=_dupuit,
    ),
    RefCase(
        id="boussinesq-recession-profile",
        title="Boussinesq drainage recession: water-table shape (nonlinear similarity form)",
        domain=DOMAIN, status=refkit.STATUS_REFERENCE,
        statement=f"""
An unconfined aquifer on a flat base drains to a channel at x = 0 whose level
is at the base; the divide is {BQ_B:g} m away. The nonlinear Boussinesq
equation has a solution that keeps its shape while it decays, the late-time
form of drainage recession. Started from that shape, a model should keep it.
This table is the shape; `boussinesq-recession-outflow` is the decay.

This is the nonlinear form (no linearisation): transmissivity is conductivity
times the local saturated thickness, which goes to zero at the channel.
""",
        model=_ENGINE + f"""
A strip mesh {BQ_B:g} m long, fixed head at the aquifer base at x = 0, no
flow at x = {BQ_B:g} m, hydraulic conductivity {BQ_K:g} m/s, specific yield
{BQ_F:g}, no recharge. Initial water table from the `head_t0_m` column. The
profile is vertical at the channel (h grows as the square root of x), so the
first cells carry most of the error; refine towards x = 0.
""",
        formulas=(
            Formula("Similarity solution",
                    "h(x, t) = D phi(x / B) / (1 + a t),   a = c K D / (f B^2)\n"
                    "x / B = I(phi) / I(1),   I(phi) = integral 0..phi of s ds / sqrt(1 - s^3)\n"
                    "I(1) = B(2/3, 1/2) / 3,   c = B(2/3, 1/2)^2 / 6 = 1.1155",
                    "derived here by separating variables in f dh/dt = K d/dx "
                    "(h dh/dx) with h = 0 at the channel and no flow at the "
                    "divide. It is the classical late-time solution attributed "
                    "to Boussinesq (1904), a record the catalogue did not "
                    "search; Brutsaert and Nieber (1977) use its outflow form."),
        ),
        parameters={
            "breadth_m": BQ_B, "initial_head_at_divide_m": BQ_D,
            "hydraulic_conductivity_m_per_s": BQ_K, "drainable_porosity": BQ_F,
            "rate_a_per_s": sig(BQ_A), "mean_of_phi": sig(R.BOUSSINESQ_MEAN),
        },
        assumptions="""
Dupuit flow on a horizontal base, a channel that fully penetrates the aquifer
and holds no water above the base, no recharge and no seepage face. Exact for
the nonlinear Boussinesq equation from the stated initial condition.
""",
        measured="Water-table height along the strip at several times, each "
                 "divided by the height at the divide at that time.",
        metric="Maximum absolute error of the normalised profile over "
               "x >= 0.05 B, at t = 30, 60 and 120 days.",
        tolerance={"normalised_profile_abs": 0.02,
                   "basis": "a first proposal with no engine evidence."},
        sources=(("brutsaert1977", "recession analysis built on this solution's outflow"),
                 _TROCH),
        columns={"x_m": "distance from the channel", "phi": "relative height h / h(B)",
                 "head_t0_m": "initial water-table height"},
        table=_boussinesq_profile,
    ),
    RefCase(
        id="boussinesq-recession-outflow",
        title="Boussinesq drainage recession: outflow, head and storage in time",
        domain=DOMAIN, status=refkit.STATUS_REFERENCE,
        statement="""
The decay that goes with `boussinesq-recession-profile`: the head at the
divide falls as 1 / (1 + a t), the outflow to the channel as its square, and
the outflow obeys -dq/dt = k q^(3/2). This is the relation recession analysis
uses to infer aquifer properties from streamflow.
""",
        model="As `boussinesq-recession-profile`, same run.",
        formulas=(
            Formula("Outflow per unit length of channel, one side",
                    "q(t) = (B(2/3,1/2) / 3) K D^2 / B / (1 + a t)^2 = "
                    "0.8624 K D^2 / (B (1 + a t)^2)",
                    "derived here: K h dh/dx of the similarity profile at the channel."),
            Formula("Storage",
                    "S(t) = f D B (2 / B(2/3,1/2)) / (1 + a t) = 0.7731 f D B / (1 + a t)",
                    "derived here: the profile's mean height; dS/dt = -q, "
                    "which the tests check."),
            Formula("Recession relation",
                    "-dq/dt = k q^(3/2),   k = 2.4025 sqrt(K) / (f B^(3/2))",
                    "derived here from q(t). For a basin of area A and channel "
                    "length L drained from both sides it reads -dQ/dt = 4.805 "
                    "sqrt(K) L / (f A^(3/2)) Q^(3/2), the late-time form of "
                    "Brutsaert and Nieber (1977); their paper was not read to "
                    "compare the constant."),
        ),
        parameters={
            "breadth_m": BQ_B, "initial_head_at_divide_m": BQ_D,
            "hydraulic_conductivity_m_per_s": BQ_K, "drainable_porosity": BQ_F,
            "rate_a_per_s": sig(BQ_A),
            "recession_constant": sig(R.boussinesq_recession_constant(BQ_K, BQ_F, BQ_B)),
        },
        assumptions="As `boussinesq-recession-profile`.",
        measured="Outflow to the channel, head at the divide and stored volume "
                 "every five days for 120 days.",
        metric="Relative error of each series; the fitted exponent of -dq/dt "
               "against q (reference 1.5); storage change against cumulative "
               "outflow.",
        tolerance={"outflow_frac": 0.05, "head_at_divide_frac": 0.02,
                   "exponent_abs": 0.05, "balance_frac": 0.001,
                   "basis": "a first proposal with no engine evidence."},
        sources=(("brutsaert1977", "recession analysis: -dQ/dt = a Q^b"), _TROCH),
        columns={"t_days": "time", "head_at_divide_m": "water-table height at x = B",
                 "outflow_m2_per_s": "outflow per unit length of channel, one side",
                 "storage_m2": "drainable water per unit length of channel, one side"},
        table=_boussinesq_recession,
    ),
    RefCase(
        id="step-head-erfc",
        title="Response to a step change in boundary head (linearised, erfc)",
        domain=DOMAIN, status=refkit.STATUS_REFERENCE,
        statement=f"""
A level water table {ST_B:g} m above the base meets a channel whose level
rises by {ST_DH:g} m at t = 0 and stays there. The rise diffuses into the
aquifer as a complementary error function. The case tests the transient
storage term and the lateral flux at a boundary: bank storage in its simplest
form.
""",
        model=_ENGINE + f"""
A strip mesh at least {ST_LMIN:g} m long (the head change there is below
1e-8 of the step after 20 days), fixed head {ST_B + ST_DH:g} m at x = 0,
no flow at the far end, initial head {ST_B:g} m, hydraulic conductivity
{ST_K:g} m/s, specific yield {ST_SY:g}, no recharge.
""",
        formulas=(
            Formula("Head",
                    "h(x, t) = h0 + dh erfc(x / (2 sqrt(D t))),   D = T / S = K b / Sy",
                    "the standard solution of the linear diffusion equation on "
                    "a half line for a step at the boundary. No reference for "
                    "it is in the confirmed catalogue, so none is cited; the "
                    "tests check the equation, the boundary values and the "
                    "water balance."),
            Formula("Inflow at the boundary",
                    "q(t) = dh sqrt(T S / (pi t)),   V(t) = 2 dh sqrt(T S t / pi)",
                    "derived here from the head solution: -T dh/dx at x = 0 "
                    "and its time integral."),
        ),
        parameters={
            "hydraulic_conductivity_m_per_s": ST_K, "initial_saturated_thickness_m": ST_B,
            "transmissivity_m2_per_s": ST_T, "specific_yield": ST_SY,
            "head_step_m": ST_DH, "diffusivity_m2_per_s": sig(ST_T / ST_SY),
            "minimum_length_m": ST_LMIN,
        },
        assumptions=f"""
Linearised: transmissivity is taken at the initial saturated thickness. The
step is {ST_DH / ST_B * 100:g} % of that thickness, so the true (nonlinear)
response differs at that relative order; halving the step halves the
difference. Semi-infinite aquifer.
""",
        measured="Head along the strip at 1, 5 and 20 days, and the inflow "
                 "through the boundary with its running total.",
        metric="Maximum absolute head error as a fraction of the step; "
               "relative error of the cumulative inflow at each time.",
        tolerance={"head_frac_of_step": 0.03, "cumulative_inflow_frac": 0.03,
                   "basis": "a first proposal with no engine evidence; the "
                            "linearisation accounts for about a tenth of it "
                            "(0.2 % of the step in head, 0.3 % in inflow)."},
        sources=(_TROCH,),
        columns={"t_days": "time since the step", "x_m": "distance from the boundary",
                 "head_m": "water-table height above the base"},
        table=_step,
    ),
    RefCase(
        id="sorbing-front-retarded",
        title="Advancing front of a linearly sorbing solute in uniform "
              "groundwater flow (retarded front behind a flux inlet)",
        domain=DOMAIN, status=refkit.STATUS_REFERENCE,
        statement=f"""
Groundwater moves uniformly through a strip of aquifer at a seepage velocity
of {SF_V:g} m/s. From t = 0 the inflow boundary carries a solute at
concentration C0. A solute that does not sorb advances with the water and
spreads by dispersion. One that sorbs linearly to the grains moves the same
way, but R times more slowly, because R - 1 parts of it sit on the solid for
every part in the water. The table gives the front for R = 1, 2 and 5, so
the retarded fronts can be compared with the conservative one. The case
tests advection, dispersion and equilibrium sorption in the aquifer's
saturated zone, and the mass balance between dissolved and sorbed solute.

Two inlets are tabulated. With a fixed concentration at the inlet the
solution is that of Ogata and Banks. With a fixed solute flux, where solute
enters only with the inflowing water, it is a different closed form whose
front sits about D / v behind. The engine has the second kind of inlet, so
an engine run is graded against the flux-inlet columns (regraded on
2026-12-22, after the first engine run); the Ogata-Banks columns are kept
for comparison.
""",
        model=f"""
The target is solute transport in the engine's 2D mesh aquifer, saturated
zone, with sorption and dispersion. The engine manual lists it as
experimental (its section 11.2), and the sorption relation is stated only in
the engine's design note `docs/design/groundwater-transport.md`; both must
were checked against the source when the deck was written
(`ENGINE_RUN_REPORT.md` in the suite folder).

A strip mesh at least {SF_L:g} m long (any width, no-flow sides) between two
fixed heads, with the unsaturated zone holding no solute and adding no
recharge. A hydraulic conductivity of {SF_K:g} m/s, a porosity of {SF_N:g}
and a head gradient of {SF_GRAD:g} give the seepage velocity; with a
saturated thickness near {SF_B:g} m the thickness, and so the velocity,
varies by under 1 % along the strip. Longitudinal dispersivity {SF_ALPHA_L:g}
m and no molecular diffusion, so D = {SF_D:g} m2/s. Bulk density
{SF_RHO_B:g} kg/m3 and the tabulated Kd for each R. The inflow boundary
carries the solute at C0 with the inflowing water: a flux inlet, the only
kind the engine's input offers.

Settled when the deck was written. Kd is entered in L/kg and the density
entered is the grain density, so the deck gives rho_s = rho_bulk / (1 - n)
(the manual's equation 11-1, R_f = 1 + (1 - n) rho_s Kd / n, is the same R).
The engine's output is the total inventory over the water volume, which for
a sorbing solute is R times the dissolved concentration; the grader divides
by R, because the reference is the dissolved concentration.
""",
        formulas=(
            Formula("Retardation factor",
                    "R = 1 + Kd rho_bulk / theta",
                    "derived here from the engine's relation C = M / "
                    "(V_water + Kd rho_bulk V_bulk) (design note "
                    "`docs/design/groundwater-transport.md`): with V_water = "
                    "theta V_bulk the mass in a bulk volume is M = (theta + "
                    "Kd rho_bulk) V_bulk C = R theta V_bulk C, so storage "
                    "is R theta dC/dt while only the dissolved part is "
                    "carried and dispersed. It is the usual retardation "
                    "factor of linear equilibrium sorption."),
            Formula("Concentration",
                    "R dC/dt + v dC/dx = D d2C/dx2,   C(0, t) = C0,   C(x, 0) = 0\n"
                    "C / C0 = 1/2 erfc((R x - v t) / (2 sqrt(D R t)))\n"
                    "       + 1/2 exp(v x / D) erfc((R x + v t) / (2 sqrt(D R t)))",
                    "the solution of Ogata and Banks (1961) with velocity "
                    "and dispersion coefficient divided by R; the division "
                    "was derived here, and the tests check the expression "
                    "against the retarded equation. Evaluated with the "
                    "`ogata-banks` reference of the transport suite, so "
                    "R = 1 is that case's formula."),
            Formula("Concentration behind a flux inlet (graded on the engine)",
                    "R dC/dt + v dC/dx = D d2C/dx2,   v C - D dC/dx = v C0 at x = 0,"
                    "   C(x, 0) = 0\n"
                    "a = (R x - v t) / (2 sqrt(D R t)),   b = (R x + v t) / "
                    "(2 sqrt(D R t)),   P = v^2 t / (D R)\n"
                    "C / C0 = 1/2 erfc(a) + sqrt(P / pi) exp(-a^2)\n"
                    "       - 1/2 (1 + v x / D + P) exp(v x / D) erfc(b)",
                    "the standard solution for a third-type inlet, usually "
                    "attributed to Lindstrom et al. (1967); the paper was "
                    "not read and the expression was not taken from it. The "
                    "tests check it against the equation, the inlet "
                    "condition and the mass v C0 t that enters."),
            Formula("Retardation as a change of clock",
                    "C_R(x, t) = C_1(x, t / R)",
                    "derived here: dividing the equation by R leaves the "
                    "conservative equation in the time t / R, for either "
                    "inlet. A scheme that is first order in space keeps this "
                    "property, so it tests sorption apart from numerical "
                    "dispersion."),
            Formula("Mass in the strip, per unit area",
                    "R theta integral of C dx = theta integral 0..t of "
                    "(v C - D dC/dx) at x = 0",
                    "derived here: dissolved plus sorbed mass equals what "
                    "crossed the inlet by advection and dispersion. The "
                    "tests check it by quadrature."),
        ),
        parameters={
            "seepage_velocity_m_per_s": SF_V, "dispersivity_m": SF_ALPHA_L,
            "dispersion_m2_per_s": SF_D, "porosity": SF_N,
            "bulk_density_kg_per_m3": SF_RHO_B,
            "retardation_factors": "1, 2, 5",
            "kd_l_per_kg": ", ".join(f"{sig(kd * 1000, 6):g}" for kd in SF_KD),
            "hydraulic_conductivity_m_per_s": SF_K, "head_gradient": SF_GRAD,
            "saturated_thickness_m": SF_B, "length_m": SF_L, "sample_spacing_m": SF_DX,
        },
        assumptions=f"""
Uniform, steady flow; linear, instantaneous and reversible sorption; an
inlet of fixed solute flux for the graded columns and of fixed concentration
for the comparison columns; a strip long
enough that the outflow boundary is ahead of the front (at {SF_DAYS[-1]:g}
days the conservative front is at {SF_V * SF_DAYS[-1] * DAY:.0f} m and
C / C0 is below 1e-4 at {SF_L:g} m). In an unconfined strip the velocity
rises slightly towards the outflow as the water table falls; with the
values above that is under 1 % and shifts the front by the same fraction.
""",
        measured="Dissolved concentration along the strip at 20, 40 and 60 "
                 "days for each retardation factor; the position of "
                 "C / C0 = 0.5; dissolved plus sorbed mass in the strip.",
        metric="Against the flux-inlet columns: root-mean-square and maximum "
               "error of C / C0 at each time; the ratio of the front positions "
               "for R = 1 and for R = 2 or 5 (reference R, to within the "
               "dispersion term); the mass in the strip against the inlet "
               "flux; and the largest difference between the profile for R "
               "at time t and the profile for R = 1 at t / R.",
        tolerance={"c_over_c0_rms": 0.02, "c_over_c0_max": 0.05,
                   "front_position_frac": 0.03, "mass_balance_frac": 0.001,
                   "retardation_scaling_max": 0.001,
                   "basis": "first proposals. The concentration limits are "
                            "those proposed for `ogata-banks`, and the mass "
                            "limit is a conservation check; neither was "
                            "changed when the reference was changed to the "
                            "flux inlet on 2026-12-22. The limit on the "
                            "retardation clock was added then: the property "
                            "is exact for the equation, and the first run "
                            "measured 3e-6. With first-order upwind "
                            "transport the engine fails the concentration "
                            "and front limits at 1.25 to 5 m cells through "
                            "numerical dispersion; those cells are marked "
                            "expected failures while the retardation clock "
                            "and the mass hold."},
        sources=(("ogata1961", "the conservative solution"),
                 ("lindstrom1967", "usually cited for the flux-inlet solution; "
                                   "record confirmed by DOI, paper not read"),
                 ("wexler1992", "analytical solutions for solute transport "
                                "in ground water with uniform flow; "
                                "background, contents known from a snippet")),
        columns={"t_days": "time since the inlet concentration was applied",
                 "x_m": "distance from the inlet",
                 "c_over_c0_r1": "fixed-concentration inlet: dissolved concentration "
                                 "over C0, no sorption (R = 1)",
                 "c_over_c0_r2": "fixed-concentration inlet, R = 2",
                 "c_over_c0_r5": "fixed-concentration inlet, R = 5",
                 "c_flux_inlet_over_c0_r1": "flux inlet (graded on the engine): dissolved "
                                            "concentration over C0, R = 1",
                 "c_flux_inlet_over_c0_r2": "flux inlet, R = 2",
                 "c_flux_inlet_over_c0_r5": "flux inlet, R = 5"},
        table=_sorbing_front,
        engine_run=ENGINE_RUN,
        related="`ogata-banks` in the transport suite is the conservative "
                "solution in a channel; the R = 1 column here is the same "
                "formula with groundwater values.",
    ),
    RefCase(
        id="vauclin-1979-recharge",
        title="Transient water-table recharge experiment (Vauclin et al. 1979)",
        domain=DOMAIN, status=refkit.STATUS_PLANNED, reference_class="observed",
        statement="""
The laboratory experiment of Vauclin, Khanji and Vachaud (1979): a
two-dimensional soil slab with a water table, recharged from the surface over
part of its width, with the water table and the unsaturated zone above it
both measured. It is the standard measured test of coupled unsaturated and
saturated flow, and so of the module's two zones working together, which no
analytic case here exercises.
""",
        model=_ENGINE.replace(
            "The reference is for the saturated zone alone,\nso the unsaturated "
            "zone must not delay or hold water (start it at equilibrium,\nor use "
            "the engine's option that makes recharge reach the water table\n"
            "directly). ", "") + """
To be written from the paper: slab dimensions, soil hydraulic properties,
recharge rate and width, boundary conditions. None of these is recorded
here, because the catalogue confirmed the bibliographic record only. Whether
a depth-integrated two-zone model can represent the experiment's vertical
section is itself a question the comparison would answer.
""",
        measured="Water-table position along the slab at the paper's times.",
        metric="Observed fit, reported and not gated: root-mean-square and "
               "maximum error of the water-table position at each time.",
        tolerance={"gate": "report",
                   "basis": "a measured reference supports validation, with "
                            "the measurement uncertainty stated; no limit is "
                            "proposed before the data are in hand."},
        sources=(("vauclin1979", "the experiment"),),
        planned={
            "data": "not held here; the paper's figures would have to be "
                    "digitised, or the data obtained from the authors",
            "licence": "unverified (journal article; no open dataset is "
                       "recorded in the catalogue)",
            "needs": "the paper itself, to set up the model and to state the "
                     "measurement uncertainty",
        },
    ),
]


def gen_refs(check: bool = False) -> list[str]:
    return refkit.gen_refs(CASES_DIR, CASES, SUITE, GENERATOR, check=check)
