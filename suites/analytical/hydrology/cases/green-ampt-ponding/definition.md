# green-ampt-ponding

**Green-Ampt infiltration under steady rain with Mein-Larson ponding time**

Suite `analytical/hydrology`, domain: hydrology.

**Status: reference only.** The reference table is generated from the expressions below and the generator is unit-tested. The case has not been run against any engine, and its tolerances are proposals.

## Problem

Steady rain of 30 mm/h falls on a soil whose saturated
conductivity is 10 mm/h. At first all of it infiltrates. When
the Green-Ampt capacity has fallen to the rain rate the surface ponds, and
from then on infiltration follows the implicit Green-Ampt curve and the rest
becomes rainfall excess. The case tests the switch at ponding, which the
existing ponded-from-the-start case does not reach.

## Reference solution

**Ponding**

```
F_p = Ks psi dtheta / (i - Ks),   t_p = F_p / i
```

Origin: Mein and Larson (1973).

**After ponding**

```
Ks (t - t_p) = F - F_p - psi dtheta ln((F + psi dtheta) / (F_p + psi dtheta))
f = Ks (1 + psi dtheta / F)
```

Origin: Green and Ampt (1911) integrated from the ponding point; solved for F by bisection. The tests compare it with a Runge-Kutta integration of dF/dt = min(i, f).

## Parameters

| Parameter | Value |
|---|---|
| `rain_mm_per_h` | 30 |
| `ks_mm_per_h` | 10 |
| `suction_head_m` | 0.11 |
| `moisture_deficit` | 0.3 |
| `ponding_time_s` | 1980 |
| `infiltration_at_ponding_mm` | 16.5 |

## Assumptions and limits

Sharp wetting front, uniform initial moisture, a ponded depth small against
the suction head, steady rain greater than the conductivity. Soil values are
round numbers chosen for the case, not taken from a table.

## Engine model

One pervious subcatchment (or a 2D mesh with infiltration) with Green-Ampt
infiltration, suction head 110 mm, conductivity 10 mm/h, initial moisture
deficit 0.30, no depression storage, constant rain for two hours. Compare
cumulative infiltration; the excess is rain minus infiltration. No deck has
been written.

## What is measured

Cumulative infiltration and infiltration rate every five minutes.

## Metric and proposed tolerance

Relative error of cumulative infiltration at each time; error of the ponding time.

| Quantity | Proposed limit |
|---|---|
| `cumulative_infiltration_frac` | 0.02 |
| `ponding_time_frac` | 0.05 |

Basis: a first proposal with no engine evidence.

## Reference dataset

`reference.csv` columns:

- `t_s`: time since rain began
- `cumulative_infiltration_mm`: cumulative infiltration
- `infiltration_rate_mm_per_h`: infiltration rate
- `cumulative_excess_mm`: rain minus infiltration

Regenerate with `python -m suites.analytical.hydrology.suite --gen-refs`.

## Related cases

`grnampt-saturated-trajectory` (ponded from the start) and `infil-horton-constant-rainfall` (Horton cumulative infiltration) in the manufactured suite. Horton is not repeated here.

## Sources

- Mein and Larson (1973). Modeling infiltration during a steady rain. Water Resour. Res. 9(2):384-394. doi:10.1029/wr009i002p00384 *Role:* ponding time under steady rain *Catalogue check:* opened: Crossref record.
- Green and Ampt (1911). Studies on Soil Physics [Part I]. J. Agric. Sci. 4(1):1-24. doi:10.1017/s0021859600001441 *Role:* the infiltration model *Catalogue check:* opened: Crossref record.
