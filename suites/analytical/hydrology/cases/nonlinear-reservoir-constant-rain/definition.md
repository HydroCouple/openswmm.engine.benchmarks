# nonlinear-reservoir-constant-rain

**Nonlinear reservoir (SWMM subcatchment) under constant rainfall**

Suite `analytical/hydrology`, domain: hydrology.

**Status: reference only.** The reference table is generated from the expressions below and the generator is unit-tested. The case has not been run against any engine, and its tolerances are proposals.

## Problem

SWMM turns rainfall into runoff by treating a subcatchment as a shallow
reservoir whose outflow is Manning flow over its width. Under constant
rainfall on an impervious surface the depth first fills the depression
storage, then rises towards the depth at which runoff equals rainfall. The
time to reach any depth is given by an exact series, so the table lists time
against depth and runoff.

## Reference solution

**Reservoir balance**

```
dd/dt = i - a (d - ds)^(5/3),   a = W sqrt(S) / (A n)   (SI)
```

Origin: the SWMM subcatchment runoff equation (Rossman and Huber 2016, Reference Manual Volume I), for d above the depression storage ds; below it dd/dt = i.

**Time to reach a depth y above depression storage**

```
t = ds / i + (y / i) sum_{k>=0} r^k / (1 + 5 k / 3),   r = a y^(5/3) / i
```

Origin: derived here by expanding 1 / (i - a y^(5/3)) and integrating term by term. Exact, but an infinite series and not an elementary closed form; the tests compare it with a Runge-Kutta integration.

**Equilibrium**

```
y_e = (i / a)^(3/5),   runoff = i A
```

Origin: the steady state of the balance.

## Parameters

| Parameter | Value |
|---|---|
| `area_m2` | 10000 |
| `width_m` | 100 |
| `slope` | 0.01 |
| `manning_n` | 0.015 |
| `depression_storage_m` | 0.002 |
| `rain_mm_per_h` | 30 |
| `coefficient_a` | 0.0666667 |
| `equilibrium_depth_above_storage_m` | 0.00455141 |
| `time_to_fill_storage_s` | 240 |

## Assumptions and limits

Impervious surface, constant rain, no evaporation, dry start. The rows are at chosen depths, so their times are not evenly spaced: interpolate the model output to them.

## Engine model

One subcatchment, 1 ha, 100 % impervious, no zero-storage
fraction, width 100 m, slope 1 %, Manning 0.015,
depression storage 2 mm, no evaporation, constant rain of
30 mm/h, runoff routed straight to an outfall. Wet time step
small against the rise time (a few seconds). No deck has been written.

## What is measured

Runoff and depth at the tabulated times.

## Metric and proposed tolerance

Relative error of runoff at each tabulated time with runoff above 5 % of equilibrium; error of the time depression storage fills.

| Quantity | Proposed limit |
|---|---|
| `runoff_frac` | 0.02 |

Basis: a first proposal with no engine evidence.

## Reference dataset

`reference.csv` columns:

- `t_s`: time since rain began
- `depth_m`: depth on the surface
- `runoff_mm_per_h`: runoff per unit area
- `runoff_m3_per_s`: runoff from the subcatchment

Regenerate with `python -m suites.analytical.hydrology.suite --gen-refs`.

## Sources

- Rossman and Huber (2016). Storm Water Management Model Reference Manual Volume I - Hydrology. EPA/600/R-15/162A, U.S. EPA. https://www.epa.gov/water-research/storm-water-management-model-swmm *Role:* the nonlinear reservoir formulation *Catalogue check:* EPA listing opened; report number from a search snippet.
