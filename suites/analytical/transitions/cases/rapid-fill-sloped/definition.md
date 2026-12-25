# rapid-fill-sloped

**Pipe-filling bore into uniform flow on a slope (front speed and head)**

Suite `analytical/transitions`, domain: open-channel to pressurized transitions.

**Status: reference only.** The reference table is generated from the expressions below and the generator is unit-tested. The case has not been run against any engine, and its tolerances are proposals.

## Problem

A pipe on a slope of 0.002 carries 0.5 m3/s at normal depth. The inflow
then rises to 3.5 m3/s, above what the pipe can carry part full, and a
front that fills the pipe travels down it into the moving water. The front
speed now depends on the flow ahead as well as the areas. It is the `rapid-fill`
idea with slope and base flow.

## Reference solution

**Front speed**

```
w = (Q - Q0) / (A_full - A0)
```

Origin: derived here from mass conservation across a front of constant shape; with Q0 = 0 it is the expression of the existing rapid-fill case.

**Pressure head above the crown behind the front**

```
g (I_full + A_full h_p - I_0) = A0 (w - V0)^2 (1 - A0 / A_full)
I = first moment of the flow area about the free surface
```

Origin: derived here from momentum across the front, neglecting friction and the slope over the length of the front. Not taken from a paper; the configuration is the pipe-filling bore that Wiggert (1972) studied.

**Condition for the bore to fill the pipe (still water ahead)**

```
Q^2 > g (I_full - I_0) A_full (A_full - A0) / A0
```

Origin: derived here by setting h_p = 0. Below it the same jump conditions give a free-surface bore and this case does not apply.

## Parameters

| Parameter | Value |
|---|---|
| `diameter_m` | 1 |
| `length_m` | 500 |
| `manning_n` | 0.013 |
| `bed_slope` | 0.002 |
| `depth_ahead_m` | 0.480043 |
| `flow_ahead_m3_per_s` | 0.5 |
| `inflow_m3_per_s` | 3.5 |
| `front_speed_m_per_s` | 7.27007 |
| `head_above_crown_behind_front_m` | 0.489816 |
| `pipe_filling_threshold_still_water_m3_per_s` | 1.64436 |
| `routing_step_s` | 0.25 |
| `report_step_s` | 2 |

## Assumptions and limits

As `rapid-fill-deep`, and the flow ahead is uniform at normal depth: a fixed
outfall stage at that depth gives this only approximately near the outlet.
The slope's weight component over the length of the front is neglected.

## Engine model

The suite's chain of circular conduits with the outfall held at the normal
depth and the same depth at every node initially; base flow for 30 minutes to
settle, then a step to the filling discharge. The front crosses the pipe in
about 70 s, so the step must be written to the second. The suite's deck
generator writes inflow series in whole minutes, and a one-minute ramp would
last as long as the passage: this case is not deck-ready.

`dw-legacy` is SWMM 5 dynamic wave (EXTRAN surcharge), `dw` the refactored dynamic wave with EXTRAN, `dw-slot` the same with `SURCHARGE_METHOD SLOT`, `fv` and `fv-lts` the finite-volume solver without and with local time stepping. Options are those of `translib/solvers.py`.

Solver columns to compare, as in the existing transitions suite: `fv`, `fv-lts`, `dw`, `dw-slot`, `dw-legacy`.

## What is measured

Speed of the pressurization front (least-squares slope of front position against time over the middle of the pipe, as the existing rapid-fill grader does), and the head above the crown just behind the front. Continuity error is reported.

## Metric and proposed tolerance

Relative error of the front speed; absolute error of the head behind the front, read one diameter upstream of the front and corrected for the full-flow friction slope over that distance.

| Quantity | Proposed limit |
|---|---|
| `front_speed_frac` | 0.1 |
| `bore_head_m` | 0.15 |
| `mass_pct` | 0.5 |

Basis: front speed limit copied from the existing rapid-fill case; the head limit is a first proposal with no engine evidence behind it. The existing suite widens the speed limit for dw-slot because the slot stores water above the crown; expect the same here.

## Reference dataset

`reference.csv` columns:

- `t_s`: time from the start of the run
- `x_front_m`: chainage of the pressurization front

Regenerate with `python -c "from suites.analytical.transitions import suite; suite.gen_literature_refs()"`.

## Related cases

`rapid-fill` (existing, engine-run) and `rapid-fill-deep`.

## Sources

- Wiggert (1972). Transient Flow in Free-Surface, Pressurized Systems. J. Hydraul. Div. 98(1):11-27. doi:10.1061/jyceaj.0003189 *Role:* laboratory study of the pipe-filling bore; the configuration, not the source of the formulas *Catalogue check:* opened: Crossref record.
- Vasconcelos, Wright and Roe (2006). Improved Simulation of Flow Regime Transition in Sewers: Two-Component Pressure Approach. J. Hydraul. Eng. 132(6):553-562. doi:10.1061/(asce)0733-9429(2006)132:6(553) *Role:* regime-transition modelling this case tests *Catalogue check:* opened: Crossref record.
- Pachaly, Vasconcelos, Allasia, Tassi and Bocchi (2020). Comparing SWMM 5.1 Calculation Alternatives to Represent Unsteady Stormwater Sewer Flows. J. Hydraul. Eng. 146(7):04020046. doi:10.1061/(asce)hy.1943-7900.0001762 *Role:* SWMM 5.1 surcharge options compared on unsteady sewer flows *Catalogue check:* opened: Crossref record.
