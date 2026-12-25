# rapid-fill-deep

**Pipe-filling bore into half-full still water (front speed and head)**

Suite `analytical/transitions`, domain: open-channel to pressurized transitions.

**Status: reference only.** The reference table is generated from the expressions below and the generator is unit-tested. The case has not been run against any engine, and its tolerances are proposals.

## Problem

A horizontal pipe, half full and at rest, receives a sudden inflow large
enough that the bore it sends down the pipe fills the section. The front speed
follows from mass conservation and the pressure behind the front from
momentum. It is a variant of the existing `rapid-fill` case with a different
initial depth, chosen to lie above the pipe-filling threshold.

The existing `rapid-fill` case (0.2 m of water, 2.0 m3/s) lies below that
threshold, which is 4.22 m3/s for its depth. Without friction its jump
conditions give a free-surface bore to 0.69 of the diameter travelling at
4.27 m/s, and the pipe never fills. With the case's roughness the pipe fills
behind that bore by friction, and its graded speed of 2.97 m/s, the mass
balance for a single filling front, is then an approximation: an independent
Saint-Venant solution gives 3.08 m/s for the pressurisation front (3.6 % more),
and the value changes with roughness
(`tests/_work/vv_literature/rapid_fill_check/README.md`). In this case the mass
balance is exact: the same independent solution converges to it as the slot is
narrowed, whatever the roughness. This case is therefore the one on which the
front speed is graded; in `rapid-fill` the 10 % limit bounds the solvers and
does not rank them.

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
| `manning_n` | 0.01 |
| `bed_slope` | 0 |
| `depth_ahead_m` | 0.5 |
| `flow_ahead_m3_per_s` | 0 |
| `inflow_m3_per_s` | 2.5 |
| `front_speed_m_per_s` | 6.3662 |
| `head_above_crown_behind_front_m` | 0.638939 |
| `pipe_filling_threshold_still_water_m3_per_s` | 1.54389 |
| `routing_step_s` | 0.25 |
| `report_step_s` | 2 |

## Assumptions and limits

Rigid pipe, incompressible water, a front of constant shape. Friction acts
behind the front as a grade line rising upstream at the full-flow friction
slope; it is not part of the jump conditions. The front needs a formation
time after the step, which every solver shares and which is not graded.

## Engine model

Built by the suite's own deck generator (`translib.gen.build_inp`) from the
`Case` in `litcases.DECK_READY`, for all five solver columns; the tests build
the decks. Not added to the sweep: the decks have not been run and the grader
for the head behind the front is not written.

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

- `t_s`: time
- `x_front_m`: chainage of the pressurization front

Regenerate with `python -c "from suites.analytical.transitions import suite; suite.gen_literature_refs()"`.

## Related cases

`rapid-fill` (existing, engine-run): same pipe at 0.2 m initial depth; its front-speed reference is approximate, so the front-speed grade is carried by this case.

## Sources

- Wiggert (1972). Transient Flow in Free-Surface, Pressurized Systems. J. Hydraul. Div. 98(1):11-27. doi:10.1061/jyceaj.0003189 *Role:* laboratory study of the pipe-filling bore; the configuration, not the source of the formulas *Catalogue check:* opened: Crossref record.
- Vasconcelos, Wright and Roe (2006). Improved Simulation of Flow Regime Transition in Sewers: Two-Component Pressure Approach. J. Hydraul. Eng. 132(6):553-562. doi:10.1061/(asce)0733-9429(2006)132:6(553) *Role:* regime-transition modelling this case tests *Catalogue check:* opened: Crossref record.
- Pachaly, Vasconcelos, Allasia, Tassi and Bocchi (2020). Comparing SWMM 5.1 Calculation Alternatives to Represent Unsteady Stormwater Sewer Flows. J. Hydraul. Eng. 146(7):04020046. doi:10.1061/(asce)hy.1943-7900.0001762 *Role:* SWMM 5.1 surcharge options compared on unsteady sewer flows *Catalogue check:* opened: Crossref record.
