# water-age-conduit

**Water age along a conduit at constant velocity: plug flow against mixed tanks in series**

Suite `analytical/reactions`, domain: water age.

**Status: reference, first run on an engine.** The reference table is generated from the expressions below and the generator is unit-tested. The case was first run on an engine on 2026-12-22 (openswmm.engine 6.0.0-alpha.4, the build of 2026-12-21). `ENGINE_RUN_REPORT.md` in the suite folder gives what was run, the measured errors, how the run departs from the setup below and what could not be graded. Its tolerances are still proposals.

## Problem

Water flows down a conduit 1000 m long at 0.5 m/s. At the start the
conduit holds water of age zero; the inflow has a fixed age (zero, or
1 h in the last two columns). In plug flow the age at a point
grows with time until the water that entered at the start arrives, and from
then on it is the inflow age plus the travel time to that point. A scheme
that treats each conduit as a mixed tank reaches the same steady age at
every node, but approaches it smoothly; both are tabulated. The case tests
aging during travel and shows the transient that separates the transport
representations.

## Reference solution

**Plug flow**

```
x >  u t:   a = a_init + t
x <= u t:   a = a_in + x / u
steady:     a = a_in + x / u
```

Origin: derived here by following parcels (da/dt = 1 along dx/dt = u). It equals a_in + min(t, x / u) only when the water initially in the conduit has the age of the inflow.

**Node j of N mixed tanks in series, s = N t / tau, tau = L / u**

```
da_j/dt = 1 - (N / tau) (a_j - a_{j-1}),   a_0 = a_in,   a_j(0) = a_init
a_j(t) = (tau / N) sum_{i=1..j} P(i, s) + a_in P(j, s) + a_init (1 - P(j, s))
P(i, s) = 1 - exp(-s) sum_{m<i} s^m / m!
steady:  a_j = a_in + j tau / N
```

Origin: derived here from the cascade of tank age balances (see `water-age-tank`); the tests integrate the cascade numerically and compare. The tanks-in-series representation is that of Rossman and Huber (2016); the age result is not taken from it.

## Parameters

| Parameter | Value |
|---|---|
| `length_m` | 1000 |
| `velocity_m_per_s` | 0.5 |
| `travel_time_s` | 2000 |
| `initial_age_h` | 0 |
| `inflow_ages_h` | 0, 1 |
| `tank_counts` | 4, 20 |

## Assumptions and limits

Steady uniform flow, no dispersion, equal conduits. In plug flow the age has
a kink or a jump where the initial water ends (x = u t); a mesh scheme
smears it, which is the scheme's numerical diffusion and is reported, not
failed.

## Engine model

The target is the engine's water age (`WATER_AGE`, the reserved species
`__WATER_AGE__`), described in the OpenSWMM Engine Water Quality Reference
Manual, section 9.2: every element's age advances by the routing step and
then mixes by volume like a concentration. That description was taken from
the manual, not from the engine's source, which must be checked when the
deck is written. The engine reports age in hours. No deck has been written.

A uniform channel 1000 m long in steady uniform flow at 0.5 m/s,
split into 4 equal conduits (and into 20 for the finer tank column), so that
there are nodes at 250, 500, 750 and 1000 m; `WATER_AGE` on with
`INITIAL_STATE` 0 and the inflow age 0 or 1 h. `LEGACY` should
follow the tank columns for the number of conduits used; `EULERIAN_ARD` with
dispersion off and `LAGRANGIAN` should follow the plug-flow column, the
Eulerian scheme with its front smeared by numerical diffusion.

Solver columns to compare, the engine's `QUALITY_SOLVER` options, all of which carry water age (engine manual, section 9.4): `LEGACY`, `EULERIAN_ARD`, `LAGRANGIAN`.

## What is measured

Age at the four nodes at the tabulated times, and the steady profile.

## Metric and proposed tolerance

Maximum absolute error of the age at each node against the column for the solver's representation, at times away from the arrival of the initial water (|x - u t| above two cell or conduit lengths) for the plug-flow column; error of the steady profile for every solver.

| Quantity | Proposed limit |
|---|---|
| `age_abs_h` | 0.02 |
| `steady_abs_h` | 0.02 |

Basis: a first proposal with no engine evidence. 0.02 h is 72 s against a travel time of 2000 s; it allows one routing step of up to a minute.

## Reference dataset

`reference.csv` columns:

- `t_s`: time
- `x_m`: distance from the inlet
- `age_plug_h`: age, plug flow, fresh inflow
- `age_4_tanks_h`: age, 4 mixed tanks in series, fresh inflow
- `age_20_tanks_h`: age, 20 mixed tanks in series, fresh inflow
- `age_plug_aged_inflow_h`: age, plug flow, inflow age 1 h
- `age_4_tanks_aged_inflow_h`: age, 4 mixed tanks, inflow age 1 h

Regenerate with `python -m suites.analytical.reactions.suite --gen-refs`.

## Related cases

`tanks-in-series-rtd` in the transport suite gives the residence-time distribution of the same tank chain.

## Sources

- Danckwerts, P.V. (1953). Continuous flow systems. Chem. Eng. Sci. 2(1):1-13. doi:10.1016/0009-2509(53)80001-1 *Role:* residence-time and age distributions in steady flow systems; background, the paper was not read *Catalogue check:* opened: Crossref record.
- Rossman, L.A. and Huber, W.C. (2016). Storm Water Management Model Reference Manual Volume III - Water Quality. EPA/600/R-16/093, U.S. EPA. https://nepis.epa.gov/Exe/ZyPURL.cgi?Dockey=P100P2NY.TXT *Role:* SWMM's mixing equations: the reactor balance and conduits as completely mixed reactors in series *Catalogue check:* opened: EPA NEPIS text copy (chapter 5 read).
