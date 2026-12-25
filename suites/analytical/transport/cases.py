#!/usr/bin/env python3
"""Case registry of the transport suite (reference only; no engine runs).

Eulerian cases come first, then the Lagrangian (particle) cases, whose
references are expected values with sampling tolerances.
"""
from __future__ import annotations

import math
from pathlib import Path

from suites.analytical import refkit
from suites.analytical.refkit import Formula, RefCase, Table, sig

from . import particles as P
from . import references as R

SUITE = "analytical/transport"
GENERATOR = "python -m suites.analytical.transport.suite --gen-refs"
CASES_DIR = Path(__file__).resolve().parent / "cases"
EULERIAN = "pollutant transport, Eulerian"
LAGRANGIAN = "pollutant transport, Lagrangian particles"

_ANY = """
The reference is the exact solution of the transport equation, so it applies
to either transport scheme: the Eulerian scheme is compared cell by cell, a
particle scheme through binned concentrations, whose sampling error
`sampling-error-sqrtN` quantifies. No deck has been written.
"""
_NO_EVIDENCE = "a first proposal with no engine evidence."

# ── 1. completely mixed reactor ─────────────────────────────────────────────
CS_CIN, CS_TP, CS_TAU, CS_K = 100.0, 3.0 * 3600.0, 3600.0, 0.5 / 3600.0


def _cstr() -> Table:
    rows = []
    for i in range(0, 33):
        t = i * 900.0
        rows.append((t / 3600.0, R.cstr_square_pulse(t, CS_CIN, CS_TP, CS_TAU),
                     R.cstr_square_pulse(t, CS_CIN, CS_TP, CS_TAU, CS_K)))
    return Table(("t_h", "c_no_reaction_mg_per_l", "c_decay_mg_per_l"), rows)


# ── 2-3. advection-dispersion ───────────────────────────────────────────────
AD_V, AD_D, AD_L, AD_DX = 0.5, 5.0, 2000.0, 50.0
OB_TIMES = (600.0, 1200.0, 2400.0)
FP_TP, FP_LAM, FP_TIMES = 600.0, 5.0e-4, (1200.0, 2400.0)


def _ogata() -> Table:
    rows = [(t, float(x), R.ogata_banks(float(x), t, AD_V, AD_D))
            for t in OB_TIMES for x in range(0, int(AD_L) + 1, int(AD_DX))]
    return Table(("t_s", "x_m", "c_over_c0"), rows)


def _finite_pulse() -> Table:
    rows = [(t, float(x), R.finite_pulse(float(x), t, AD_V, AD_D, FP_TP),
             R.finite_pulse(float(x), t, AD_V, AD_D, FP_TP, FP_LAM))
            for t in FP_TIMES for x in range(0, int(AD_L) + 1, int(AD_DX))]
    return Table(("t_s", "x_m", "c_over_c0", "c_over_c0_decay"), rows)


# ── 4. pure advection ───────────────────────────────────────────────────────
SQ_V, SQ_LO, SQ_HI, SQ_C0, SQ_DX, SQ_L = 0.5, 100.0, 300.0, 100.0, 10.0, 1500.0
SQ_TIMES = (0.0, 1000.0, 2000.0)


def _square() -> Table:
    rows = []
    for i in range(int(SQ_L / SQ_DX)):
        a, b = i * SQ_DX, (i + 1) * SQ_DX
        rows.append((0.5 * (a + b),) + tuple(
            R.square_pulse_cell_mean(a, b, t, SQ_V, SQ_LO, SQ_HI, SQ_C0) for t in SQ_TIMES))
    return Table(("x_cell_centre_m",) + tuple(f"c_t{int(t)}_mg_per_l" for t in SQ_TIMES), rows,
                 (f"pulse width {SQ_HI - SQ_LO:g} m, variance about its centroid "
                  f"{(SQ_HI - SQ_LO) ** 2 / 12:.9g} m2 at every time",))


# ── 5. plug flow with decay ─────────────────────────────────────────────────
PF_V, PF_K, PF_L, PF_C0, PF_N = 0.5, 1.0e-3, 1000.0, 100.0, 20
PF_TAU = PF_L / PF_V


def _plug() -> Table:
    rows = []
    for j in range(PF_N + 1):
        x = j * PF_L / PF_N
        rows.append((x, R.plug_flow_decay(x, PF_C0, PF_K, PF_V),
                     PF_C0 * (1.0 + PF_K * PF_TAU / PF_N) ** (-j)))
    return Table(("x_m", "c_plug_flow_mg_per_l", "c_20_reactors_mg_per_l"), rows,
                 (f"outlet: plug flow {PF_C0 * math.exp(-PF_K * PF_TAU):.9g} mg/L, "
                  f"{PF_N} reactors in series "
                  f"{PF_C0 * R.tanks_decay_steady(PF_N, PF_TAU, PF_K):.9g} mg/L",))


# ── 6. tanks in series ──────────────────────────────────────────────────────
TS_TAU, TS_N = 2000.0, (1, 5, 20)


def _tanks() -> Table:
    rows = []
    for i in range(0, 61):
        t = i * 100.0
        rows.append((t,) + tuple(R.tanks_rtd(t, n, TS_TAU) for n in TS_N)
                    + tuple(R.tanks_step_response(t, n, TS_TAU) for n in TS_N))
    return Table(("t_s",) + tuple(f"e_n{n}_per_s" for n in TS_N)
                 + tuple(f"f_n{n}" for n in TS_N), rows,
                 ("mean residence time 2000 s for every n; variance tau^2 / n",))


# ── 7. 2D point source ──────────────────────────────────────────────────────
PS_M, PS_H, PS_U, PS_DL, PS_DT = 1.0, 0.5, 0.5, 1.0, 0.1
PS_TIMES = (200.0, 600.0)


def _point_source() -> Table:
    rows = []
    for t in PS_TIMES:
        xp = PS_U * t
        for off in range(-60, 61, 10):
            rows.append((t, xp + off, 0.0,
                         R.point_source_2d(xp + off, 0.0, t, PS_M, PS_H, PS_U, PS_DL, PS_DT)))
        for y in range(-20, 21, 4):
            if y:
                rows.append((t, xp, float(y),
                             R.point_source_2d(xp, float(y), t, PS_M, PS_H, PS_U, PS_DL, PS_DT)))
    return Table(("t_s", "x_m", "y_m", "c_kg_per_m3"), rows)


# ── 8. rotating hill ────────────────────────────────────────────────────────
RH_PERIOD, RH_SIGMA, RH_X0, RH_Y0, RH_D = 3600.0, 10.0, 50.0, 0.0, 0.01
RH_OMEGA = 2.0 * math.pi / RH_PERIOD


def _hill() -> Table:
    rows = []
    for i in range(0, 9):
        t = i * RH_PERIOD / 8.0
        cx, cy = R.rotated_point(RH_X0, RH_Y0, t, RH_OMEGA)
        var = RH_SIGMA ** 2 + 2.0 * RH_D * t
        rows.append((t, cx, cy, 1.0, RH_SIGMA, RH_SIGMA ** 2 / var, math.sqrt(var)))
    return Table(("t_s", "centre_x_m", "centre_y_m", "peak_no_diffusion",
                  "sigma_no_diffusion_m", "peak_diffusion", "sigma_diffusion_m"), rows,
                 ("the field at each time is peak * exp(-r^2 / (2 sigma^2)) "
                  "about the centre",))


# ── 9. particle cloud ───────────────────────────────────────────────────────
PC_N = (1000, 10000, 100000)


def _cloud() -> Table:
    rows = []
    for t in PS_TIMES:
        m = P.cloud_moments(t, PS_U, 0.0, PS_DL, PS_DT)
        for n in PC_N:
            tol = P.cloud_tolerances(n, t, PS_DL, PS_DT)
            rows.append((t, n, m["mean_x"], m["mean_y"], m["var_x"], m["var_y"],
                         tol["mean_x"], tol["mean_y"], tol["var_x"], tol["var_y"],
                         tol["cov_xy"]))
    return Table(("t_s", "particles", "mean_x_m", "mean_y_m", "var_x_m2", "var_y_m2",
                  "tol_mean_x_m", "tol_mean_y_m", "tol_var_x_m2", "tol_var_y_m2",
                  "tol_cov_xy_m2"), rows,
                 ("tolerances are three standard deviations of each estimate; "
                  "expected covariance is zero",))


# ── 10. well-mixed condition ────────────────────────────────────────────────
WM_K0, WM_A, WM_L, WM_BINS, WM_T, WM_DT = 0.1, 0.8, 100.0, 20, 20000.0, 10.0
WM_LIMIT = P.well_mixed_limit(WM_BINS)


def _well_mixed() -> Table:
    rows = []
    w = WM_L / WM_BINS
    for i in range(WM_BINS):
        a, b = i * w, (i + 1) * w
        rows.append((i, a, b, P.diffusivity(0.5 * (a + b), WM_K0, WM_A, WM_L),
                     P.uniform_fraction(a, b, WM_L),
                     P.naive_walk_fraction(a, b, WM_A, WM_L)))
    return Table(("bin", "x_lo_m", "x_hi_m", "diffusivity_mid_m2_per_s",
                  "well_mixed_fraction", "naive_walk_fraction"), rows,
                 (f"pass if the chi-square statistic of the {WM_BINS} bin counts "
                  f"against well_mixed_fraction is below {WM_LIMIT:.6g} "
                  f"(0.999 quantile, {WM_BINS - 1} degrees of freedom)",))


# ── 11. sampling error ──────────────────────────────────────────────────────
SE_N = (100, 1000, 10000, 100000, 1000000)
SE_P = (0.01, 0.05, 0.2)


def _sampling() -> Table:
    rows = [(n,) + tuple(P.count_relative_error(n, p) for p in SE_P) for n in SE_N]
    return Table(("particles",) + tuple(f"rel_error_p{p:g}" for p in SE_P), rows,
                 ("p is the share of the released mass in the sampled cell",
                  "particles for 5 % error: " + ", ".join(
                      f"p = {p:g}: {P.particles_for_error(p, 0.05)}" for p in SE_P)))


# ── 12. solid-body rotation ─────────────────────────────────────────────────
SB_STEPS = (12, 36, 120, 360, 3600)


def _rotation() -> Table:
    rows = []
    for n in SB_STEPS:
        rows.append((n, RH_PERIOD / n)
                    + tuple(P.radius_after_revolution(s, n) for s in ("euler", "midpoint", "rk4"))
                    + tuple(P.phase_error_after_revolution(s, n)
                            for s in ("euler", "midpoint", "rk4")))
    return Table(("steps_per_revolution", "dt_s", "radius_ratio_euler",
                  "radius_ratio_midpoint", "radius_ratio_rk4", "phase_error_euler_rad",
                  "phase_error_midpoint_rad", "phase_error_rk4_rad"), rows,
                 (f"exact path: x = {RH_X0:g} cos(omega t), y = {RH_X0:g} sin(omega t), "
                  f"omega = 2 pi / {RH_PERIOD:g} s; radius ratio 1 and phase error 0",))


_RM3 = ("rossmanhuber2016rm3", "SWMM's mixing equations: the reactor balance "
                               "(Eq. 5-4) and conduits as completely mixed reactors in series")
_FISCHER = ("fischer1979", "instantaneous point-source solutions for rivers")
_WELLMIXED_SOURCES = (
    ("thomson1987", "the well-mixed condition"),
    ("hunter1993", "random walks with spatially variable diffusivity"),
    ("visser1997", "the corrected random walk and its time-step requirement"),
    ("ross2004", "tests of random-walk schemes against the well-mixed condition"),
    ("grawe2011", "higher-order schemes for the same problem"),
    ("spivakovskaya2007", "idealised test cases with space-varying diffusivity"),
)

CASES: list[RefCase] = [
    RefCase(
        id="cstr-square-pulse",
        title="Completely mixed reactor, square concentration pulse (exact ODE solution)",
        domain=EULERIAN, status=refkit.STATUS_REFERENCE,
        statement=f"""
A tank of constant volume and constant through-flow receives inflow at
{CS_CIN:g} mg/L for three hours, then clean water. The concentration rises
towards the inflow value and then washes out exponentially. A second column
adds first-order decay. This is the balance SWMM applies to storage nodes and
conduits, so it tests the mixing step itself and how the time discretisation
treats a discontinuous input.

The three-hour pulse at 100 mg/L follows Figure 5-3 of the SWMM Reference
Manual Volume III as the catalogue describes it; the figure's volume and flow
are not recorded there, so the residence time here ({CS_TAU / 3600:g} h) is
this case's own.
""",
        model="""
One storage node of constant volume V with steady inflow and outflow Q,
V / Q = 1 h (for example 360 m3 and 0.1 m3/s), initially clean; the inflow
concentration follows the pulse. For the decay column give the pollutant a
first-order decay coefficient of 0.5 per hour. No deck has been written.
""",
        formulas=(
            Formula("Reactor concentration",
                    "dC/dt = (C_in - C) / tau - k C,   tau = V / Q,   r = 1 / tau + k\n"
                    "rise:  C = C_ss (1 - exp(-r t)),   C_ss = C_in / (1 + k tau)\n"
                    "fall:  C = C(t_p) exp(-r (t - t_p))",
                    "exact solution of the reactor balance for constant volume "
                    "and flow, derived here. The balance is Eq. 5-4 of Rossman "
                    "and Huber (2016), who credit the analytical treatment to "
                    "Medina et al. (1981)."),
        ),
        parameters={"inflow_concentration_mg_per_l": CS_CIN, "pulse_duration_h": CS_TP / 3600,
                    "residence_time_h": CS_TAU / 3600, "decay_per_h": CS_K * 3600},
        assumptions="Constant volume and flow, instant complete mixing, clean at t = 0.",
        measured="Concentration in the node every 15 minutes for 8 hours.",
        metric="Maximum absolute error as a fraction of the inflow "
               "concentration; the peak must not exceed the inflow concentration.",
        tolerance={"c_frac_of_inflow": 0.01, "overshoot": "none", "basis": _NO_EVIDENCE},
        sources=(_RM3, ("medina1981", "analytical solution of storage and "
                                      "treatment transients")),
        columns={"t_h": "time", "c_no_reaction_mg_per_l": "concentration, conservative",
                 "c_decay_mg_per_l": "concentration with first-order decay"},
        table=_cstr,
        related="`quality-cstr-first-order-decay` in the manufactured suite "
                "covers decay in a closed reactor (no through-flow).",
    ),
    RefCase(
        id="ogata-banks",
        title="Continuous injection with advection and dispersion (Ogata-Banks)",
        domain=EULERIAN, status=refkit.STATUS_REFERENCE,
        statement=f"""
Uniform flow at {AD_V:g} m/s with a longitudinal dispersion coefficient of
{AD_D:g} m2/s. From t = 0 the inlet is held at concentration C0. A front
travels downstream at the flow velocity and spreads as the square root of
time. The case tests advection and dispersion together and gives the front
shape that numerical diffusion would be measured against.
""",
        model=_ANY + f"""
A uniform channel (or a strip of 2D cells) at least {AD_L:g} m long in steady
uniform flow, with the dispersion coefficient set explicitly and the inlet
concentration fixed. SWMM 5's conduit transport has no explicit dispersion
term (its manual says so): for that scheme use `tanks-in-series-rtd` instead.
""",
        formulas=(
            Formula("Concentration",
                    "C / C0 = 1/2 erfc((x - v t) / (2 sqrt(D t)))\n"
                    "       + 1/2 exp(v x / D) erfc((x + v t) / (2 sqrt(D t)))",
                    "Ogata and Banks (1961). The catalogue confirmed the "
                    "record but could not open the paper, so the expression "
                    "was written from the standard form and the tests check "
                    "that it solves the equation with C(0, t) = C0."),
        ),
        parameters={"velocity_m_per_s": AD_V, "dispersion_m2_per_s": AD_D,
                    "length_m": AD_L, "sample_spacing_m": AD_DX},
        assumptions="""
Semi-infinite domain: the outlet must be beyond the front at the last time.
Constant velocity and dispersion coefficient; the inlet is a fixed
concentration (first-type boundary), not a fixed mass flux.
""",
        measured="Concentration along the channel at 600, 1200 and 2400 s.",
        metric="Root-mean-square and maximum error of C / C0 at each time; "
               "the front position (C / C0 = 0.5) and its 16-84 % width.",
        tolerance={"c_over_c0_rms": 0.02, "c_over_c0_max": 0.05, "basis": _NO_EVIDENCE},
        sources=(("ogata1961", "the solution"),
                 ("rossmanhuber2016rm3", "states the 1D advection-dispersion "
                                         "equation and that SWMM does not include "
                                         "longitudinal dispersion explicitly")),
        columns={"t_s": "time", "x_m": "distance from the inlet",
                 "c_over_c0": "concentration over inlet concentration"},
        table=_ogata,
    ),
    RefCase(
        id="finite-pulse-dispersion",
        title="Finite-duration inlet pulse with dispersion, with and without decay",
        domain=EULERIAN, status=refkit.STATUS_REFERENCE,
        statement=f"""
The flow of `ogata-banks`, with the inlet held at C0 for {FP_TP:g} s and
clean afterwards. The pulse travels downstream, spreads and, in the second
column, decays at {FP_LAM:g} per second. It is the usual shape of a spill or
a tracer test.
""",
        model=_ANY + "As `ogata-banks`, with the inlet concentration returned "
                     "to zero after the pulse.",
        formulas=(
            Formula("Continuous injection with first-order decay",
                    "A(x, t) = 1/2 exp((v - u) x / (2 D)) erfc((x - u t) / (2 sqrt(D t)))\n"
                    "        + 1/2 exp((v + u) x / (2 D)) erfc((x + u t) / (2 sqrt(D t)))\n"
                    "u = sqrt(v^2 + 4 lambda D)",
                    "the standard extension of the Ogata-Banks solution to "
                    "first-order decay. The compendium usually cited for it "
                    "(van Genuchten and Alves 1982) is unconfirmed in the "
                    "catalogue, so the tests check the expression against the "
                    "equation."),
            Formula("Pulse",
                    "C / C0 = A(x, t) - A(x, t - t_p)   for t > t_p",
                    "superposition, derived here. Runkel (1996) gives an exact "
                    "solution for a load of finite duration; its boundary "
                    "treatment was not read and may differ from the fixed "
                    "concentration used here."),
        ),
        parameters={"velocity_m_per_s": AD_V, "dispersion_m2_per_s": AD_D,
                    "pulse_duration_s": FP_TP, "decay_per_s": FP_LAM,
                    "length_m": AD_L, "sample_spacing_m": AD_DX},
        assumptions="As `ogata-banks`.",
        measured="Concentration along the channel at 1200 and 2400 s.",
        metric="Root-mean-square and maximum error of C / C0; peak value, "
               "peak position and the mass in the channel.",
        tolerance={"c_over_c0_rms": 0.02, "peak_frac": 0.05, "peak_position_m": 25.0,
                   "basis": _NO_EVIDENCE},
        sources=(("runkel1996", "exact solution for a load of finite duration"),
                 ("ogata1961", "the continuous-injection solution it is built from")),
        columns={"t_s": "time", "x_m": "distance from the inlet",
                 "c_over_c0": "conservative", "c_over_c0_decay": "with first-order decay"},
        table=_finite_pulse,
    ),
    RefCase(
        id="square-pulse-advection",
        title="Pure advection of a square pulse (numerical diffusion and overshoot)",
        domain=EULERIAN, status=refkit.STATUS_REFERENCE,
        statement=f"""
A square pulse {SQ_HI - SQ_LO:g} m long travels at {SQ_V:g} m/s with no
dispersion and no reaction. The exact answer is the same pulse further
downstream. Any spreading, overshoot or loss of mass is the scheme's own. The
table gives the exact cell means on a {SQ_DX:g} m grid.
""",
        model=_ANY + f"""
A uniform channel {SQ_L:g} m long in steady uniform flow, dispersion off,
initial concentration {SQ_C0:g} mg/L between {SQ_LO:g} and {SQ_HI:g} m and
zero elsewhere, clean inflow. Run to 2000 s; the pulse stays inside the
domain.
""",
        formulas=(
            Formula("Translation", "C(x, t) = C(x - v t, 0)",
                    "exact solution of dC/dt + v dC/dx = 0."),
            Formula("Numerical diffusion from the result",
                    "D_num = (var(t) - w^2 / 12) / (2 t)",
                    "derived here: a pulse of width w has variance w^2 / 12 "
                    "about its centroid, and diffusion adds 2 D t."),
        ),
        parameters={"velocity_m_per_s": SQ_V, "pulse_start_m": SQ_LO, "pulse_end_m": SQ_HI,
                    "concentration_mg_per_l": SQ_C0, "cell_size_m": SQ_DX,
                    "length_m": SQ_L},
        assumptions="Constant velocity; the pulse edges fall on cell faces at "
                    "the three tabulated times.",
        measured="Cell concentrations at 1000 and 2000 s.",
        metric="L1 error norm; maximum and minimum concentration (overshoot "
               "and undershoot); mass; centroid; variance and the numerical "
               "diffusion coefficient it implies.",
        tolerance={"mass_frac": 1e-6, "overshoot_frac": 0.0, "centroid_m": 5.0,
                   "l1_norm": "report",
                   "basis": "conservation and boundedness are requirements; "
                            "the L1 norm is scheme-dependent and is reported "
                            "until there is engine evidence."},
        sources=(("leonard1991", "advection of step and other profiles at "
                                 "constant velocity as a scheme test (profiles "
                                 "known to the catalogue from a snippet)"),
                 ("rossmanboulos1996", "comparison of Eulerian and Lagrangian "
                                       "water-quality methods on pipe networks")),
        columns={"x_cell_centre_m": "cell centre",
                 "c_t0_mg_per_l": "cell mean at t = 0",
                 "c_t1000_mg_per_l": "cell mean at 1000 s",
                 "c_t2000_mg_per_l": "cell mean at 2000 s"},
        table=_square,
    ),
    RefCase(
        id="plug-flow-decay",
        title="First-order decay in steady plug flow, and in reactors in series",
        domain=EULERIAN, status=refkit.STATUS_REFERENCE,
        statement=f"""
A pollutant that decays at {PF_K:g} per second enters a uniform channel at
{PF_C0:g} mg/L and travels at {PF_V:g} m/s. At steady state the concentration
falls exponentially with distance. A scheme that treats each conduit as a
completely mixed reactor gives a different, also exact, profile, which
approaches the plug-flow one as the conduits shorten; both are tabulated for
{PF_N} conduits.
""",
        model=_ANY + f"""
A channel {PF_L:g} m long split into {PF_N} equal conduits in steady uniform
flow, constant inlet concentration, first-order decay. Run to steady state.
""",
        formulas=(
            Formula("Plug flow", "C(x) = C0 exp(-k x / v)",
                    "solution of v dC/dx = -k C, derived here."),
            Formula("N completely mixed reactors in series",
                    "C_j = C0 (1 + k tau / N)^(-j),   tau = L / v",
                    "derived here from the steady balance of each reactor; it "
                    "tends to the plug-flow profile as N grows."),
        ),
        parameters={"velocity_m_per_s": PF_V, "decay_per_s": PF_K, "length_m": PF_L,
                    "inlet_concentration_mg_per_l": PF_C0, "conduits": PF_N,
                    "k_tau": PF_K * PF_TAU},
        assumptions="Steady flow, no dispersion, decay rate independent of concentration.",
        measured="Steady concentration at each node.",
        metric="Relative error at the outlet and maximum over the nodes, "
               "against the column that matches the scheme's formulation; "
               "the other column shows the formulation error.",
        tolerance={"c_frac": 0.01, "basis": _NO_EVIDENCE},
        sources=(_RM3, ("chapra1997", "textbook treatment of plug-flow and "
                                      "mixed-flow reactors; background")),
        columns={"x_m": "distance from the inlet",
                 "c_plug_flow_mg_per_l": "exact plug-flow profile",
                 "c_20_reactors_mg_per_l": "exact profile of 20 mixed reactors in series"},
        table=_plug,
    ),
    RefCase(
        id="tanks-in-series-rtd",
        title="Residence-time distribution of completely mixed tanks in series",
        domain=EULERIAN, status=refkit.STATUS_REFERENCE,
        statement=f"""
A chain of n equal, completely mixed tanks with total residence time
{TS_TAU:g} s. A step or an instantaneous release at the inlet arrives at the
outlet spread by the mixing in each tank: the response is a gamma
distribution with mean tau and variance tau^2 / n. This is exactly how SWMM 5
routes quality through a chain of conduits, so it is the reference for the
spreading that scheme produces by construction.
""",
        model="""
A channel of n equal conduits in steady uniform flow (n = 1, 5 and 20), clean
initially, inlet concentration stepped to C0 at t = 0. The outlet
concentration over C0 is the `f` column; its time derivative is the `e`
column. No deck has been written.
""",
        formulas=(
            Formula("Residence-time density",
                    "E(t) = (n / tau)^n t^(n-1) exp(-n t / tau) / (n - 1)!",
                    "derived here as the n-fold convolution of the "
                    "single-tank response. The textbook usually cited "
                    "(Levenspiel) is unconfirmed in the catalogue."),
            Formula("Step response",
                    "F(t) = 1 - exp(-n t / tau) sum_{j<n} (n t / tau)^j / j!",
                    "the integral of E, derived here."),
            Formula("Equivalent dispersion",
                    "D_eq = v dx / 2   (dx = L / n)",
                    "derived here by matching the variance tau^2 / n to the "
                    "leading-order variance 2 D L / v^3 of advection-dispersion "
                    "over a length L; valid for large n."),
        ),
        parameters={"total_residence_time_s": TS_TAU, "tank_counts": "1, 5, 20"},
        assumptions="Equal tanks, constant flow, complete mixing in each, no reaction.",
        measured="Outlet concentration over inlet concentration after a step, "
                 "every 100 s for 6000 s.",
        metric="Maximum absolute error of F; mean and variance of the "
               "response (reference tau and tau^2 / n).",
        tolerance={"f_abs": 0.02, "mean_frac": 0.01, "variance_frac": 0.05,
                   "basis": _NO_EVIDENCE},
        sources=(_RM3,),
        columns={"t_s": "time since the step or release",
                 "e_n1_per_s": "residence-time density, 1 tank",
                 "e_n5_per_s": "residence-time density, 5 tanks",
                 "e_n20_per_s": "residence-time density, 20 tanks",
                 "f_n1": "step response, 1 tank", "f_n5": "step response, 5 tanks",
                 "f_n20": "step response, 20 tanks"},
        table=_tanks,
    ),
    RefCase(
        id="point-source-2d-gaussian",
        title="Instantaneous point release in uniform 2D flow (Gaussian cloud)",
        domain=EULERIAN, status=refkit.STATUS_REFERENCE,
        statement=f"""
{PS_M:g} kg of a conservative substance is released at a point into uniform
flow {PS_H:g} m deep moving at {PS_U:g} m/s. With constant longitudinal and
transverse mixing coefficients the cloud is a Gaussian that travels with the
flow and spreads at different rates along and across it. The case tests 2D
advection with anisotropic mixing, and mass conservation.
""",
        model=_ANY + """
A flat rectangular 2D mesh in steady uniform flow, wide and long enough that
the cloud does not reach a boundary by 600 s (at least 150 m either side of
the release and 500 m downstream). Mixing coefficients set explicitly, along
and across the flow. An Eulerian run starts from the reference field at
t = 200 s, since a point cannot be resolved on a mesh; a particle run
releases at the point. The same release as `particle-cloud-moments`.
""",
        formulas=(
            Formula("Concentration",
                    "C = M / (4 pi h t sqrt(D_L D_T))\n"
                    "    exp(-(x - u t)^2 / (4 D_L t) - y^2 / (4 D_T t))",
                    "the fundamental solution of the depth-averaged "
                    "advection-diffusion equation. Solutions of this kind are "
                    "given by Fischer et al. (1979) for rivers and Wexler "
                    "(1992) for aquifers; neither was read for this exact "
                    "form, and the tests check it against the equation and "
                    "the released mass."),
        ),
        parameters={"mass_kg": PS_M, "depth_m": PS_H, "velocity_m_per_s": PS_U,
                    "longitudinal_coefficient_m2_per_s": PS_DL,
                    "transverse_coefficient_m2_per_s": PS_DT},
        assumptions="Uniform depth and velocity, constant coefficients, "
                    "unbounded domain, complete mixing over the depth.",
        measured="Concentration along the flow through the peak and across "
                 "it, at 200 and 600 s.",
        metric="Maximum error as a fraction of the peak; peak value and "
               "position; variances along and across the flow (reference "
               "2 D t); total mass.",
        tolerance={"c_frac_of_peak": 0.05, "variance_frac": 0.05, "mass_frac": 1e-6,
                   "basis": _NO_EVIDENCE},
        sources=(_FISCHER, ("wexler1992", "point-source solutions in uniform flow")),
        columns={"t_s": "time since release", "x_m": "distance along the flow from the release",
                 "y_m": "distance across the flow", "c_kg_per_m3": "depth-averaged concentration"},
        table=_point_source,
    ),
    RefCase(
        id="rotating-gaussian-hill",
        title="Gaussian hill in solid-body rotation, with and without diffusion",
        domain=EULERIAN, status=refkit.STATUS_REFERENCE,
        statement=f"""
A Gaussian hill of standard deviation {RH_SIGMA:g} m, centred {RH_X0:g} m
from the axis, is carried once round in {RH_PERIOD:g} s by solid-body
rotation. Without diffusion it must return unchanged. With isotropic
diffusion it stays Gaussian while its variance grows linearly. The flow
crosses the mesh in every direction, so the case shows grid-orientation
error that a channel test cannot.
""",
        model="""
A 2D mesh covering at least 100 m around the axis, with the velocity field
u = -omega y, v = omega x imposed. This needs transport driven by a
prescribed velocity field; whether the engine offers that is not established
here, and no deck has been written.
""",
        formulas=(
            Formula("Field",
                    "C = sigma0^2 / (sigma0^2 + 2 D t) exp(-r^2 / (2 (sigma0^2 + 2 D t)))\n"
                    "r = distance from the centre (x0 cos(omega t), x0 sin(omega t))",
                    "derived here: rigid rotation commutes with isotropic "
                    "diffusion, and a Gaussian's variance grows by 2 D t. An "
                    "example page attributes the test with diffusion to "
                    "Kuzmin and Turek (2004); that attribution is unconfirmed."),
        ),
        parameters={"period_s": RH_PERIOD, "sigma0_m": RH_SIGMA, "centre_radius_m": RH_X0,
                    "diffusion_m2_per_s": RH_D},
        assumptions="Prescribed, steady, divergence-free velocity; isotropic "
                    "constant diffusion; boundaries far from the hill.",
        measured="The field after a quarter, half and whole revolution.",
        metric="L2 error norm over the mesh; peak value; centre position; "
               "fitted standard deviation; minimum value (undershoot).",
        tolerance={"peak_frac": 0.05, "centre_m": 1.0, "undershoot": 0.0,
                   "l2_norm": "report",
                   "basis": "boundedness is a requirement; the other limits "
                            "are first proposals with no engine evidence."},
        sources=(("zalesak1979", "rotation as a test of multidimensional "
                                 "advection schemes (the slotted disk)"),
                 ("leveque1996", "advection tests in incompressible flow fields")),
        columns={"t_s": "time", "centre_x_m": "hill centre, x", "centre_y_m": "hill centre, y",
                 "peak_no_diffusion": "peak value, D = 0",
                 "sigma_no_diffusion_m": "standard deviation, D = 0",
                 "peak_diffusion": "peak value with diffusion",
                 "sigma_diffusion_m": "standard deviation with diffusion"},
        table=_hill,
    ),
    RefCase(
        id="particle-cloud-moments",
        title="Particle cloud from a point release: mean, variances and their sampling limits",
        domain=LAGRANGIAN, status=refkit.STATUS_REFERENCE,
        statement="""
The release of `point-source-2d-gaussian` as a particle model sees it: N
particles start at one point and are carried by the flow while taking random
steps. The cloud's mean position and its variances along and across the flow
are known exactly, and so is how far a finite sample may stray from them. The
table gives both, so the comparison has a stated statistical tolerance
instead of a judgement by eye.
""",
        model="""
The mesh and flow of `point-source-2d-gaussian`; N particles released at the
origin at t = 0 with the same mixing coefficients; positions written at 200
and 600 s. Repeat with different seeds to see the scatter. No deck has been
written.
""",
        formulas=(
            Formula("Moments",
                    "mean = (u t, 0),   var_x = 2 D_L t,   var_y = 2 D_T t,   cov_xy = 0",
                    "moments of the Gaussian of `point-source-2d-gaussian`; "
                    "equivalently of a drift plus a Wiener process per particle."),
            Formula("Sampling limits for N particles",
                    "mean: z sigma / sqrt(N)\n"
                    "variance: z sigma^2 sqrt(2 / (N - 1))\n"
                    "covariance: z sigma_x sigma_y / sqrt(N - 1)",
                    "derived here from the sampling distributions of a "
                    "Gaussian population; z = 3. The tests confirm the pass "
                    "rate by simulation."),
        ),
        parameters={"velocity_m_per_s": PS_U, "longitudinal_coefficient_m2_per_s": PS_DL,
                    "transverse_coefficient_m2_per_s": PS_DT, "z": 3.0},
        assumptions="""
Independent particles, uniform flow and coefficients, no boundary reached.
The limits describe sampling error only: a time-stepping error in the
particle scheme shows as a miss that does not shrink as N grows.
""",
        measured="Sample mean, variances and covariance of the particle positions.",
        metric="Each moment within its tabulated limit; with several seeds, "
               "the share of passes near 99.7 %.",
        tolerance={"each_moment": "tabulated (three standard deviations)",
                   "basis": "statistical, not empirical: a correct model "
                            "fails one moment in about 370 trials."},
        sources=(("yang2019", "depth-averaged random walk for an "
                              "instantaneous release in uniform flow; "
                              "sensitivity to particle number"),
                 ("wu2018", "depth-averaged random walk against analytical solutions"),
                 _FISCHER),
        columns={"t_s": "time since release", "particles": "N",
                 "mean_x_m": "expected mean, along the flow",
                 "mean_y_m": "expected mean, across the flow",
                 "var_x_m2": "expected variance along", "var_y_m2": "expected variance across",
                 "tol_mean_x_m": "limit on the mean along", "tol_mean_y_m": "limit on the mean across",
                 "tol_var_x_m2": "limit on the variance along",
                 "tol_var_y_m2": "limit on the variance across",
                 "tol_cov_xy_m2": "limit on the covariance"},
        table=_cloud,
    ),
    RefCase(
        id="well-mixed-condition",
        title="Well-mixed condition: a uniform particle field stays uniform "
              "under varying diffusivity",
        domain=LAGRANGIAN, status=refkit.STATUS_REFERENCE,
        statement=f"""
Particles spread evenly along a closed channel {WM_L:g} m long must stay
evenly spread, however the diffusivity varies along it. A random walk whose
step depends on the local diffusivity but lacks the drift correction fails:
particles collect where mixing is weak. The table gives the expected share of
particles in each of {WM_BINS} bins for a correct scheme (uniform) and for the
uncorrected walk, and the chi-square limit that separates them.
""",
        model=f"""
A closed channel (reflecting ends) with still water and diffusivity
K(x) = {WM_K0:g} (1 + {WM_A:g} cos(2 pi x / {WM_L:g})) m2/s, which has zero
gradient at both ends. Release N particles uniformly, run {WM_T:g} s with a
step of about {WM_DT:g} s, count particles in the {WM_BINS} bins. Use
N >= {WM_BINS * 250} so each bin expects 250 or more. In a hydrodynamic
run the diffusivity field must be imposed or produced by a depth or
velocity variation; no deck has been written.
""",
        formulas=(
            Formula("Well-mixed (correct) steady state",
                    "p(x) = 1 / L",
                    "the well-mixed condition of Thomson (1987): with the "
                    "drift term dK/dx the density obeys dp/dt = d/dx (K dp/dx), "
                    "whose steady state between reflecting walls is uniform."),
            Formula("Uncorrected walk, steady state",
                    "p(x) = sqrt(1 - a^2) / (L (1 + a cos(2 pi x / L)))",
                    "derived here: without the drift term the density obeys "
                    "dp/dt = d2(K p)/dx2, so K p is uniform."),
            Formula("Pass criterion",
                    "X2 = sum (n_i - N / B)^2 / (N / B) < chi-square quantile(0.999, B - 1)",
                    "derived here from multinomial counts of independent "
                    "particles; the quantile by the Wilson-Hilferty "
                    "approximation. The tests confirm the false-rejection "
                    "rate, and that a corrected walk passes and an "
                    "uncorrected one fails, by simulation."),
        ),
        parameters={"length_m": WM_L, "k0_m2_per_s": WM_K0, "amplitude_a": WM_A,
                    "bins": WM_BINS, "duration_s": WM_T, "time_step_s": WM_DT,
                    "chi_square_limit": sig(WM_LIMIT),
                    "time_step_scale_s": sig(P.visser_time_step(WM_K0, WM_A, WM_L))},
        assumptions=f"""
Independent particles. The time step must be small against the scale on
which the diffusivity gradient changes (about
{P.visser_time_step(WM_K0, WM_A, WM_L):.0f} s here); a step that is too long
fails the test for that reason, which is part of what it detects. By the
end of the run the uncorrected walk is within about 0.3 % of its steady
shares, so the `naive_walk_fraction` column is, to that accuracy, what an
uncorrected walk shows at the end of the run.
""",
        measured="Particle counts in the bins at the end of the run.",
        metric="The chi-square statistic against the uniform shares.",
        tolerance={"chi_square_max": sig(WM_LIMIT),
                   "basis": "statistical: a correct scheme exceeds it once in "
                            "about a thousand runs."},
        sources=_WELLMIXED_SOURCES,
        columns={"bin": "bin index", "x_lo_m": "bin start", "x_hi_m": "bin end",
                 "diffusivity_mid_m2_per_s": "diffusivity at the bin centre",
                 "well_mixed_fraction": "expected share of particles, correct scheme",
                 "naive_walk_fraction": "steady share for a walk without the drift term"},
        table=_well_mixed,
    ),
    RefCase(
        id="sampling-error-sqrtN",
        title="Sampling error of a particle-count concentration falls as 1 / sqrt(N)",
        domain=LAGRANGIAN, status=refkit.STATUS_REFERENCE,
        statement="""
A concentration read from a particle model is a count, and a count of
independent particles is binomial. Its relative error depends only on the
number of particles released and the share of the mass in the sampled cell.
The table gives it; a model's cell concentrations, repeated over seeds,
should scatter by this much and no less, and the scatter should fall by ten
when the particle number rises by a hundred.
""",
        model="""
Any particle run with a known expected concentration field (for example
`point-source-2d-gaussian`), repeated with at least 20 seeds at each of
three or more particle numbers. No deck has been written.
""",
        formulas=(
            Formula("Relative standard error of a cell count",
                    "sqrt((1 - p) / (N p)),   p = share of the mass in the cell",
                    "derived here from the binomial distribution. That "
                    "sampling error falls as one over the square root of the "
                    "sample size is general; the statement of it for particle "
                    "models that the catalogue found is from a snippet only."),
            Formula("Particles needed", "N = (1 - p) / (p e^2)   for relative error e",
                    "the same expression solved for N."),
        ),
        parameters={"particle_numbers": "100 to 1 000 000", "shares": "0.01, 0.05, 0.2"},
        assumptions="Independent particles of equal mass, plain counting (no "
                    "kernel smoothing, which trades this error for bias).",
        measured="Standard deviation over seeds of a cell's concentration, "
                 "divided by its expected value, at each particle number.",
        metric="Slope of log error against log N (reference -0.5), and the "
               "ratio of the measured to the tabulated error.",
        tolerance={"slope_abs": 0.05, "error_ratio": "0.7 to 1.4 with 20 seeds",
                   "basis": "statistical: the standard deviation estimated "
                            "from 20 samples has a relative uncertainty of "
                            "about 16 %."},
        sources=(("yang2019", "parametric study of particle number in a "
                              "depth-averaged random-walk model"),
                 ("nordam2023", "Eulerian and Lagrangian solutions compared, "
                                "with their error behaviour")),
        columns={"particles": "N", "rel_error_p0.01": "relative error, 1 % of the mass in the cell",
                 "rel_error_p0.05": "relative error, 5 %", "rel_error_p0.2": "relative error, 20 %"},
        table=_sampling,
    ),
    RefCase(
        id="solid-body-rotation-paths",
        title="Particle paths in solid-body rotation: exact circle, and the "
              "drift of Euler and Runge-Kutta steps",
        domain=LAGRANGIAN, status=refkit.STATUS_REFERENCE,
        statement=f"""
A particle in solid-body rotation travels a circle and returns to its start
after one period ({RH_PERIOD:g} s here). Numerical integration does not quite
close the circle: an Euler step moves the particle outward every time, a
classical Runge-Kutta step very slightly inward. Both drifts are known in
closed form, so the test identifies the order of the integrator in use and
shows whether the step is small enough.
""",
        model="""
Diffusion off; the velocity field u = -omega y, v = omega x imposed (as in
`rotating-gaussian-hill`, with the same caveat that a prescribed velocity
field is needed); one particle released 50 m from the axis; position
written each step for one revolution. On a mesh the velocity is interpolated,
which adds an error the closed forms do not include: refine the mesh until
the result stops changing before reading the integrator's drift. No deck has
been written.
""",
        formulas=(
            Formula("Exact path",
                    "x = xc + cos(omega t) (x0 - xc) - sin(omega t) (y0 - yc)\n"
                    "y = yc + sin(omega t) (x0 - xc) + cos(omega t) (y0 - yc)",
                    "solution of dx/dt = -omega (y - yc), dy/dt = omega (x - xc)."),
            Formula("Radius change per step, h = omega dt",
                    "Euler:     sqrt(1 + h^2)\n"
                    "midpoint:  sqrt(1 + h^4 / 4)\n"
                    "RK4:       sqrt(1 - h^6 / 72 + h^8 / 576)",
                    "derived here from the amplification factor of each "
                    "scheme for dz/dt = i omega z; the tests integrate the "
                    "path numerically and compare."),
        ),
        parameters={"period_s": RH_PERIOD, "start_radius_m": RH_X0},
        assumptions="Exact velocity at the particle position, equal time steps.",
        measured="Distance from the axis and angle after one revolution.",
        metric="Radius ratio and phase error against the row for the "
               "integrator and step count in use.",
        tolerance={"radius_ratio_abs": 0.001, "phase_rad": 0.001,
                   "basis": "the closed forms are exact for an exact velocity "
                            "field; the limit allows for interpolation on a "
                            "fine mesh and is a first proposal."},
        sources=(("lange2017", "radial rotation as an analytic test of "
                               "particle advection (test description from a snippet)"),),
        columns={"steps_per_revolution": "time steps in one period", "dt_s": "time step",
                 "radius_ratio_euler": "final over initial radius, Euler",
                 "radius_ratio_midpoint": "final over initial radius, midpoint (RK2)",
                 "radius_ratio_rk4": "final over initial radius, classical RK4",
                 "phase_error_euler_rad": "angle turned minus 2 pi, Euler",
                 "phase_error_midpoint_rad": "angle turned minus 2 pi, midpoint",
                 "phase_error_rk4_rad": "angle turned minus 2 pi, RK4"},
        table=_rotation,
    ),
]


def gen_refs(check: bool = False) -> list[str]:
    return refkit.gen_refs(CASES_DIR, CASES, SUITE, GENERATOR, check=check)
