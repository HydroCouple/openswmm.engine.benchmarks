# bed-daily-signal

**Bed zone under a daily water-temperature cycle: amplitude ratio and phase lag**

Suite `analytical/heat`, domain: heat transport.

**Status: reference, first run on an engine.** The reference table is generated from the expressions below and the generator is unit-tested. The case was first run on an engine on 2026-12-22 (openswmm.engine 6.0.0-alpha.4, the build of 2026-12-21). `ENGINE_RUN_REPORT.md` in the suite folder gives what was run, the measured errors, how the run departs from the setup below and what could not be graded. Its tolerances are still proposals.

## Problem

The water over a bed zone warms and cools sinusoidally once a day. The bed
follows with a smaller swing and a delay, both fixed by its heat capacity
and its conductances to the water and to the deep ground. The case tests the
bed's response in time, across four bed thicknesses and three hyporheic
velocities; thickness acts on the conductance and on the capacity in
opposite directions, so the table separates the two.

## Reference solution

**Conductances and capacities per unit contact area**

```
G_cond = alpha rho_s c_s / Y_bed      G_adv = rho_w c_p v_hyp
G_wb   = G_cond + G_adv               G_bg  = alpha rho_s c_s / Y_gr
C_w    = rho_w c_p V_w / A_bed = rho_w c_p R      C_b = rho_s c_s Y_bed
```

Origin: engine manual, section 9.3.11, divided by the contact area A_bed. The manual takes A_bed as wetted perimeter times length, so V_w / A_bed is the hydraulic radius R; that step is derived here.

**Bed equation**

```
C_b dT_b/dt = G_wb (T_w - T_b) + G_bg (T_gr - T_b),   T_w = T_m + dT sin(omega t)
```

Origin: engine manual, section 9.3.11, with the water temperature prescribed.

**Periodic response**

```
T_b = T_bm + a sin(omega t - phi)
a / dT = G_wb / sqrt((G_wb + G_bg)^2 + (omega C_b)^2)
phi = atan(omega C_b / (G_wb + G_bg)),   lag = phi / omega
T_bm = (G_wb T_m + G_bg T_gr) / (G_wb + G_bg)
```

Origin: derived here by substituting a sin(omega t - phi) into the bed equation and matching the sine and cosine parts. The tests integrate the equation numerically and recover the amplitude and lag.

**Start-up, and the heat flux from water to bed**

```
T_b(t) = T_bm + a sin(omega t - phi) + (T_b0 - T_bm + a sin(phi)) exp(-(G_wb + G_bg) t / C_b)
flux amplitude / dT = G_wb sqrt(G_bg^2 + (omega C_b)^2) / sqrt((G_wb + G_bg)^2 + (omega C_b)^2)
```

Origin: derived here: the homogeneous solution added to the periodic one, and the amplitude of G_wb (T_w - T_b).

## Parameters

| Parameter | Value |
|---|---|
| `period_s` | 86400 |
| `water_mean_temperature_c` | 18 |
| `water_amplitude_c` | 4 |
| `bed_thicknesses_m` | 0.05, 0.1, 0.2, 0.5 |
| `hyporheic_velocities_m_per_s` | 0, 5e-06, 2e-05 |
| `bed_thermal_diffusivity_m2_per_s` | 1e-06 |
| `ground_depth_m` | 2 |
| `ground_temperature_c` | 12 |
| `sediment_density_kg_per_m3` | 1670 |
| `sediment_specific_heat_j_per_kg_k` | 1807 |
| `water_density_kg_per_m3` | 1000 |
| `water_specific_heat_j_per_kg_c` | 4184 |

## Assumptions and limits

One well-mixed bed body (what `LEGACY` and `LAGRANGIAN` hold per conduit,
and `EULERIAN_ARD` per cell), constant conductances and a purely sinusoidal
water temperature. A real bed thicker than the damping depth of a daily wave
(about 0.17 m at the default diffusivity) is not well mixed; the reference
is for the engine's lumped bed, not for a thick sediment column, which
`ground-column-daily-signal` describes.

## Engine model

The target is the engine's heat transport (`HEAT_TRANSPORT`, the reserved
species `__TEMPERATURE__`) with the flux modules of the OpenSWMM Engine Water
Quality Reference Manual, Chapter 9. Every equation here was taken from that
manual, and the section is named with each formula. The manual lags the code
in places, so the engine's source must be checked against these equations
when the deck is written. No deck has been written.

A conduit in steady flow with `SEDIMENT_EXCHANGE ON`, surface and radiative
exchange off, and a water temperature that varies sinusoidally with a period
of one day. Manual section 9.3.12 says `[HEAT_SOURCES]` refuses a time
series, so how the water is made to vary is open: two inflows of constant,
different temperature whose flows vary in opposition, or the runtime API.
The reference is the response of the bed to the water above it, so compare
the simulated bed temperature with the simulated water temperature of the
same conduit; the bed then need not leave the water undisturbed. Run several
bed time constants (tabulated) before measuring.

Solver columns to compare, the engine's `QUALITY_SOLVER` options, all of which carry temperature (engine manual, section 9.4): `LEGACY`, `EULERIAN_ARD`, `LAGRANGIAN`.

## What is measured

Amplitude and phase of the bed temperature and of the water temperature above it, from a sine fit over whole days after start-up; the mean bed temperature.

## Metric and proposed tolerance

Relative error of the amplitude ratio; absolute error of the lag; absolute error of the mean bed temperature.

| Quantity | Proposed limit |
|---|---|
| `amplitude_ratio_frac` | 0.02 |
| `lag_h` | 0.1 |
| `mean_temperature_abs_c` | 0.05 |

Basis: a first proposal with no engine evidence. The lag limit is six minutes, which needs a reporting step no longer than that.

## Reference dataset

`reference.csv` columns:

- `bed_thickness_m`: bed layer thickness
- `v_hyp_m_per_s`: hyporheic exchange velocity
- `g_wb_w_per_m2_k`: water-bed conductance per unit contact area
- `g_bg_w_per_m2_k`: bed-ground conductance per unit contact area
- `c_b_j_per_m2_k`: bed heat capacity per unit contact area
- `amplitude_ratio`: bed amplitude over water amplitude
- `lag_h`: delay of the bed cycle behind the water cycle
- `mean_bed_temperature_c`: mean bed temperature
- `time_constant_h`: bed start-up time constant C_b / (G_wb + G_bg)
- `flux_amplitude_w_per_m2_per_c`: amplitude of the water-to-bed heat flux per degree of water amplitude

Regenerate with `python -m suites.analytical.heat.suite --gen-refs`.

## Sources

- Bencala, K.E. and Walters, R.A. (1983). Simulation of solute transport in a mountain pool-and-riffle stream: A transient storage model. Water Resour. Res. 19(3):718-724. doi:10.1029/wr019i003p00718 *Role:* transient storage zone beside a stream, which the engine manual names as the lineage of its bed zone (section 9.3.11); the paper was not read *Catalogue check:* opened: Crossref record.
- Runkel, R.L. (1998). One-Dimensional Transport with Inflow and Storage (OTIS): A Solute Transport Model for Streams and Rivers. Water-Resources Investigations Report 98-4018, U.S. Geological Survey. doi:10.3133/wri984018 *Role:* transient-storage stream model, named by the engine manual with Bencala and Walters; the report was not read *Catalogue check:* opened: Crossref record and USGS Publications Warehouse record.
