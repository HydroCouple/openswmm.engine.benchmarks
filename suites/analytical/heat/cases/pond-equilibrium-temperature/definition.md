# pond-equilibrium-temperature

**Still water body under constant weather: equilibrium temperature and the approach to it**

Suite `analytical/heat`, domain: heat transport.

**Status: reference, first run on an engine.** The reference table is generated from the expressions below and the generator is unit-tested. The case was first run on an engine on 2026-12-22 (openswmm.engine 6.0.0-alpha.4, the build of 2026-12-21). `ENGINE_RUN_REPORT.md` in the suite folder gives what was run, the measured errors, how the run departs from the setup below and what could not be graded. Its tolerances are still proposals.

## Problem

A completely mixed water body 1 m deep, with no inflow or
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

## Reference solution

**Net surface flux, positive out of the water**

```
J_net = J_e + J_h + J_br - J_sn - J_an - J_lc
e_s(T) = 0.61275 exp(17.27 T / (237.3 + T)) kPa,   e_a = RH / 100 e_s(T_a)
J_e  = rho_w L_v(T_w) (a + b w) (e_s(T_w) - e_a),   L_v = 1000 (2499 - 2.36 T) J/kg
J_h  = B_r J_e,   B_r = gamma (P ratio) (T_w - T_a) / (e_s(T_w) - e_a)
J_br = eps_w sigma (T_w + 273.15)^4
J_sn = (1 - R_s) J_in max(0, 1 - k C^n) max(0, 1 - f_s)
J_an = sigma (T_a + 273.15)^4 (A_a + 0.0027 sqrt(1000 e_a)) (1 + k_lw C^2) (1 - R_L) f_sky
J_lc = eps_lc sigma (1 - f_sky) (T_a + 273.15)^4
```

Origin: engine manual, sections 9.3.3 (the sum), 9.3.4 (latent), 9.3.5 (sensible), 9.3.6 (radiative terms) and 9.3.8 (cloud), with the constants of 9.3.2a and the defaults of 9.3.12. The manual gives Martin and McCutcheon (1999) as the source of the latent formulation; that book was not read. gamma, sigma and the 273.15 offset are not in the manual (see the engine model).

**Reference A: equilibrium temperature**

```
J_net(T_eq) = 0
```

Origin: derived here from the manual's flux, by bisection to the spacing of double precision. J_net rises with T_w over -40 to 90 degC for the three sets (checked in the tests), so the root is unique.

**Reference B: approach, and the linearised time constant**

```
rho_w c_p d dT/dt = -J_net(T)
tau = rho_w c_p d / J'(T_eq),   T_lin(t) = T_eq + (T_0 - T_eq) exp(-t / tau)
```

Origin: the equation is the explicit form of engine manual section 9.3.9 with area over volume equal to 1 / d. Its solution is NOT a closed form: `t_water_c` is a classical fourth-order Runge-Kutta integration done here, converged as the table header shows and checked in the tests against t = rho c d integral dT / J_net. tau and T_lin are the linearisation about equilibrium, derived here; T_lin is given to show how far the true approach departs from an exponential.

## Parameters

| Parameter | Value |
|---|---|
| `depth_m` | 1 |
| `warm_sunny_air_temperature_c` | 25 |
| `warm_sunny_relative_humidity_pct` | 50 |
| `warm_sunny_wind_m_per_s` | 2 |
| `warm_sunny_incoming_shortwave_w_per_m2` | 300 |
| `warm_sunny_cloud_fraction` | 0 |
| `warm_sunny_start_temperature_c` | 15 |
| `cool_overcast_air_temperature_c` | 8 |
| `cool_overcast_relative_humidity_pct` | 85 |
| `cool_overcast_wind_m_per_s` | 4 |
| `cool_overcast_incoming_shortwave_w_per_m2` | 150 |
| `cool_overcast_cloud_fraction` | 0.9 |
| `cool_overcast_start_temperature_c` | 20 |
| `shaded_reach_air_temperature_c` | 18 |
| `shaded_reach_relative_humidity_pct` | 65 |
| `shaded_reach_wind_m_per_s` | 1 |
| `shaded_reach_incoming_shortwave_w_per_m2` | 250 |
| `shaded_reach_cloud_fraction` | 0.4 |
| `shaded_reach_start_temperature_c` | 12 |
| `shaded_reach_albedo` | 0.06 |
| `shaded_reach_shade_factor` | 0.65 |
| `shaded_reach_sky_view` | 0.35 |
| `water_density_kg_per_m3` | 1000 |
| `water_specific_heat_j_per_kg_c` | 4184 |
| `wind_func_coeff_a` | 1.505e-08 |
| `wind_func_coeff_b` | 1.6e-08 |
| `pressure_ratio` | 1 |
| `bowen_coefficient_kpa_per_c` | 0.061 |
| `stefan_boltzmann_w_per_m2_k4` | 5.67e-08 |
| `kelvin_offset` | 273.15 |
| `emissivity_water` | 0.97 |
| `emissivity_landcover` | 0.97 |
| `atm_emiss_coeff` | 0.5 |
| `atm_lw_reflection` | 0.03 |
| `sw_atten_k` | 0.75 |
| `sw_atten_n` | 3.4 |
| `lw_cloud_k` | 0.17 |

## Assumptions and limits

Complete mixing, constant depth and constant weather (no day and night). The
equilibrium is where a pond would settle if the weather never changed; it is
a test of the balance, not a forecast. The engine applies the flux with a
linearised semi-implicit step (manual section 9.3.9), whose fixed point is
this same root at any step length, so reference A does not depend on the
routing step, while reference B is approached as the step shortens. Where
the vapour-pressure deficit is exactly zero the manual sets the Bowen ratio
to zero; the reference uses the continuous product, which differs only at
that single temperature.

## Engine model

The target is the engine's heat transport (`HEAT_TRANSPORT`, the reserved
species `__TEMPERATURE__`) with the flux modules of the OpenSWMM Engine Water
Quality Reference Manual, Chapter 9. Every equation here was taken from that
manual, and the section is named with each formula. The manual lags the code
in places, so the engine's source must be checked against these equations
when the deck is written. No deck has been written.

A storage node with vertical sides holding 1 m of water (so that
surface area over volume is 1 / depth), no inflow, no outflow and no
evaporation loss of volume; `SURFACE_EXCHANGE ON` and `RADIATIVE_EXCHANGE
ON`; constant `[TEMPERATURE]`, `[WINDSPEED]` and humidity; `SHORTWAVE GLOBAL`
as a constant; `[CLOUD_COVER] FRACTION`; start temperature from
`[HEAT_SOURCES] INITIAL_STATE`. The manual uses the Bowen coefficient, the Stefan-Boltzmann constant and an absolute-temperature offset without stating them. The values here (0.061 kPa/degC, 5.67e-08 W/m2/K4, 273.15) were read from the engine's headers on 2026-12-22 and must be read again when the deck is written.

Solver columns to compare, the engine's `QUALITY_SOLVER` options, all of which carry temperature (engine manual, section 9.4): `LEGACY`, `EULERIAN_ARD`, `LAGRANGIAN`.

## What is measured

Water temperature every 12 hours for 10 days from the start temperature, and its final value after at least ten time constants.

## Metric and proposed tolerance

Absolute error of the final temperature against `t_equilibrium_c`; maximum absolute error of the series against `t_water_c`; relative error of the e-folding time fitted to the last third of the approach against `time_constant_h`.

| Quantity | Proposed limit |
|---|---|
| `equilibrium_abs_c` | 0.02 |
| `series_abs_c` | 0.05 |
| `time_constant_frac` | 0.02 |

Basis: a first proposal with no engine evidence. The equilibrium limit allows for the slope probe and output rounding; the series limit assumes a routing step below a hundredth of the time constant.

## Reference dataset

`reference.csv` columns:

- `forcing`: forcing set
- `t_h`: time since the start
- `t_water_c`: water temperature (Runge-Kutta integration)
- `t_linearised_c`: exponential approach with the linearised time constant
- `t_equilibrium_c`: equilibrium temperature of the set (exact root)
- `time_constant_h`: linearised time constant of the set

Regenerate with `python -m suites.analytical.heat.suite --gen-refs`.

## Sources

- Martin, J.L., McCutcheon, S.C. and Schottman, R.W. (2018). Hydrodynamics and Transport for Water Quality Modeling. CRC Press. doi:10.1201/9780203751510 *Role:* the engine manual's source for the latent-heat formulation (its section 9.3.4); the book was not read *Catalogue check:* opened: Crossref record.
