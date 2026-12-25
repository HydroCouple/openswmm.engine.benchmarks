# utube-frictionless

**Rigid-column oscillation between two shafts, no friction (period and amplitude)**

Suite `analytical/transitions`, domain: open-channel to pressurized transitions.

**Status: reference only.** The reference table is generated from the expressions below and the generator is unit-tested. The case has not been run against any engine, and its tolerances are proposals.

## Problem

A full pipe joins two vertical shafts. The water levels start 2 m apart
and at rest; the column then oscillates. Without losses the head difference is
a cosine of constant amplitude, and the period depends only on the pipe and
shaft areas and the pipe length. This is the simplest test of the inertia term
of a pressurized conduit and of whether a scheme adds or removes energy.

## Reference solution

**Period**

```
omega = sqrt(g A / (L A_e)),  A_e = A1 A2 / (A1 + A2),  T = 2 pi / omega
```

Origin: derived here from the momentum of a rigid column, (L / (g A)) dQ/dt = h1 - h2, and continuity of the two shafts. A textbook result; no textbook is in the confirmed catalogue, so none is cited.

**Trajectory**

```
z(t) = z0 cos(omega t),   Q(t) = A_e z0 omega sin(omega t)
h1 = h_eq + z A2 / (A1 + A2),   h2 = h_eq - z A1 / (A1 + A2)
```

Origin: solution of the same two equations, released from rest.

## Parameters

| Parameter | Value |
|---|---|
| `pipe_diameter_m` | 1 |
| `pipe_length_m` | 400 |
| `shaft_area_1_m2` | 4 |
| `shaft_area_2_m2` | 4 |
| `initial_head_difference_m` | 2 |
| `equilibrium_head_m` | 5 |
| `gravity_m_per_s2` | 9.81 |
| `period_s` | 64.0244 |
| `peak_flow_m3_per_s` | 0.39255 |

## Assumptions and limits

Incompressible water and a rigid pipe, so the whole column moves as one. The
inertia of the water in the shafts, entrance and exit losses and wall friction
are zero. SWMM does not accept zero roughness: run with the smallest roughness
the engine takes and grade the period, which friction changes only at second
order; the amplitude is graded in `utube-manning-damping`.

## Engine model

Two storage nodes of constant plan area (4 and 4 m2, invert 0 m)
joined by one circular pipe of diameter 1 m and length 400 m laid
flat at invert 0 m, with no entrance or exit loss. Initial depths
6 m and
4 m, zero initial flow, no inflow.
The pipe stays full: the lower shaft never falls within 3 m of the crown.
SWMM 5 requires an outfall, so the deck carries an unconnected dummy one, as
the closed-basin SWASHES decks do. The suite's deck generator does not write
storage nodes yet.

`dw-legacy` is SWMM 5 dynamic wave (EXTRAN surcharge), `dw` the refactored dynamic wave with EXTRAN, `dw-slot` the same with `SURCHARGE_METHOD SLOT`, `fv` and `fv-lts` the finite-volume solver without and with local time stepping. Options are those of `translib/solvers.py`.

Solver columns to compare, as in the existing transitions suite: `fv`, `fv-lts`, `dw`, `dw-slot`, `dw-legacy`.

## What is measured

Period, from successive zero crossings of h1 - h2 over the first two cycles; the amplitude of each extreme, reported.

## Metric and proposed tolerance

Relative error of the mean period. Amplitude ratio per half cycle is reported, not gated, because the run cannot be frictionless.

| Quantity | Proposed limit |
|---|---|
| `period_frac` | 0.02 |

Basis: a first proposal: a scheme that keeps the inertia term of a full conduit should reproduce the period within the report step. No engine evidence.

## Reference dataset

`reference.csv` columns:

- `t_s`: time
- `z_m`: head difference h1 - h2
- `q_m3_per_s`: pipe flow, positive from shaft 1 to shaft 2
- `h1_m`: head in shaft 1
- `h2_m`: head in shaft 2

Regenerate with `python -c "from suites.analytical.transitions import suite; suite.gen_literature_refs()"`.

## Sources

- Ghidaoui, Zhao, McInnis and Axworthy (2005). A Review of Water Hammer Theory and Practice. Appl. Mech. Rev. 58(1):49-76. doi:10.1115/1.1828050 *Role:* review of rigid-column and water-hammer theory; background, not the source of the formula *Catalogue check:* opened: Crossref record.
- Pachaly, Vasconcelos, Allasia and Bocchi (2022). Evaluating SWMM capabilities to simulate closed pipe transients. J. Hydraul. Res. 60(1):74-81. doi:10.1080/00221686.2020.1866695 *Role:* SWMM tested on closed-pipe transients *Catalogue check:* opened: Crossref record.
