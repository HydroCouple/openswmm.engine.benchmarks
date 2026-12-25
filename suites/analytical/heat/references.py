#!/usr/bin/env python3
"""References for heat transport (SI, temperatures in degrees C; no engine).

    surface energy balance of a still water body: equilibrium temperature,
        approach to it, linearised time constant
    water body and bed zone as two coupled bodies: exact relaxation
    bed zone under a sinusoidal water temperature: amplitude ratio and lag
    conduction of a sinusoidal surface temperature into deep ground

The first two groups take their equations from the OpenSWMM Engine Water
Quality Reference Manual, Chapter 9 (sections are named per function). The
manual is the specification here; the engine's source was not used to write
any formula, and must be read when a deck is written. Two constants and one
offset that the manual uses but does not state were read from the engine's
headers on 2026-12-22 and are marked below.

Standard library and numpy only. "Derived here" means the expression was
obtained in this repository and is checked in ``tests/test_ref_heat.py``
against the governing equation, a conservation statement or an independent
evaluation.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

# ── constants ───────────────────────────────────────────────────────────────
# Manual section 9.3.2a (defaults of the [OPTIONS] keys).
WATER_DENSITY = 1000.0             # kg/m3
WATER_SPECIFIC_HEAT = 4184.0       # J/kg/degC
WIND_FUNC_COEFF_A = 1.505e-8       # m/s/kPa
WIND_FUNC_COEFF_B = 1.6e-8         # 1/kPa
PRESSURE_RATIO = 1.0

# Not stated in the manual. Read from the engine headers
# HeatFluxModules/SurfaceExchange.hpp (kBowenCoeff) and
# HeatFluxModules/RadiativeExchange.hpp (kStefanBoltzmann) and from
# RadiativeExchange.cpp (the 273.15 offset) on 2026-12-22.
BOWEN_COEFF = 0.061                # kPa/degC
STEFAN_BOLTZMANN = 5.67e-8         # W/m2/K4
KELVIN_OFFSET = 273.15

# Manual section 9.3.11 (defaults of [SEDIMENT_EXCHANGE]).
BED_THERMAL_DIFFUSIVITY = 1.0e-6   # m2/s
BED_THICKNESS = 0.20               # m
GROUND_DEPTH = 2.0                 # m
GROUND_TEMPERATURE = 12.0          # degC
SEDIMENT_DENSITY = 1670.0          # kg/m3
SEDIMENT_SPECIFIC_HEAT = 1807.0    # J/kg/K

DAY = 86400.0
OMEGA_DAY = 2.0 * math.pi / DAY    # rad/s


@dataclass(frozen=True)
class Forcing:
    """Constant meteorology and the radiative settings of one water surface.

    The first five fields are the forcing of manual section 9.3.2; the rest
    are the [RADIATIVE_FLUXES] and [CLOUD_COVER] keys at the defaults of
    section 9.3.12.
    """
    air_temp_c: float
    rel_humidity_pct: float
    wind_m_per_s: float
    shortwave_w_per_m2: float          # incoming, before cloud, albedo and shade
    cloud_fraction: float = 0.0
    albedo: float = 0.0
    shade_factor: float = 0.0
    sky_view: float = 1.0
    emiss_water: float = 0.97
    emiss_landcover: float = 0.97
    atm_emiss_coeff: float = 0.5
    atm_lw_reflection: float = 0.03
    sw_atten_k: float = 0.75
    sw_atten_n: float = 3.4
    lw_cloud_k: float = 0.17


# ── surface energy balance (manual 9.3.3 to 9.3.8) ──────────────────────────
def saturation_vapour_pressure(t_c: float) -> float:
    """e_s(T) = 0.61275 exp(17.27 T / (237.3 + T)) in kPa. Manual 9.3.4."""
    return 0.61275 * math.exp(17.27 * t_c / (237.3 + t_c))


def latent_heat(t_c: float) -> float:
    """L_v(T) = 1000 (2499 - 2.36 T) in J/kg. Manual 9.3.4."""
    return 1000.0 * (2499.0 - 2.36 * t_c)


def flux_terms(t_w: float, f: Forcing) -> dict:
    """The six terms of the net surface flux and their sum, W/m2.

    Positive is heat leaving the water (manual 9.3.3):

        J_net = J_e + J_h + J_br - J_sn - J_an - J_lc

    latent (9.3.4)     J_e  = rho_w L_v(T_w) (a + b w) (e_s(T_w) - e_a),
                       e_a  = RH / 100 e_s(T_a)
    sensible (9.3.5)   J_h  = B_r J_e,  B_r = gamma (P ratio) (T_w - T_a) / (e_w - e_a)
    back longwave      J_br = eps_w sigma (T_w + 273.15)^4                    (9.3.6)
    net shortwave      J_sn = (1 - R_s) J_in max(0, 1 - f_s),
                       J_in <- J_in max(0, 1 - k C^n)                  (9.3.6, 9.3.8)
    atmospheric        J_an = sigma (T_a + 273.15)^4 eps_a (1 - R_L) f_sky,
                       eps_a = (A_a + 0.0027 sqrt(1000 e_a)) (1 + k_lw C^2)   (9.3.6, 9.3.8)
    land cover         J_lc = eps_lc sigma (1 - f_sky) (T_a + 273.15)^4       (9.3.6)

    The sensible term is evaluated as the product gamma P rho_w L_v f(w)
    (T_w - T_a), which is B_r J_e with the vapour-pressure deficit cancelled.
    The manual instead sets B_r to zero where the deficit is below 1e-12 kPa;
    the two differ only at that single temperature.
    """
    wind = max(f.wind_m_per_s, 0.0)
    e_a = f.rel_humidity_pct / 100.0 * saturation_vapour_pressure(f.air_temp_c)
    e_w = saturation_vapour_pressure(t_w)
    transfer = WATER_DENSITY * latent_heat(t_w) * (WIND_FUNC_COEFF_A + WIND_FUNC_COEFF_B * wind)
    j_e = transfer * (e_w - e_a)
    j_h = BOWEN_COEFF * PRESSURE_RATIO * transfer * (t_w - f.air_temp_c)
    j_br = f.emiss_water * STEFAN_BOLTZMANN * (t_w + KELVIN_OFFSET) ** 4
    cloud = max(f.cloud_fraction, 0.0)
    j_in = f.shortwave_w_per_m2 * max(0.0, 1.0 - f.sw_atten_k * cloud ** f.sw_atten_n)
    j_sn = (1.0 - f.albedo) * j_in * max(0.0, 1.0 - f.shade_factor)
    eps_a = ((f.atm_emiss_coeff + 0.0027 * math.sqrt(1000.0 * e_a))
             * (1.0 + f.lw_cloud_k * cloud * cloud))
    air4 = STEFAN_BOLTZMANN * (f.air_temp_c + KELVIN_OFFSET) ** 4
    j_an = air4 * eps_a * (1.0 - f.atm_lw_reflection) * f.sky_view
    j_lc = f.emiss_landcover * (1.0 - f.sky_view) * air4
    return {"latent": j_e, "sensible": j_h, "back_longwave": j_br,
            "net_shortwave": j_sn, "atmospheric_longwave": j_an,
            "landcover_longwave": j_lc,
            "net": j_e + j_h + j_br - j_sn - j_an - j_lc}


def net_flux(t_w: float, f: Forcing) -> float:
    """J_net(T_w), W/m2, positive out of the water."""
    return flux_terms(t_w, f)["net"]


def equilibrium_temperature(f: Forcing, lo: float = -40.0, hi: float = 90.0) -> float:
    """The water temperature at which J_net = 0, by bisection.

    J_net increases with T_w over the bracket (the tests check it), so the
    root is unique. 200 halvings of a 130 degC bracket reach the spacing of
    doubles. Derived here from the manual's flux; the manual defines an
    equilibrium temperature only as the target of one linearised step
    (section 9.3.9), which coincides with this root when the step starts at it.
    """
    f_lo, f_hi = net_flux(lo, f), net_flux(hi, f)
    if not f_lo < 0.0 < f_hi:
        raise ValueError("equilibrium temperature is not bracketed")
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if net_flux(mid, f) < 0.0:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def flux_slope(t_w: float, f: Forcing, h: float = 1.0e-4) -> float:
    """dJ_net/dT_w by a central difference, W/m2/degC."""
    return (net_flux(t_w + h, f) - net_flux(t_w - h, f)) / (2.0 * h)


def pond_time_constant(depth: float, f: Forcing) -> float:
    """rho_w c_p d / J'(T_eq), seconds: the e-folding time close to equilibrium.

    Derived here by linearising rho_w c_p d dT/dt = -J_net(T) about T_eq. It
    is 1 / k of manual section 9.3.9 with A / V = 1 / d and the slope taken at
    equilibrium.
    """
    return WATER_DENSITY * WATER_SPECIFIC_HEAT * depth / flux_slope(
        equilibrium_temperature(f), f)


def pond_rate(t_w: float, depth: float, f: Forcing) -> float:
    """dT/dt = -J_net(T) / (rho_w c_p d), degC/s (manual 9.3.9 with A / V = 1 / d)."""
    return -net_flux(t_w, f) / (WATER_DENSITY * WATER_SPECIFIC_HEAT * depth)


def pond_series(times, t0: float, depth: float, f: Forcing, dt: float) -> list[float]:
    """T at each of ``times`` (multiples of dt), by classical Runge-Kutta.

    A NUMERICAL integration of the documented equation, not a closed form:
    fourth-order, fixed step ``dt``. Its convergence is shown by halving the
    step (``pond_convergence``) and it is checked in the tests against an
    independent quadrature of dt = -rho c d dT / J_net(T).
    """
    out, t, temp = [], 0.0, t0
    for target in times:
        n = int(round((target - t) / dt))
        if n < 0 or abs(t + n * dt - target) > 1e-9 * max(1.0, target):
            raise ValueError("times must be increasing multiples of dt")
        for _ in range(n):
            k1 = pond_rate(temp, depth, f)
            k2 = pond_rate(temp + 0.5 * dt * k1, depth, f)
            k3 = pond_rate(temp + 0.5 * dt * k2, depth, f)
            k4 = pond_rate(temp + dt * k3, depth, f)
            temp += dt / 6.0 * (k1 + 2.0 * k2 + 2.0 * k3 + k4)
        t = target
        out.append(temp)
    return out


def pond_convergence(times, t0: float, depth: float, f: Forcing, steps) -> list[float]:
    """Largest |T(dt) - T(dt / 2)| over ``times`` for each dt in ``steps``."""
    out = []
    for dt in steps:
        a = pond_series(times, t0, depth, f, dt)
        b = pond_series(times, t0, depth, f, 0.5 * dt)
        out.append(max(abs(x - y) for x, y in zip(a, b)))
    return out


_GL_X, _GL_W = np.polynomial.legendre.leggauss(48)


def pond_time_to_reach(target: float, t0: float, depth: float, f: Forcing,
                       panels: int = 64) -> float:
    """Time for the pond to go from t0 to ``target``, by quadrature.

        t = rho_w c_p d * integral from target to t0 of dT / J_net(T)

    Derived here by separating variables (the equation is autonomous). It is
    independent of the Runge-Kutta march and is what the tests compare that
    march with. ``target`` must lie between t0 and the equilibrium.
    """
    edges = np.linspace(target, t0, panels + 1)
    total = 0.0
    for a, b in zip(edges[:-1], edges[1:]):
        x = 0.5 * (b - a) * _GL_X + 0.5 * (a + b)
        total += 0.5 * (b - a) * float(np.sum(_GL_W / np.array(
            [net_flux(float(v), f) for v in x])))
    return WATER_DENSITY * WATER_SPECIFIC_HEAT * depth * total


# ── bed zone (manual 9.3.11) ────────────────────────────────────────────────
def bed_conductances(y_bed: float = BED_THICKNESS, v_hyp: float = 0.0,
                     alpha: float = BED_THERMAL_DIFFUSIVITY,
                     y_ground: float = GROUND_DEPTH,
                     rho_s: float = SEDIMENT_DENSITY,
                     c_s: float = SEDIMENT_SPECIFIC_HEAT) -> tuple[float, float]:
    """(G_wb, G_bg) per unit contact area, W/m2/K. Manual 9.3.11.

        G_cond = alpha rho_s c_s / Y_bed      G_adv = rho_w c_p v_hyp
        G_wb   = G_cond + G_adv               G_bg  = alpha rho_s c_s / Y_gr
    """
    k = alpha * rho_s * c_s
    return (k / y_bed + WATER_DENSITY * WATER_SPECIFIC_HEAT * v_hyp, k / y_ground)


def bed_capacities(hydraulic_radius: float, y_bed: float = BED_THICKNESS,
                   rho_s: float = SEDIMENT_DENSITY,
                   c_s: float = SEDIMENT_SPECIFIC_HEAT) -> tuple[float, float]:
    """(C_w, C_b) per unit contact area, J/m2/K. Manual 9.3.11.

    C_w = rho_w c_p V_w and C_b = rho_s c_s A_bed Y_bed. The manual takes the
    contact area as wetted perimeter times length, so V_w / A_bed is the
    hydraulic radius R (area over wetted perimeter) and C_w / A_bed =
    rho_w c_p R.
    """
    return (WATER_DENSITY * WATER_SPECIFIC_HEAT * hydraulic_radius, rho_s * c_s * y_bed)


def two_body_matrix(c_w: float, c_b: float, g_wb: float, g_bg: float):
    """A of d(theta)/dt = A theta, theta = (T_w - T_gr, T_b - T_gr), J = 0."""
    return ((-g_wb / c_w, g_wb / c_w), (g_wb / c_b, -(g_wb + g_bg) / c_b))


def two_body_eigen(c_w: float, c_b: float, g_wb: float, g_bg: float):
    """(lambda_slow, lambda_fast, v_slow, v_fast) of the two-body matrix.

        lambda = (tr -+ sqrt(tr^2 - 4 det)) / 2
        tr  = -(G_wb / C_w + (G_wb + G_bg) / C_b),   det = G_wb G_bg / (C_w C_b)
        v   = (G_wb / C_w, lambda + G_wb / C_w)

    Derived here. The discriminant equals (a11 - a22)^2 + 4 a12 a21 > 0, as
    the manual states, so both eigenvalues are real, and they are negative
    (zero for the slow one when G_bg = 0). The slow eigenvalue is formed as
    det / lambda_fast so that a small G_bg does not cancel.
    """
    (a11, a12), (_a21, a22) = two_body_matrix(c_w, c_b, g_wb, g_bg)
    tr, det = a11 + a22, g_wb * g_bg / (c_w * c_b)
    fast = 0.5 * (tr - math.sqrt(tr * tr - 4.0 * det))
    slow = det / fast
    return slow, fast, (a12, slow - a11), (a12, fast - a11)


def _phi(lam: float, t: float) -> float:
    """integral from 0 to t of exp(lam s) ds."""
    return t if lam == 0.0 else math.expm1(lam * t) / lam


def two_body(t: float, t_w0: float, t_b0: float, t_gr: float, c_w: float,
             c_b: float, g_wb: float, g_bg: float) -> tuple[float, float]:
    """(T_w, T_b) at time t with the surface flux off and T_gr constant.

    Exact solution of the pair of manual section 9.3.11 with J = 0:

        C_w dT_w/dt = G_wb (T_b - T_w)
        C_b dT_b/dt = G_wb (T_w - T_b) + G_bg (T_gr - T_b)

    written with the two eigenvalues l1, l2 of A as

        theta(t) = [(A - l2 I) exp(l1 t) - (A - l1 I) exp(l2 t)] theta(0) / (l1 - l2)

    Derived here (the interpolation form of the matrix exponential of a 2x2
    matrix with distinct eigenvalues).
    """
    a = two_body_matrix(c_w, c_b, g_wb, g_bg)
    l1, l2, _, _ = two_body_eigen(c_w, c_b, g_wb, g_bg)
    return _two_body_apply(a, l1, l2, math.exp(l1 * t), math.exp(l2 * t),
                           t_w0 - t_gr, t_b0 - t_gr, t_gr)


def _two_body_apply(a, l1, l2, f1, f2, x0, y0, shift):
    (a11, a12), (a21, a22) = a
    d = l1 - l2
    x = ((a11 - l2) * x0 + a12 * y0) * f1 - ((a11 - l1) * x0 + a12 * y0) * f2
    y = (a21 * x0 + (a22 - l2) * y0) * f1 - (a21 * x0 + (a22 - l1) * y0) * f2
    return shift + x / d, shift + y / d


def two_body_heat_to_ground(t: float, t_w0: float, t_b0: float, t_gr: float,
                            c_w: float, c_b: float, g_wb: float, g_bg: float) -> float:
    """Heat passed to the deep ground up to time t, J per m2 of contact area.

        E_gr(t) = G_bg * integral from 0 to t of (T_b - T_gr) ds

    Derived here from the same eigen form with exp(l t) replaced by its time
    integral. The manual's conserved-energy identity then reads
    C_w (T_w0 - T_w) + C_b (T_b0 - T_b) = E_gr, which the tests check.
    """
    a = two_body_matrix(c_w, c_b, g_wb, g_bg)
    l1, l2, _, _ = two_body_eigen(c_w, c_b, g_wb, g_bg)
    _, integral = _two_body_apply(a, l1, l2, _phi(l1, t), _phi(l2, t),
                                  t_w0 - t_gr, t_b0 - t_gr, 0.0)
    return g_bg * integral


def two_body_insulated_limit(t_w0: float, t_b0: float, c_w: float, c_b: float,
                             g_wb: float) -> tuple[float, float]:
    """(common final temperature, rate) when G_bg = 0.

    T_final = (C_w T_w0 + C_b T_b0) / (C_w + C_b); the difference T_w - T_b
    decays at mu = G_wb (1 / C_w + 1 / C_b). Derived here; the same
    total-and-difference form the manual gives for solutes in the bed zone.
    """
    return ((c_w * t_w0 + c_b * t_b0) / (c_w + c_b), g_wb * (1.0 / c_w + 1.0 / c_b))


def bed_daily_response(g_wb: float, g_bg: float, c_b: float,
                       omega: float = OMEGA_DAY) -> dict:
    """Bed response to a water temperature T_m + dT sin(omega t).

    From C_b dT_b/dt = G_wb (T_w - T_b) + G_bg (T_gr - T_b) with T_w
    prescribed, the periodic part of T_b is a sin(omega t - phi) with

        a / dT = G_wb / sqrt((G_wb + G_bg)^2 + (omega C_b)^2)
        phi    = atan(omega C_b / (G_wb + G_bg)),   lag = phi / omega

    and the heat flux from water to bed, G_wb (T_w - T_b), has amplitude

        q / dT = G_wb sqrt(G_bg^2 + (omega C_b)^2) / sqrt((G_wb + G_bg)^2 + (omega C_b)^2)

    Derived here: substitute a sin(omega t - phi) and match the sine and
    cosine parts (equivalently the transfer function G_wb / (G + i omega
    C_b)). The tests integrate the equation numerically and compare.
    """
    g = g_wb + g_bg
    mod = math.hypot(g, omega * c_b)
    phase = math.atan2(omega * c_b, g)
    return {"amplitude_ratio": g_wb / mod, "phase_rad": phase, "lag_s": phase / omega,
            "time_constant_s": c_b / g,
            "flux_amplitude_per_degc": g_wb * math.hypot(g_bg, omega * c_b) / mod}


def bed_daily_mean(t_mean: float, t_gr: float, g_wb: float, g_bg: float) -> float:
    """Mean bed temperature (G_wb T_m + G_bg T_gr) / (G_wb + G_bg). Derived here."""
    return (g_wb * t_mean + g_bg * t_gr) / (g_wb + g_bg)


def bed_daily_temperature(t: float, t_mean: float, d_t: float, t_gr: float,
                          t_b0: float, g_wb: float, g_bg: float, c_b: float,
                          omega: float = OMEGA_DAY) -> float:
    """T_b(t) from T_b(0) = t_b0: mean + periodic part + decaying start-up term.

        T_b = mean + a sin(omega t - phi) + (t_b0 - mean + a sin(phi)) exp(-(G / C_b) t)

    Derived here (particular plus homogeneous solution).
    """
    r = bed_daily_response(g_wb, g_bg, c_b, omega)
    mean = bed_daily_mean(t_mean, t_gr, g_wb, g_bg)
    a = r["amplitude_ratio"] * d_t
    return (mean + a * math.sin(omega * t - r["phase_rad"])
            + (t_b0 - mean + a * math.sin(r["phase_rad"])) * math.exp(-t / r["time_constant_s"]))


# ── conduction into deep ground ─────────────────────────────────────────────
def damping_depth(alpha: float, omega: float = OMEGA_DAY) -> float:
    """d = sqrt(2 alpha / omega), m."""
    return math.sqrt(2.0 * alpha / omega)


def ground_wave(z: float, t: float, t_mean: float, d_t: float, alpha: float,
                omega: float = OMEGA_DAY) -> float:
    """T(z, t) = T_m + dT exp(-z / d) sin(omega t - z / d),  d = sqrt(2 alpha / omega).

    The periodic solution of dT/dt = alpha d2T/dz2 on z > 0 with
    T(0, t) = T_m + dT sin(omega t) and T bounded at depth: a wave that
    travels downward while it decays. The classical result of heat conduction
    theory (Carslaw and Jaeger, a record that was not confirmed); the tests
    check it against the equation and its boundary values.
    """
    d = damping_depth(alpha, omega)
    return t_mean + d_t * math.exp(-z / d) * math.sin(omega * t - z / d)


def ground_amplitude_ratio(z: float, alpha: float, omega: float = OMEGA_DAY) -> float:
    """exp(-z / d): amplitude at depth z over the surface amplitude."""
    return math.exp(-z / damping_depth(alpha, omega))


def ground_lag(z: float, alpha: float, omega: float = OMEGA_DAY) -> float:
    """z / (d omega), seconds: delay of the wave at depth z behind the surface."""
    return z / (damping_depth(alpha, omega) * omega)


def ground_surface_flux(t: float, d_t: float, conductivity: float, alpha: float,
                        omega: float = OMEGA_DAY) -> float:
    """Heat flux into the ground at z = 0, W/m2 (positive downward).

        q = -k dT/dz = sqrt(2) k dT / d sin(omega t + pi / 4)

    Derived here from the wave: the flux leads the surface temperature by an
    eighth of a period.
    """
    d = damping_depth(alpha, omega)
    return math.sqrt(2.0) * conductivity * d_t / d * math.sin(omega * t + 0.25 * math.pi)
