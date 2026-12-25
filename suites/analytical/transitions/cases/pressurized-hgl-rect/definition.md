# pressurized-hgl-rect

**Steady pressurized grade line in a closed rectangular section**

Suite `analytical/transitions`, domain: open-channel to pressurized transitions.

**Status: reference only.** The reference table is generated from the expressions below and the generator is unit-tested. The case has not been run against any engine, and its tolerances are proposals.

## Problem

A closed rectangular conduit 1.2 m wide and 0.8 m high runs full
under a tailwater above its soffit. The steady grade line is straight at the
full-flow friction slope. It repeats the `inverted-siphon` check for a section
that is not circular, where the full-flow hydraulic radius must include the
soffit.

## Reference solution

**Grade line**

```
H(x) = stage + Sf (L - x),   Sf = (n Q / (A R^(2/3)))^2
A = b h,   R = b h / (2 (b + h))
```

Origin: the full-pipe energy balance of the existing inverted-siphon case (SWMM Reference Manual Volume II), with the geometry of a closed rectangle; uniform section, so the velocity head is constant and drops out.

## Parameters

| Parameter | Value |
|---|---|
| `width_m` | 1.2 |
| `height_m` | 0.8 |
| `manning_n` | 0.013 |
| `length_m` | 400 |
| `discharge_m3_per_s` | 1.5 |
| `outfall_stage_m` | 2 |
| `area_m2` | 0.96 |
| `hydraulic_radius_m` | 0.24 |
| `friction_slope` | 0.00276638 |

## Assumptions and limits

Steady, fully pressurized, no minor losses.

## Engine model

A flat chain of 20 `RECT_CLOSED` conduits of 20 m,
Manning 0.013, constant inflow 1.5 m3/s, outfall held at 2 m.
Run to steady state and average the last half hour. The suite's deck generator
writes circular sections only.

`dw-legacy` is SWMM 5 dynamic wave (EXTRAN surcharge), `dw` the refactored dynamic wave with EXTRAN, `dw-slot` the same with `SURCHARGE_METHOD SLOT`, `fv` and `fv-lts` the finite-volume solver without and with local time stepping. Options are those of `translib/solvers.py`.

Solver columns to compare, as in the existing transitions suite: `fv`, `fv-lts`, `dw`, `dw-slot`, `dw-legacy`.

## What is measured

Head at every node, time-averaged over the final window.

## Metric and proposed tolerance

Maximum absolute head error over the nodes; continuity error reported.

| Quantity | Proposed limit |
|---|---|
| `head_steady_m` | 0.05 |
| `mass_pct` | 0.5 |

Basis: copied from the existing inverted-siphon case, which opens the head limit to 0.20 m for dw-slot.

## Reference dataset

`reference.csv` columns:

- `node_x_m`: chainage from the upstream end
- `head_pressurized_m`: steady hydraulic head

Regenerate with `python -c "from suites.analytical.transitions import suite; suite.gen_literature_refs()"`.

## Related cases

`inverted-siphon` and `surcharge-cycle` (existing, engine-run, circular).

## Sources

- Rossman (2017). Storm Water Management Model Reference Manual Volume II - Hydraulics. EPA/600/R-17/111, U.S. EPA. https://www.epa.gov/water-research/storm-water-management-model-swmm *Role:* Manning friction slope of a full conduit *Catalogue check:* EPA listing opened; report number from a search snippet.
