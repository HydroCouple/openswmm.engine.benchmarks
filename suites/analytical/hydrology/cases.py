#!/usr/bin/env python3
"""Case registry of the hydrology suite (reference only; no engine runs)."""
from __future__ import annotations

from pathlib import Path

from suites.analytical import refkit
from suites.analytical.refkit import Formula, RefCase, Table, sig

from . import references as R

SUITE = "analytical/hydrology"
GENERATOR = "python -m suites.analytical.hydrology.suite --gen-refs"
CASES_DIR = Path(__file__).resolve().parent / "cases"
DOMAIN = "hydrology"
MM_H = 1.0e-3 / 3600.0                    # 1 mm/h in m/s
_NO_EVIDENCE = "a first proposal with no engine evidence."

# ── kinematic plane ─────────────────────────────────────────────────────────
KP_L, KP_S, KP_N, KP_I = 100.0, 0.01, 0.02, 50.0 * MM_H
KP_ALPHA = R.plane_alpha(KP_S, KP_N)
KP_TE = R.plane_time_to_equilibrium(KP_L, KP_I, KP_ALPHA)
KP_TR = 900.0                              # rain stops, after equilibrium
assert KP_TR > KP_TE


def _plane() -> Table:
    rows = []
    for i in range(0, 61):
        t = i * 30.0
        if t <= KP_TR:
            q = R.plane_outflow_rising(t, KP_L, KP_I, KP_ALPHA)
        else:
            q = R.plane_outflow_recession(t - KP_TR, KP_L, KP_I, KP_ALPHA)
        rows.append((t, sig(KP_I / MM_H) if t < KP_TR else 0.0, q, q / (KP_I * KP_L)))
    return Table(("t_s", "rain_mm_per_h", "outflow_m2_per_s", "outflow_over_equilibrium"),
                 rows,
                 (f"time to equilibrium {KP_TE:.9g} s; equilibrium outflow "
                  f"{KP_I * KP_L:.9g} m2/s; rain stops at {KP_TR:g} s",
                  f"storage at equilibrium "
                  f"{R.plane_equilibrium_storage(KP_L, KP_I, KP_ALPHA):.9g} m2"))


# ── nonlinear reservoir ─────────────────────────────────────────────────────
NR_AREA, NR_W, NR_S, NR_N, NR_DS, NR_I = 10000.0, 100.0, 0.01, 0.015, 0.002, 30.0 * MM_H
NR_A = R.reservoir_coefficient(NR_W, NR_AREA, NR_S, NR_N)
NR_YE = R.reservoir_equilibrium_depth(NR_I, NR_A)
NR_TS = NR_DS / NR_I
NR_FRACTIONS = (0.0, 0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 0.95, 0.99)


def _reservoir() -> Table:
    rows = [(0.0, 0.0, 0.0, 0.0)]
    for frac in NR_FRACTIONS:
        y = frac * NR_YE
        t = NR_TS + R.reservoir_time_to_depth(y, NR_I, NR_A)
        q = NR_A * y ** R.M_MANNING
        rows.append((t, NR_DS + y, q / MM_H, q * NR_AREA))
    return Table(("t_s", "depth_m", "runoff_mm_per_h", "runoff_m3_per_s"), rows,
                 (f"depression storage fills at {NR_TS:.9g} s; equilibrium depth "
                  f"above it {NR_YE:.9g} m; equilibrium runoff {NR_I * NR_AREA:.9g} m3/s",))


# ── Green-Ampt with ponding ─────────────────────────────────────────────────
GA_KS, GA_PSI, GA_DTH, GA_I = 10.0 * MM_H, 0.11, 0.30, 30.0 * MM_H
GA_TP, GA_FP = R.mein_larson_ponding(GA_I, GA_KS, GA_PSI, GA_DTH)


def _green_ampt() -> Table:
    rows = []
    for i in range(0, 25):
        t = i * 300.0
        f_cum = R.green_ampt_cumulative(t, GA_I, GA_KS, GA_PSI, GA_DTH)
        rate = R.green_ampt_rate(f_cum, GA_I, GA_KS, GA_PSI, GA_DTH)
        rows.append((t, f_cum * 1000.0, rate / MM_H, (GA_I * t - f_cum) * 1000.0))
    return Table(("t_s", "cumulative_infiltration_mm", "infiltration_rate_mm_per_h",
                  "cumulative_excess_mm"), rows,
                 (f"ponding at {GA_TP:.9g} s with {GA_FP * 1000:.9g} mm infiltrated",))


CASES: list[RefCase] = [
    RefCase(
        id="kinematic-plane-hydrograph",
        title="Kinematic-wave hydrograph of a plane: rising limb, equilibrium and recession",
        domain=DOMAIN, status=refkit.STATUS_REFERENCE,
        statement=f"""
Rain of constant excess {KP_I / MM_H:g} mm/h falls on an initially dry plane
{KP_L:g} m long. Under the kinematic-wave approximation the outflow rises as
a power of time until the wave from the top of the plane reaches the bottom
(the time to equilibrium), stays at rainfall times length, and after the rain
stops recedes along a curve given implicitly. The case tests rain-on-mesh
overland flow: timing, peak and volume.
""",
        model=f"""
A plane {KP_L:g} m long (any width, walls on the long sides, free outflow at
the bottom), slope {KP_S:g}, Manning {KP_N:g}, no infiltration, rain for
{KP_TR:g} s. The target is 2D overland flow on a mesh, or 1D kinematic
routing; SWMM's subcatchment is a nonlinear reservoir and is tested by
`nonlinear-reservoir-constant-rain` instead. A full shallow-water solver
differs from the kinematic wave near the outlet and early in the rise; the
difference shrinks as the plane gets steeper or longer. No deck has been
written.
""",
        formulas=(
            Formula("Time to equilibrium and rising limb",
                    "q = alpha h^m,   alpha = sqrt(S) / n,   m = 5/3\n"
                    "t_e = (L / (alpha i^(m-1)))^(1/m)\n"
                    "q_L(t) = alpha (i t)^m   for t <= t_e,   q_L = i L after",
                    "derived here by the method of characteristics. It is the "
                    "kinematic-wave solution for steady rainfall of Henderson "
                    "and Wooding (1964), whose paper was not read for the form."),
            Formula("Recession after rain stops at equilibrium",
                    "q / i + m alpha^(1/m) q^((m-1)/m) (t - t_r) = L",
                    "derived here: each depth of the steady profile travels "
                    "unchanged at m alpha h^(m-1). Solved for q by bisection."),
        ),
        parameters={"length_m": KP_L, "slope": KP_S, "manning_n": KP_N,
                    "rain_mm_per_h": sig(KP_I / MM_H), "rain_duration_s": KP_TR,
                    "alpha": sig(KP_ALPHA), "time_to_equilibrium_s": sig(KP_TE),
                    "equilibrium_outflow_m2_per_s": sig(KP_I * KP_L)},
        assumptions="""
Kinematic wave: friction slope equals bed slope. Wide plane (hydraulic radius
equals depth), uniform rain, dry start, no infiltration, rain lasting longer
than the time to equilibrium.
""",
        measured="Outflow per unit width at the bottom of the plane every 30 s "
                 "for 30 minutes.",
        metric="Time to reach 95 % of equilibrium outflow; root-mean-square "
               "error of outflow over equilibrium outflow; runoff volume "
               "against rainfall volume.",
        tolerance={"outflow_rms_frac": 0.05, "time_to_95pct_frac": 0.05,
                   "volume_frac": 0.001,
                   "basis": "a first proposal with no engine evidence; a "
                            "shallow-water solver is expected to differ from "
                            "the kinematic reference within these limits on "
                            "this slope, which a run must confirm."},
        sources=(("henderson1964", "kinematic-wave overland flow under steady "
                                   "rainfall of finite duration"),
                 ("woolhiser1967", "the rising hydrograph from the full "
                                   "equations, and when the kinematic wave applies"),
                 ("morris1980", "partial equilibrium and recession hydrographs")),
        columns={"t_s": "time since rain began", "rain_mm_per_h": "rainfall excess",
                 "outflow_m2_per_s": "outflow per unit width",
                 "outflow_over_equilibrium": "outflow divided by i L"},
        table=_plane,
        related="`kinwave-step-inflow-rectangular-conduit` in the manufactured "
                "suite covers kinematic routing in a conduit.",
    ),
    RefCase(
        id="nonlinear-reservoir-constant-rain",
        title="Nonlinear reservoir (SWMM subcatchment) under constant rainfall",
        domain=DOMAIN, status=refkit.STATUS_REFERENCE,
        statement=f"""
SWMM turns rainfall into runoff by treating a subcatchment as a shallow
reservoir whose outflow is Manning flow over its width. Under constant
rainfall on an impervious surface the depth first fills the depression
storage, then rises towards the depth at which runoff equals rainfall. The
time to reach any depth is given by an exact series, so the table lists time
against depth and runoff.
""",
        model=f"""
One subcatchment, {NR_AREA / 10000:g} ha, 100 % impervious, no zero-storage
fraction, width {NR_W:g} m, slope {NR_S * 100:g} %, Manning {NR_N:g},
depression storage {NR_DS * 1000:g} mm, no evaporation, constant rain of
{NR_I / MM_H:g} mm/h, runoff routed straight to an outfall. Wet time step
small against the rise time (a few seconds). No deck has been written.
""",
        formulas=(
            Formula("Reservoir balance",
                    "dd/dt = i - a (d - ds)^(5/3),   a = W sqrt(S) / (A n)   (SI)",
                    "the SWMM subcatchment runoff equation (Rossman and Huber "
                    "2016, Reference Manual Volume I), for d above the "
                    "depression storage ds; below it dd/dt = i."),
            Formula("Time to reach a depth y above depression storage",
                    "t = ds / i + (y / i) sum_{k>=0} r^k / (1 + 5 k / 3),   "
                    "r = a y^(5/3) / i",
                    "derived here by expanding 1 / (i - a y^(5/3)) and "
                    "integrating term by term. Exact, but an infinite series "
                    "and not an elementary closed form; the tests compare it "
                    "with a Runge-Kutta integration."),
            Formula("Equilibrium", "y_e = (i / a)^(3/5),   runoff = i A",
                    "the steady state of the balance."),
        ),
        parameters={"area_m2": NR_AREA, "width_m": NR_W, "slope": NR_S,
                    "manning_n": NR_N, "depression_storage_m": NR_DS,
                    "rain_mm_per_h": sig(NR_I / MM_H), "coefficient_a": sig(NR_A),
                    "equilibrium_depth_above_storage_m": sig(NR_YE),
                    "time_to_fill_storage_s": sig(NR_TS)},
        assumptions="Impervious surface, constant rain, no evaporation, dry "
                    "start. The rows are at chosen depths, so their times are "
                    "not evenly spaced: interpolate the model output to them.",
        measured="Runoff and depth at the tabulated times.",
        metric="Relative error of runoff at each tabulated time with runoff "
               "above 5 % of equilibrium; error of the time depression "
               "storage fills.",
        tolerance={"runoff_frac": 0.02, "basis": _NO_EVIDENCE},
        sources=(("rossmanhuber2016rm1", "the nonlinear reservoir formulation"),),
        columns={"t_s": "time since rain began", "depth_m": "depth on the surface",
                 "runoff_mm_per_h": "runoff per unit area",
                 "runoff_m3_per_s": "runoff from the subcatchment"},
        table=_reservoir,
    ),
    RefCase(
        id="green-ampt-ponding",
        title="Green-Ampt infiltration under steady rain with Mein-Larson ponding time",
        domain=DOMAIN, status=refkit.STATUS_REFERENCE,
        statement=f"""
Steady rain of {GA_I / MM_H:g} mm/h falls on a soil whose saturated
conductivity is {GA_KS / MM_H:g} mm/h. At first all of it infiltrates. When
the Green-Ampt capacity has fallen to the rain rate the surface ponds, and
from then on infiltration follows the implicit Green-Ampt curve and the rest
becomes rainfall excess. The case tests the switch at ponding, which the
existing ponded-from-the-start case does not reach.
""",
        model="""
One pervious subcatchment (or a 2D mesh with infiltration) with Green-Ampt
infiltration, suction head 110 mm, conductivity 10 mm/h, initial moisture
deficit 0.30, no depression storage, constant rain for two hours. Compare
cumulative infiltration; the excess is rain minus infiltration. No deck has
been written.
""",
        formulas=(
            Formula("Ponding",
                    "F_p = Ks psi dtheta / (i - Ks),   t_p = F_p / i",
                    "Mein and Larson (1973)."),
            Formula("After ponding",
                    "Ks (t - t_p) = F - F_p - psi dtheta ln((F + psi dtheta) / "
                    "(F_p + psi dtheta))\n"
                    "f = Ks (1 + psi dtheta / F)",
                    "Green and Ampt (1911) integrated from the ponding point; "
                    "solved for F by bisection. The tests compare it with a "
                    "Runge-Kutta integration of dF/dt = min(i, f)."),
        ),
        parameters={"rain_mm_per_h": sig(GA_I / MM_H), "ks_mm_per_h": sig(GA_KS / MM_H),
                    "suction_head_m": GA_PSI, "moisture_deficit": GA_DTH,
                    "ponding_time_s": sig(GA_TP),
                    "infiltration_at_ponding_mm": sig(GA_FP * 1000)},
        assumptions="""
Sharp wetting front, uniform initial moisture, a ponded depth small against
the suction head, steady rain greater than the conductivity. Soil values are
round numbers chosen for the case, not taken from a table.
""",
        measured="Cumulative infiltration and infiltration rate every five minutes.",
        metric="Relative error of cumulative infiltration at each time; error "
               "of the ponding time.",
        tolerance={"cumulative_infiltration_frac": 0.02, "ponding_time_frac": 0.05,
                   "basis": _NO_EVIDENCE},
        sources=(("meinlarson1973", "ponding time under steady rain"),
                 ("greenampt1911", "the infiltration model")),
        columns={"t_s": "time since rain began",
                 "cumulative_infiltration_mm": "cumulative infiltration",
                 "infiltration_rate_mm_per_h": "infiltration rate",
                 "cumulative_excess_mm": "rain minus infiltration"},
        table=_green_ampt,
        related="`grnampt-saturated-trajectory` (ponded from the start) and "
                "`infil-horton-constant-rainfall` (Horton cumulative "
                "infiltration) in the manufactured suite. Horton is not "
                "repeated here.",
    ),
]


def gen_refs(check: bool = False) -> list[str]:
    return refkit.gen_refs(CASES_DIR, CASES, SUITE, GENERATOR, check=check)
