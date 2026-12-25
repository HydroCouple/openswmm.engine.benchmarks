# water-age-tank

**Water age in a completely mixed tank at constant flow**

Suite `analytical/reactions`, domain: water age.

**Status: reference, first run on an engine.** The reference table is generated from the expressions below and the generator is unit-tested. The case was first run on an engine on 2026-12-22 (openswmm.engine 6.0.0-alpha.4, the build of 2026-12-21). `ENGINE_RUN_REPORT.md` in the suite folder gives what was run, the measured errors, how the run departs from the setup below and what could not be graded. Its tolerances are still proposals.

## Problem

A tank of constant volume V receives a constant flow Q of water whose age is
a_in. The water in it grows one hour older per hour, while inflow replaces
it at the rate Q / V. The age rises or falls exponentially to the inflow age
plus the residence time V / Q (2 h here). The case tests the aging
term and volume-weighted mixing together, for fresh inflow, for inflow that
arrives already aged, and for a tank that starts with old water.

## Reference solution

**Age balance of a mixed tank**

```
da/dt = 1 - (Q / V) (a - a_in)
```

Origin: derived here from the balance of age times volume, d(V a)/dt = Q a_in - Q a + V, which is the continuous form of the manual's two steps (advance by the step, then mix by volume; section 9.2.1).

**Solution**

```
a(t) = a_in + V / Q + (a_0 - a_in - V / Q) exp(-Q t / V)
steady:  a = a_in + V / Q
```

Origin: exact solution of the linear equation above, derived here. That the mean age of the contents of a mixed vessel is V / Q is the standard result of residence-time theory (Danckwerts 1953; the paper was not read).

## Parameters

| Parameter | Value |
|---|---|
| `residence_time_h` | 2 |
| `inflow_ages_h` | 0, 4, 0 |
| `initial_ages_h` | 0, 0, 10 |

## Assumptions and limits

Constant volume and flow, instant complete mixing. The engine advances age
by whole routing steps before mixing, so its steady value may differ from
a_in + V / Q by up to one routing step depending on whether the inflow of a
step is aged with the tank; the tolerance allows for that.

## Engine model

The target is the engine's water age (`WATER_AGE`, the reserved species
`__WATER_AGE__`), described in the OpenSWMM Engine Water Quality Reference
Manual, section 9.2: every element's age advances by the routing step and
then mixes by volume like a concentration. That description was taken from
the manual, not from the engine's source, which must be checked when the
deck is written. The engine reports age in hours. No deck has been written.

One storage node of constant volume with steady inflow and outflow,
V / Q = 2 h (for example 720 m3 and 0.1 m3/s); `WATER_AGE` on; the
inflow age from `[WATER_AGE_SOURCES]` for the inflow's pathway (0 or 4 h),
the starting age from `INITIAL_STATE` (0 or 10 h).

Solver columns to compare, the engine's `QUALITY_SOLVER` options, all of which carry water age (engine manual, section 9.4): `LEGACY`, `EULERIAN_ARD`, `LAGRANGIAN`.

## What is measured

Age in the node every half hour for 12 hours.

## Metric and proposed tolerance

Maximum absolute error of the age; error of the steady value.

| Quantity | Proposed limit |
|---|---|
| `age_abs_h` | 0.02 |
| `steady_abs_h` | 0.02 |

Basis: a first proposal with no engine evidence. 0.02 h is 72 s: one routing step of up to a minute plus the time discretisation of the transient.

## Reference dataset

`reference.csv` columns:

- `t_h`: time
- `age_fresh_inflow_h`: age, inflow age 0, initial age 0
- `age_aged_inflow_h`: age, inflow age 4 h, initial age 0
- `age_standing_water_h`: age, inflow age 0, initial age 10 h

Regenerate with `python -m suites.analytical.reactions.suite --gen-refs`.

## Sources

- Danckwerts, P.V. (1953). Continuous flow systems. Chem. Eng. Sci. 2(1):1-13. doi:10.1016/0009-2509(53)80001-1 *Role:* residence-time and age distributions in steady flow systems; background, the paper was not read *Catalogue check:* opened: Crossref record.
- Rossman, L.A. and Huber, W.C. (2016). Storm Water Management Model Reference Manual Volume III - Water Quality. EPA/600/R-16/093, U.S. EPA. https://nepis.epa.gov/Exe/ZyPURL.cgi?Dockey=P100P2NY.TXT *Role:* SWMM's mixing equations: the reactor balance and conduits as completely mixed reactors in series *Catalogue check:* opened: EPA NEPIS text copy (chapter 5 read).
