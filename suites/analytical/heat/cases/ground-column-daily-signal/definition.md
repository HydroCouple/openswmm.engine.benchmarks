# ground-column-daily-signal

**Daily surface-temperature wave conducted into deep ground (damped travelling wave)**

Suite `analytical/heat`, domain: heat transport.

**Status: reference, first run on an engine.** The reference table is generated from the expressions below and the generator is unit-tested. The case was first run on an engine on 2026-12-22 (openswmm.engine 6.0.0-alpha.4, the build of 2026-12-21). `ENGINE_RUN_REPORT.md` in the suite folder gives what was run, the measured errors, how the run departs from the setup below and what could not be graded. Its tolerances are still proposals.

## Problem

The surface of a deep, uniform ground column follows a daily sinusoid,
15 +- 5 degC. Conduction carries the cycle downward as a wave
whose amplitude falls by a factor e, and whose phase slips by one radian,
for every damping depth d = sqrt(2 alpha / omega). The case tests vertical
conduction and heat storage in the ground on a fixed grid of layers:
amplitude and timing at depth are a direct measure of the diffusivity the
model realises and of its numerical damping.

**The engine capability this targets is experimental.** The porous ground
heat model of the 2D mesh aquifer is described only in a design note
(`docs/design/mesh-thermal-model.md` in the engine repository), which labels
it experimental; it is not in the reference manual.

## Reference solution

**Temperature**

```
T(z, t) = T_m + dT exp(-z / d) sin(omega t - z / d),   d = sqrt(2 alpha / omega)
```

Origin: the periodic solution of dT/dt = alpha d2T/dz2 on a half space with a sinusoidal surface temperature. It is the classical result usually cited from Carslaw and Jaeger, Conduction of Heat in Solids (record not confirmed). Stallman (1965) treats the same boundary condition with vertical water flow added; that paper was not read, so no formula is taken from it. The tests check the expression against the equation and its boundary values.

**Amplitude and lag at depth**

```
amplitude ratio = exp(-z / d),   lag = z / (d omega)
```

Origin: read off the solution above.

**Surface heat flux**

```
q(0, t) = sqrt(2) k dT / d sin(omega t + pi / 4)
```

Origin: derived here as -k dT/dz at z = 0: the flux leads the surface temperature by an eighth of a period (3 h).

## Parameters

| Parameter | Value |
|---|---|
| `period_s` | 86400 |
| `surface_mean_temperature_c` | 15 |
| `surface_amplitude_c` | 5 |
| `diffusivities_m2_per_s` | 3e-07, 6e-07, 1e-06 |
| `damping_depth_m_alpha_3e-07` | 0.0908328 |
| `damping_depth_m_alpha_6e-07` | 0.128457 |
| `damping_depth_m_alpha_1e-06` | 0.165837 |

## Assumptions and limits

Uniform, constant thermal properties; conduction only (no water movement, no
phase change); a column deep enough that its lower boundary does not matter;
the periodic state, after the start-up transient has decayed (several days
for a 1 m column). The surface is a prescribed temperature, not a flux or an
air temperature across a resistance.

## Engine model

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

## What is measured

Temperature in each thermal layer over whole days after start-up: amplitude and phase by a sine fit at each depth.

## Metric and proposed tolerance

Relative error of the amplitude ratio and absolute error of the lag at each depth with amplitude ratio above 0.05; the damping depth fitted to the logarithm of amplitude against depth.

| Quantity | Proposed limit |
|---|---|
| `amplitude_ratio_frac` | 0.05 |
| `lag_h` | 0.25 |
| `damping_depth_frac` | 0.03 |

Basis: a first proposal with no engine evidence. A backward-Euler conduction step, which the design note describes for some configurations, damps the wave further at long steps; the limits assume layers and steps fine enough that this is small.

## Reference dataset

`reference.csv` columns:

- `diffusivity_m2_per_s`: thermal diffusivity of the ground
- `z_m`: depth below the surface
- `damping_depth_m`: damping depth d
- `amplitude_ratio`: amplitude at depth over surface amplitude
- `lag_h`: delay behind the surface
- `t_00h_c`: temperature when the surface passes its mean, rising
- `t_06h_c`: temperature a quarter period later (surface maximum)
- `t_12h_c`: temperature half a period later
- `t_18h_c`: temperature three quarters of a period later (surface minimum)

Regenerate with `python -m suites.analytical.heat.suite --gen-refs`.

## Sources

- Stallman, R.W. (1965). Steady one-dimensional fluid flow in a semi-infinite porous medium with sinusoidal surface temperature. J. Geophys. Res. 70(12):2821-2827. doi:10.1029/jz070i012p02821 *Role:* the same sinusoidal surface boundary with vertical water flow; background, not the source of the formula *Catalogue check:* opened: Crossref record.
