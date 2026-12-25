#!/usr/bin/env python3
"""Case registry of the heat suite (reference only; no engine runs)."""
from __future__ import annotations

import math
from pathlib import Path

from suites.analytical import refkit
from suites.analytical.refkit import Formula, RefCase, Table, sig

from . import references as R

SUITE = "analytical/heat"
GENERATOR = "python -m suites.analytical.heat.suite --gen-refs"
CASES_DIR = Path(__file__).resolve().parent / "cases"
DOMAIN = "heat transport"
HOUR, DAY = 3600.0, 86400.0

#: The engine's three transport solvers, by their [OPTIONS] QUALITY_SOLVER token.
SOLVERS = ("LEGACY", "EULERIAN_ARD", "LAGRANGIAN")
SOLVER_NOTE = ("the engine's `QUALITY_SOLVER` options, all of which carry "
               "temperature (engine manual, section 9.4)")

_ENGINE = """
The target is the engine's heat transport (`HEAT_TRANSPORT`, the reserved
species `__TEMPERATURE__`) with the flux modules of the OpenSWMM Engine Water
Quality Reference Manual, Chapter 9. Every equation here was taken from that
manual, and the section is named with each formula. The manual lags the code
in places, so the engine's source must be checked against these equations
when the deck is written. No deck has been written.
"""
_NO_EVIDENCE = "a first proposal with no engine evidence."
_MANUAL_CONSTANTS = (
    "The manual uses the Bowen coefficient, the Stefan-Boltzmann constant and "
    "an absolute-temperature offset without stating them. The values here "
    f"({R.BOWEN_COEFF:g} kPa/degC, {R.STEFAN_BOLTZMANN:g} W/m2/K4, "
    f"{R.KELVIN_OFFSET:g}) were read from the engine's headers on 2026-12-22 "
    "and must be read again when the deck is written.")

_MARTIN = ("martin2018", "the engine manual's source for the latent-heat "
                         "formulation (its section 9.3.4); the book was not read")
_BENCALA = ("bencala1983", "transient storage zone beside a stream, which the "
                           "engine manual names as the lineage of its bed zone "
                           "(section 9.3.11); the paper was not read")
_RUNKEL = ("runkel1998", "transient-storage stream model, named by the engine "
                         "manual with Bencala and Walters; the report was not read")

# ── 1. pond equilibrium temperature ─────────────────────────────────────────
POND_DEPTH = 1.0
POND_SETS = {
    # name: (forcing, start temperature)
    "warm-sunny": (R.Forcing(25.0, 50.0, 2.0, 300.0, 0.0), 15.0),
    "cool-overcast": (R.Forcing(8.0, 85.0, 4.0, 150.0, 0.9), 20.0),
    "shaded-reach": (R.Forcing(18.0, 65.0, 1.0, 250.0, 0.4, albedo=0.06,
                               shade_factor=0.65, sky_view=0.35), 12.0),
}
POND_HOURS = tuple(range(0, 241, 12))
POND_DT = 450.0
POND_CONVERGENCE_STEPS = (3600.0, 1800.0, 900.0, 450.0)


def _pond() -> Table:
    rows, head = [], []
    times = [h * HOUR for h in POND_HOURS]
    for name, (f, t0) in POND_SETS.items():
        t_eq = R.equilibrium_temperature(f)
        tau = R.pond_time_constant(POND_DEPTH, f)
        series = R.pond_series(times, t0, POND_DEPTH, f, POND_DT)
        for h, temp in zip(POND_HOURS, series):
            rows.append((name, float(h), temp,
                         t_eq + (t0 - t_eq) * math.exp(-h * HOUR / tau),
                         t_eq, tau / HOUR))
        terms = R.flux_terms(t_eq, f)
        head.append(f"{name}: at equilibrium, W/m2: " + ", ".join(
            f"{k} {terms[k]:.6g}" for k in ("latent", "sensible", "back_longwave",
                                            "net_shortwave", "atmospheric_longwave",
                                            "landcover_longwave")))
        conv = R.pond_convergence(times, t0, POND_DEPTH, f, POND_CONVERGENCE_STEPS)
        head.append(f"{name}: largest change of the tabulated temperatures on "
                    "halving the step from " + ", ".join(
                        f"{dt:g} s: {c:.1e}" for dt, c in zip(POND_CONVERGENCE_STEPS, conv))
                    + " degC")
    head.append(f"t_water_c is the fourth-order Runge-Kutta march at a step of "
                f"{POND_DT:g} s: a numerical integration, not a closed form")
    return Table(("forcing", "t_h", "t_water_c", "t_linearised_c",
                  "t_equilibrium_c", "time_constant_h"), rows, tuple(head))


def _pond_parameters() -> dict:
    out = {"depth_m": POND_DEPTH}
    for name, (f, t0) in POND_SETS.items():
        key = name.replace("-", "_")
        out[f"{key}_air_temperature_c"] = f.air_temp_c
        out[f"{key}_relative_humidity_pct"] = f.rel_humidity_pct
        out[f"{key}_wind_m_per_s"] = f.wind_m_per_s
        out[f"{key}_incoming_shortwave_w_per_m2"] = f.shortwave_w_per_m2
        out[f"{key}_cloud_fraction"] = f.cloud_fraction
        out[f"{key}_start_temperature_c"] = t0
    s = POND_SETS["shaded-reach"][0]
    out.update({"shaded_reach_albedo": s.albedo, "shaded_reach_shade_factor": s.shade_factor,
                "shaded_reach_sky_view": s.sky_view,
                "water_density_kg_per_m3": R.WATER_DENSITY,
                "water_specific_heat_j_per_kg_c": R.WATER_SPECIFIC_HEAT,
                "wind_func_coeff_a": R.WIND_FUNC_COEFF_A,
                "wind_func_coeff_b": R.WIND_FUNC_COEFF_B,
                "pressure_ratio": R.PRESSURE_RATIO,
                "bowen_coefficient_kpa_per_c": R.BOWEN_COEFF,
                "stefan_boltzmann_w_per_m2_k4": R.STEFAN_BOLTZMANN,
                "kelvin_offset": R.KELVIN_OFFSET,
                "emissivity_water": s.emiss_water, "emissivity_landcover": s.emiss_landcover,
                "atm_emiss_coeff": s.atm_emiss_coeff, "atm_lw_reflection": s.atm_lw_reflection,
                "sw_atten_k": s.sw_atten_k, "sw_atten_n": s.sw_atten_n,
                "lw_cloud_k": s.lw_cloud_k})
    return out


# ── 2-3. bed zone ───────────────────────────────────────────────────────────
BED_R = 0.25                       # hydraulic radius, m
BED_TW0, BED_TB0, BED_TGR = 20.0, R.GROUND_TEMPERATURE, R.GROUND_TEMPERATURE
BED_VHYP = (0.0, 5.0e-6)
BED_HOURS = tuple(range(0, 49, 2)) + tuple(24 * d for d in range(3, 31))


def _bed_args(v_hyp: float, y_bed: float = R.BED_THICKNESS):
    c_w, c_b = R.bed_capacities(BED_R, y_bed)
    g_wb, g_bg = R.bed_conductances(y_bed, v_hyp)
    return c_w, c_b, g_wb, g_bg


def _two_body() -> Table:
    rows, head = [], []
    for v in BED_VHYP:
        args = _bed_args(v)
        slow, fast, _, _ = R.two_body_eigen(*args)
        head.append(f"v_hyp = {v:g} m/s: C_w = {args[0]:.9g}, C_b = {args[1]:.9g} J/m2/K, "
                    f"G_wb = {args[2]:.9g}, G_bg = {args[3]:.9g} W/m2/K, eigenvalues "
                    f"{fast:.9g} and {slow:.9g} 1/s (time scales {-1 / fast / HOUR:.6g} h "
                    f"and {-1 / slow / DAY:.6g} d)")
        for h in BED_HOURS:
            t_w, t_b = R.two_body(h * HOUR, BED_TW0, BED_TB0, BED_TGR, *args)
            rows.append((v, float(h), t_w, t_b, R.two_body_heat_to_ground(
                h * HOUR, BED_TW0, BED_TB0, BED_TGR, *args)))
    return Table(("v_hyp_m_per_s", "t_h", "t_water_c", "t_bed_c",
                  "heat_to_ground_j_per_m2"), rows, tuple(head))


DS_TM, DS_DT = 18.0, 4.0
DS_YBED = (0.05, 0.10, 0.20, 0.50)
DS_VHYP = (0.0, 5.0e-6, 2.0e-5)


def _bed_daily() -> Table:
    rows = []
    for y in DS_YBED:
        for v in DS_VHYP:
            _c_w, c_b, g_wb, g_bg = _bed_args(v, y)
            r = R.bed_daily_response(g_wb, g_bg, c_b)
            rows.append((y, v, g_wb, g_bg, c_b, r["amplitude_ratio"], r["lag_s"] / HOUR,
                         R.bed_daily_mean(DS_TM, BED_TGR, g_wb, g_bg),
                         r["time_constant_s"] / HOUR, r["flux_amplitude_per_degc"]))
    return Table(("bed_thickness_m", "v_hyp_m_per_s", "g_wb_w_per_m2_k", "g_bg_w_per_m2_k",
                  "c_b_j_per_m2_k", "amplitude_ratio", "lag_h", "mean_bed_temperature_c",
                  "time_constant_h", "flux_amplitude_w_per_m2_per_c"), rows,
                 (f"period {R.DAY:g} s; water mean {DS_TM:g} degC, ground {BED_TGR:g} degC",))


# ── 4. ground column ────────────────────────────────────────────────────────
GC_TM, GC_DT = 15.0, 5.0
GC_ALPHA = (3.0e-7, 6.0e-7, 1.0e-6)
GC_DEPTHS = (0.0, 0.05, 0.10, 0.20, 0.30, 0.50, 0.75, 1.00)
GC_HOURS = (0.0, 6.0, 12.0, 18.0)


def _ground() -> Table:
    rows = []
    for a in GC_ALPHA:
        for z in GC_DEPTHS:
            rows.append((a, z, R.damping_depth(a), R.ground_amplitude_ratio(z, a),
                         R.ground_lag(z, a) / HOUR)
                        + tuple(R.ground_wave(z, h * HOUR, GC_TM, GC_DT, a) for h in GC_HOURS))
    return Table(("diffusivity_m2_per_s", "z_m", "damping_depth_m", "amplitude_ratio",
                  "lag_h") + tuple(f"t_{int(h):02d}h_c" for h in GC_HOURS), rows,
                 (f"surface temperature {GC_TM:g} + {GC_DT:g} sin(2 pi t / {R.DAY:g} s) degC; "
                  "the t_..h columns are the periodic state at that time of day",))


_BED_CONSTANTS = {
    "bed_thermal_diffusivity_m2_per_s": R.BED_THERMAL_DIFFUSIVITY,
    "ground_depth_m": R.GROUND_DEPTH, "ground_temperature_c": BED_TGR,
    "sediment_density_kg_per_m3": R.SEDIMENT_DENSITY,
    "sediment_specific_heat_j_per_kg_k": R.SEDIMENT_SPECIFIC_HEAT,
    "water_density_kg_per_m3": R.WATER_DENSITY,
    "water_specific_heat_j_per_kg_c": R.WATER_SPECIFIC_HEAT,
}
_BED_FORMULA = Formula(
    "Conductances and capacities per unit contact area",
    "G_cond = alpha rho_s c_s / Y_bed      G_adv = rho_w c_p v_hyp\n"
    "G_wb   = G_cond + G_adv               G_bg  = alpha rho_s c_s / Y_gr\n"
    "C_w    = rho_w c_p V_w / A_bed = rho_w c_p R      C_b = rho_s c_s Y_bed",
    "engine manual, section 9.3.11, divided by the contact area A_bed. The "
    "manual takes A_bed as wetted perimeter times length, so V_w / A_bed is "
    "the hydraulic radius R; that step is derived here.")

#: First run on an engine; the suite's ENGINE_RUN_REPORT.md has the results.
ENGINE_RUN = "2026-12-22 (openswmm.engine 6.0.0-alpha.4, the build of 2026-12-21)"

CASES: list[RefCase] = [
    RefCase(
        id="pond-equilibrium-temperature",
        title="Still water body under constant weather: equilibrium "
              "temperature and the approach to it",
        domain=DOMAIN, status=refkit.STATUS_REFERENCE,
        statement=f"""
A completely mixed water body {POND_DEPTH:g} m deep, with no inflow or
outflow, exchanges heat with the atmosphere under constant air temperature,
humidity, wind, incoming shortwave and cloud. It settles at the temperature
where the net surface flux is zero. The case tests the six terms of the
surface energy balance together, and how the flux is applied to a volume of
water.

Three forcing sets are tabulated: a warm sunny one, a cool overcast one, and
a shaded reach with partial cloud (the shade, sky view and albedo of the
manual's worked configuration, section 9.3.13) so that the land-cover and
reflection terms are not zero.

There are two references. **A, exact:** the equilibrium temperature, the
root of the manual's net flux. **B, numerical:** the temperature in time from
a start temperature, obtained by integrating the manual's equation with a
fourth-order method. B is a numerical integration of the documented
equations, not a closed form; the table header shows how little it changes
when the step is halved, and the tests check it against an independent
quadrature.
""",
        model=_ENGINE + f"""
A storage node with vertical sides holding {POND_DEPTH:g} m of water (so that
surface area over volume is 1 / depth), no inflow, no outflow and no
evaporation loss of volume; `SURFACE_EXCHANGE ON` and `RADIATIVE_EXCHANGE
ON`; constant `[TEMPERATURE]`, `[WINDSPEED]` and humidity; `SHORTWAVE GLOBAL`
as a constant; `[CLOUD_COVER] FRACTION`; start temperature from
`[HEAT_SOURCES] INITIAL_STATE`. {_MANUAL_CONSTANTS}
""",
        formulas=(
            Formula("Net surface flux, positive out of the water",
                    "J_net = J_e + J_h + J_br - J_sn - J_an - J_lc\n"
                    "e_s(T) = 0.61275 exp(17.27 T / (237.3 + T)) kPa,   e_a = RH / 100 e_s(T_a)\n"
                    "J_e  = rho_w L_v(T_w) (a + b w) (e_s(T_w) - e_a),   "
                    "L_v = 1000 (2499 - 2.36 T) J/kg\n"
                    "J_h  = B_r J_e,   B_r = gamma (P ratio) (T_w - T_a) / (e_s(T_w) - e_a)\n"
                    "J_br = eps_w sigma (T_w + 273.15)^4\n"
                    "J_sn = (1 - R_s) J_in max(0, 1 - k C^n) max(0, 1 - f_s)\n"
                    "J_an = sigma (T_a + 273.15)^4 (A_a + 0.0027 sqrt(1000 e_a)) "
                    "(1 + k_lw C^2) (1 - R_L) f_sky\n"
                    "J_lc = eps_lc sigma (1 - f_sky) (T_a + 273.15)^4",
                    "engine manual, sections 9.3.3 (the sum), 9.3.4 (latent), "
                    "9.3.5 (sensible), 9.3.6 (radiative terms) and 9.3.8 "
                    "(cloud), with the constants of 9.3.2a and the defaults "
                    "of 9.3.12. The manual gives Martin and McCutcheon "
                    "(1999) as the source of the latent formulation; that "
                    "book was not read. gamma, sigma and the 273.15 offset "
                    "are not in the manual (see the engine model)."),
            Formula("Reference A: equilibrium temperature",
                    "J_net(T_eq) = 0",
                    "derived here from the manual's flux, by bisection to the "
                    "spacing of double precision. J_net rises with T_w over "
                    "-40 to 90 degC for the three sets (checked in the "
                    "tests), so the root is unique."),
            Formula("Reference B: approach, and the linearised time constant",
                    "rho_w c_p d dT/dt = -J_net(T)\n"
                    "tau = rho_w c_p d / J'(T_eq),   "
                    "T_lin(t) = T_eq + (T_0 - T_eq) exp(-t / tau)",
                    "the equation is the explicit form of engine manual "
                    "section 9.3.9 with area over volume equal to 1 / d. Its "
                    "solution is NOT a closed form: `t_water_c` is a "
                    "classical fourth-order Runge-Kutta integration done "
                    "here, converged as the table header shows and checked "
                    "in the tests against t = rho c d integral dT / J_net. "
                    "tau and T_lin are the linearisation about equilibrium, "
                    "derived here; T_lin is given to show how far the true "
                    "approach departs from an exponential."),
        ),
        parameters=_pond_parameters(),
        assumptions="""
Complete mixing, constant depth and constant weather (no day and night). The
equilibrium is where a pond would settle if the weather never changed; it is
a test of the balance, not a forecast. The engine applies the flux with a
linearised semi-implicit step (manual section 9.3.9), whose fixed point is
this same root at any step length, so reference A does not depend on the
routing step, while reference B is approached as the step shortens. Where
the vapour-pressure deficit is exactly zero the manual sets the Bowen ratio
to zero; the reference uses the continuous product, which differs only at
that single temperature.
""",
        measured="Water temperature every 12 hours for 10 days from the start "
                 "temperature, and its final value after at least ten time "
                 "constants.",
        metric="Absolute error of the final temperature against "
               "`t_equilibrium_c`; maximum absolute error of the series "
               "against `t_water_c`; relative error of the e-folding time "
               "fitted to the last third of the approach against "
               "`time_constant_h`.",
        tolerance={"equilibrium_abs_c": 0.02, "series_abs_c": 0.05,
                   "time_constant_frac": 0.02,
                   "basis": _NO_EVIDENCE + " The equilibrium limit allows "
                            "for the slope probe and output rounding; the "
                            "series limit assumes a routing step below a "
                            "hundredth of the time constant."},
        sources=(_MARTIN,),
        columns={"forcing": "forcing set", "t_h": "time since the start",
                 "t_water_c": "water temperature (Runge-Kutta integration)",
                 "t_linearised_c": "exponential approach with the linearised time constant",
                 "t_equilibrium_c": "equilibrium temperature of the set (exact root)",
                 "time_constant_h": "linearised time constant of the set"},
        table=_pond, solvers=SOLVERS, solver_note=SOLVER_NOTE,
        engine_run=ENGINE_RUN,
    ),
    RefCase(
        id="bed-two-body-relaxation",
        title="Water body and bed zone relaxing to the deep-ground "
              "temperature (exact two-body solution)",
        domain=DOMAIN, status=refkit.STATUS_REFERENCE,
        statement=f"""
Still water at {BED_TW0:g} degC lies over a bed zone at {BED_TB0:g} degC,
which conducts to deep ground held at {BED_TGR:g} degC. The surface flux is
switched off. The water warms the bed quickly, and the pair then drains
slowly to the ground. The two temperatures are the solution of a 2x2 linear
system, known exactly. The case tests the bed zone's three conductances, its
two heat capacities and the simultaneous two-body step, with and without
hyporheic exchange.
""",
        model=_ENGINE + f"""
One conduit holding still water with hydraulic radius {BED_R:g} m (for
example a rectangular channel 1 m wide holding 0.5 m of water between two
nodes at the same level), no inflow; `SEDIMENT_EXCHANGE ON` with the default
bed properties; `SURFACE_EXCHANGE` and `RADIATIVE_EXCHANGE` off;
`HYPORHEIC_VELOCITY` 0 and 5e-6 m/s; water start temperature from
`[HEAT_SOURCES] INITIAL_STATE`, bed start temperature at its default (the
ground temperature). Whether the bed temperature is written to the results
or must be read through the API has not been established.
""",
        formulas=(
            _BED_FORMULA,
            Formula("The pair, with the surface flux off",
                    "C_w dT_w/dt = G_wb (T_b - T_w)\n"
                    "C_b dT_b/dt = G_wb (T_w - T_b) + G_bg (T_gr - T_b)",
                    "engine manual, section 9.3.11, with J = 0."),
            Formula("Exact solution",
                    "theta = (T_w - T_gr, T_b - T_gr),   d theta/dt = A theta\n"
                    "A = [[-G_wb / C_w, G_wb / C_w], [G_wb / C_b, -(G_wb + G_bg) / C_b]]\n"
                    "l1, l2 = (tr +- sqrt(tr^2 - 4 det)) / 2,   "
                    "tr = -(G_wb / C_w + (G_wb + G_bg) / C_b),   det = G_wb G_bg / (C_w C_b)\n"
                    "eigenvectors (G_wb / C_w, l + G_wb / C_w)\n"
                    "theta(t) = [(A - l2 I) exp(l1 t) - (A - l1 I) exp(l2 t)] theta(0) / (l1 - l2)",
                    "derived here: the matrix exponential of a 2x2 matrix "
                    "with distinct real eigenvalues. The manual states that "
                    "the engine advances the pair by this exponential; the "
                    "expression itself is not in the manual."),
            Formula("Conserved energy",
                    "C_w (T_w0 - T_w) + C_b (T_b0 - T_b) = E_gr(t)\n"
                    "E_gr(t) = G_bg integral 0..t of (T_b - T_gr) ds",
                    "the identity is engine manual section 9.3.11 (the sum "
                    "of the two equations) integrated in time; the closed "
                    "form of E_gr was derived here by integrating the "
                    "solution, and the tests check both sides."),
        ),
        parameters={"hydraulic_radius_m": BED_R, "bed_thickness_m": R.BED_THICKNESS,
                    "hyporheic_velocities_m_per_s": "0, 5e-06",
                    "water_start_temperature_c": BED_TW0,
                    "bed_start_temperature_c": BED_TB0, **_BED_CONSTANTS},
        assumptions="""
Constant water volume and wetted perimeter, uniform temperature in each
body, constant deep-ground temperature, no surface flux. With these the
engine's step is the same matrix exponential, so the comparison should not
depend on the routing step.
""",
        measured="Water and bed temperature at the tabulated times over 30 "
                 "days, and the heat lost by the pair.",
        metric="Maximum absolute error of each temperature; closure of the "
               "energy identity as a fraction of the initial excess heat "
               "C_w (T_w0 - T_gr).",
        tolerance={"temperature_abs_c": 0.02, "energy_closure_frac": 1.0e-4,
                   "basis": _NO_EVIDENCE + " The documented step is exact "
                            "for this problem, so the limits allow for the "
                            "conduit's geometry and output rounding only."},
        sources=(_BENCALA, _RUNKEL),
        columns={"v_hyp_m_per_s": "hyporheic exchange velocity",
                 "t_h": "time", "t_water_c": "water temperature",
                 "t_bed_c": "bed temperature",
                 "heat_to_ground_j_per_m2": "heat passed to the deep ground "
                                            "per unit contact area"},
        table=_two_body, solvers=SOLVERS, solver_note=SOLVER_NOTE,
        engine_run=ENGINE_RUN,
    ),
    RefCase(
        id="bed-daily-signal",
        title="Bed zone under a daily water-temperature cycle: amplitude "
              "ratio and phase lag",
        domain=DOMAIN, status=refkit.STATUS_REFERENCE,
        statement=f"""
The water over a bed zone warms and cools sinusoidally once a day. The bed
follows with a smaller swing and a delay, both fixed by its heat capacity
and its conductances to the water and to the deep ground. The case tests the
bed's response in time, across four bed thicknesses and three hyporheic
velocities; thickness acts on the conductance and on the capacity in
opposite directions, so the table separates the two.
""",
        model=_ENGINE + """
A conduit in steady flow with `SEDIMENT_EXCHANGE ON`, surface and radiative
exchange off, and a water temperature that varies sinusoidally with a period
of one day. Manual section 9.3.12 says `[HEAT_SOURCES]` refuses a time
series, so how the water is made to vary is open: two inflows of constant,
different temperature whose flows vary in opposition, or the runtime API.
The reference is the response of the bed to the water above it, so compare
the simulated bed temperature with the simulated water temperature of the
same conduit; the bed then need not leave the water undisturbed. Run several
bed time constants (tabulated) before measuring.
""",
        formulas=(
            _BED_FORMULA,
            Formula("Bed equation",
                    "C_b dT_b/dt = G_wb (T_w - T_b) + G_bg (T_gr - T_b),   "
                    "T_w = T_m + dT sin(omega t)",
                    "engine manual, section 9.3.11, with the water "
                    "temperature prescribed."),
            Formula("Periodic response",
                    "T_b = T_bm + a sin(omega t - phi)\n"
                    "a / dT = G_wb / sqrt((G_wb + G_bg)^2 + (omega C_b)^2)\n"
                    "phi = atan(omega C_b / (G_wb + G_bg)),   lag = phi / omega\n"
                    "T_bm = (G_wb T_m + G_bg T_gr) / (G_wb + G_bg)",
                    "derived here by substituting a sin(omega t - phi) into "
                    "the bed equation and matching the sine and cosine "
                    "parts. The tests integrate the equation numerically and "
                    "recover the amplitude and lag."),
            Formula("Start-up, and the heat flux from water to bed",
                    "T_b(t) = T_bm + a sin(omega t - phi) + (T_b0 - T_bm + a sin(phi)) "
                    "exp(-(G_wb + G_bg) t / C_b)\n"
                    "flux amplitude / dT = G_wb sqrt(G_bg^2 + (omega C_b)^2) / "
                    "sqrt((G_wb + G_bg)^2 + (omega C_b)^2)",
                    "derived here: the homogeneous solution added to the "
                    "periodic one, and the amplitude of G_wb (T_w - T_b)."),
        ),
        parameters={"period_s": R.DAY, "water_mean_temperature_c": DS_TM,
                    "water_amplitude_c": DS_DT, "bed_thicknesses_m": "0.05, 0.1, 0.2, 0.5",
                    "hyporheic_velocities_m_per_s": "0, 5e-06, 2e-05", **_BED_CONSTANTS},
        assumptions="""
One well-mixed bed body (what `LEGACY` and `LAGRANGIAN` hold per conduit,
and `EULERIAN_ARD` per cell), constant conductances and a purely sinusoidal
water temperature. A real bed thicker than the damping depth of a daily wave
(about 0.17 m at the default diffusivity) is not well mixed; the reference
is for the engine's lumped bed, not for a thick sediment column, which
`ground-column-daily-signal` describes.
""",
        measured="Amplitude and phase of the bed temperature and of the "
                 "water temperature above it, from a sine fit over whole "
                 "days after start-up; the mean bed temperature.",
        metric="Relative error of the amplitude ratio; absolute error of the "
               "lag; absolute error of the mean bed temperature.",
        tolerance={"amplitude_ratio_frac": 0.02, "lag_h": 0.1,
                   "mean_temperature_abs_c": 0.05,
                   "basis": _NO_EVIDENCE + " The lag limit is six minutes, "
                            "which needs a reporting step no longer than that."},
        sources=(_BENCALA, _RUNKEL),
        columns={"bed_thickness_m": "bed layer thickness",
                 "v_hyp_m_per_s": "hyporheic exchange velocity",
                 "g_wb_w_per_m2_k": "water-bed conductance per unit contact area",
                 "g_bg_w_per_m2_k": "bed-ground conductance per unit contact area",
                 "c_b_j_per_m2_k": "bed heat capacity per unit contact area",
                 "amplitude_ratio": "bed amplitude over water amplitude",
                 "lag_h": "delay of the bed cycle behind the water cycle",
                 "mean_bed_temperature_c": "mean bed temperature",
                 "time_constant_h": "bed start-up time constant C_b / (G_wb + G_bg)",
                 "flux_amplitude_w_per_m2_per_c": "amplitude of the water-to-bed heat "
                                                  "flux per degree of water amplitude"},
        table=_bed_daily, solvers=SOLVERS, solver_note=SOLVER_NOTE,
        engine_run=ENGINE_RUN,
    ),
    RefCase(
        id="ground-column-daily-signal",
        title="Daily surface-temperature wave conducted into deep ground "
              "(damped travelling wave)",
        domain=DOMAIN, status=refkit.STATUS_REFERENCE,
        statement=f"""
The surface of a deep, uniform ground column follows a daily sinusoid,
{GC_TM:g} +- {GC_DT:g} degC. Conduction carries the cycle downward as a wave
whose amplitude falls by a factor e, and whose phase slips by one radian,
for every damping depth d = sqrt(2 alpha / omega). The case tests vertical
conduction and heat storage in the ground on a fixed grid of layers:
amplitude and timing at depth are a direct measure of the diffusivity the
model realises and of its numerical damping.

**The engine capability this targets is experimental.** The porous ground
heat model of the 2D mesh aquifer is described only in a design note
(`docs/design/mesh-thermal-model.md` in the engine repository), which labels
it experimental; it is not in the reference manual.
""",
        model="""
The target is the engine's porous ground heat on the 2D mesh aquifer
(`[GW_TRANSPORT_OPTIONS] THERMAL_MODEL POROUS_EQUILIBRIUM` with `CONDUCTION
YES`), which the design note labels experimental. A flat mesh over an
aquifer with no water movement (no recharge, no lateral gradient), uniform
and constant moisture, fixed thermal layers fine against the damping depth
and reaching at least 1 m (five damping depths at the largest diffusivity
tabulated; the wave is then below 0.3 % of its surface amplitude), and a
prescribed surface-temperature series as the top boundary. The diffusivity
is the effective conductivity over the effective volumetric heat capacity
that the engine forms from grains and water; the design note describes the
mixing rules in words only, so the effective diffusivity must be worked out
from the engine's source when the deck is written, and the table entered at
that value. No deck has been written, and the boundary and layer features
named here have not been checked against the engine's input sections.
""",
        formulas=(
            Formula("Temperature",
                    "T(z, t) = T_m + dT exp(-z / d) sin(omega t - z / d),   "
                    "d = sqrt(2 alpha / omega)",
                    "the periodic solution of dT/dt = alpha d2T/dz2 on a "
                    "half space with a sinusoidal surface temperature. It is "
                    "the classical result usually cited from Carslaw and "
                    "Jaeger, Conduction of Heat in Solids (record not "
                    "confirmed). Stallman (1965) treats the same boundary "
                    "condition with vertical water flow added; that paper "
                    "was not read, so no formula is taken from it. The tests "
                    "check the expression against the equation and its "
                    "boundary values."),
            Formula("Amplitude and lag at depth",
                    "amplitude ratio = exp(-z / d),   lag = z / (d omega)",
                    "read off the solution above."),
            Formula("Surface heat flux",
                    "q(0, t) = sqrt(2) k dT / d sin(omega t + pi / 4)",
                    "derived here as -k dT/dz at z = 0: the flux leads the "
                    "surface temperature by an eighth of a period (3 h)."),
        ),
        parameters={"period_s": R.DAY, "surface_mean_temperature_c": GC_TM,
                    "surface_amplitude_c": GC_DT,
                    "diffusivities_m2_per_s": "3e-07, 6e-07, 1e-06",
                    **{f"damping_depth_m_alpha_{a:g}": sig(R.damping_depth(a))
                       for a in GC_ALPHA}},
        assumptions="""
Uniform, constant thermal properties; conduction only (no water movement, no
phase change); a column deep enough that its lower boundary does not matter;
the periodic state, after the start-up transient has decayed (several days
for a 1 m column). The surface is a prescribed temperature, not a flux or an
air temperature across a resistance.
""",
        measured="Temperature in each thermal layer over whole days after "
                 "start-up: amplitude and phase by a sine fit at each depth.",
        metric="Relative error of the amplitude ratio and absolute error of "
               "the lag at each depth with amplitude ratio above 0.05; the "
               "damping depth fitted to the logarithm of amplitude against "
               "depth.",
        tolerance={"amplitude_ratio_frac": 0.05, "lag_h": 0.25,
                   "damping_depth_frac": 0.03,
                   "basis": _NO_EVIDENCE + " A backward-Euler conduction "
                            "step, which the design note describes for some "
                            "configurations, damps the wave further at long "
                            "steps; the limits assume layers and steps fine "
                            "enough that this is small."},
        sources=(("stallman1965", "the same sinusoidal surface boundary with "
                                  "vertical water flow; background, not the "
                                  "source of the formula"),),
        columns={"diffusivity_m2_per_s": "thermal diffusivity of the ground",
                 "z_m": "depth below the surface",
                 "damping_depth_m": "damping depth d",
                 "amplitude_ratio": "amplitude at depth over surface amplitude",
                 "lag_h": "delay behind the surface",
                 "t_00h_c": "temperature when the surface passes its mean, rising",
                 "t_06h_c": "temperature a quarter period later (surface maximum)",
                 "t_12h_c": "temperature half a period later",
                 "t_18h_c": "temperature three quarters of a period later (surface minimum)"},
        table=_ground,
        engine_run=ENGINE_RUN,
    ),
    RefCase(
        id="stream-temperature-dataset",
        title="Stream or channel temperature against an open monitoring "
              "dataset (none selected yet)",
        domain=DOMAIN, status=refkit.STATUS_PLANNED, reference_class="observed",
        statement="""
A measured record of water temperature along a stream, channel or sewer
reach, with the meteorology and flow needed to drive the heat model, would
test the surface energy balance, the bed zone and transport together under
real, varying weather, which no analytic case here does.

**No open dataset has been selected.** A search on 22 December 2026 found two
candidates; neither was downloaded, and nothing in this folder was read from
one.

1. The Urban Water Observatory dataset of Fehraltorf, Switzerland (Blumensaat
   et al., 2026). As its abstract describes it (the article was not read in
   full): 40 temperature sensors in wastewater and in the sewer
   atmosphere, with rainfall, other meteorology, flow and level, at 1 to 5
   minutes over 2019 to 2021, and a SWMM model of the network in the same
   package. It is the closer fit, because it is a drainage network with a
   model. It records wastewater in sewers, so the surface energy balance
   would be exercised only through the in-sewer air; whether shortwave
   radiation and humidity are among its meteorological variables was not
   checked.
2. Data releases of the U.S. Geological Survey for streams in the developed
   Piedmont of Maryland, Virginia and Washington, DC: stage, water temperature
   and air temperature at 15 minutes. These are streams, not drainage
   networks; no discharge, humidity, wind or radiation was seen in the
   description, and the record was not confirmed.

No open dataset made for the heating of stormwater runoff was found.
""",
        model=_ENGINE + """
To be set up from the dataset's own documentation once one is chosen: reach
geometry, flow, shading, bed properties and the meteorological record.
Parameters that were not measured must be listed as calibrated, and
calibration and validation periods kept apart.
""",
        measured="Water temperature at the monitored stations through the "
                 "record: daily mean, daily range and timing of the daily "
                 "maximum.",
        metric="Observed fit, reported and not gated: root-mean-square error "
               "and bias of temperature, and the error of the daily range "
               "and of the time of the daily maximum, with the split between "
               "calibration and validation stated.",
        tolerance={"gate": "report",
                   "basis": "a monitoring dataset supports validation, not "
                            "verification; no limit is proposed before a "
                            "dataset is chosen and a first comparison made."},
        sources=(("blumensaat2026", "candidate dataset 1: its description; "
                                    "not yet selected, no data read"),
                 ("blumensaat2026data", "candidate dataset 1: the data "
                                        "record; not downloaded"),
                 ("martin2018", "the engine manual's source for the surface "
                                "heat-exchange formulation the comparison "
                                "would exercise; not a data source"),
                 ("bencala1983", "lineage of the bed zone the comparison "
                                 "would exercise; not a data source")),
        solvers=SOLVERS, solver_note=SOLVER_NOTE,
        planned={
            "dataset": "none selected yet; two candidates are named in the "
                       "problem statement (the Fehraltorf Urban Water "
                       "Observatory dataset and U.S. Geological Survey "
                       "stream-temperature releases)",
            "dataset_doi": "none: no dataset has been selected",
            "licence": "not applicable until a dataset is selected",
            "data": "none; no file from any dataset is stored in this repository",
            "needs": "an open dataset with water temperature at two or more "
                     "stations, flow, air temperature, humidity, wind and "
                     "shortwave radiation, under a licence that allows "
                     "redistribution of derived comparisons",
        },
    ),
]


def gen_refs(check: bool = False) -> list[str]:
    return refkit.gen_refs(CASES_DIR, CASES, SUITE, GENERATOR, check=check)
