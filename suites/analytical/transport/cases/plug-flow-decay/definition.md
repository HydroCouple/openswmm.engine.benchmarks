# plug-flow-decay

**First-order decay in steady plug flow, and in reactors in series**

Suite `analytical/transport`, domain: pollutant transport, Eulerian.

**Status: reference only.** The reference table is generated from the expressions below and the generator is unit-tested. The case has not been run against any engine, and its tolerances are proposals.

## Problem

A pollutant that decays at 0.001 per second enters a uniform channel at
100 mg/L and travels at 0.5 m/s. At steady state the concentration
falls exponentially with distance. A scheme that treats each conduit as a
completely mixed reactor gives a different, also exact, profile, which
approaches the plug-flow one as the conduits shorten; both are tabulated for
20 conduits.

## Reference solution

**Plug flow**

```
C(x) = C0 exp(-k x / v)
```

Origin: solution of v dC/dx = -k C, derived here.

**N completely mixed reactors in series**

```
C_j = C0 (1 + k tau / N)^(-j),   tau = L / v
```

Origin: derived here from the steady balance of each reactor; it tends to the plug-flow profile as N grows.

## Parameters

| Parameter | Value |
|---|---|
| `velocity_m_per_s` | 0.5 |
| `decay_per_s` | 0.001 |
| `length_m` | 1000 |
| `inlet_concentration_mg_per_l` | 100 |
| `conduits` | 20 |
| `k_tau` | 2 |

## Assumptions and limits

Steady flow, no dispersion, decay rate independent of concentration.

## Engine model

The reference is the exact solution of the transport equation, so it applies
to either transport scheme: the Eulerian scheme is compared cell by cell, a
particle scheme through binned concentrations, whose sampling error
`sampling-error-sqrtN` quantifies. No deck has been written.

A channel 1000 m long split into 20 equal conduits in steady uniform
flow, constant inlet concentration, first-order decay. Run to steady state.

## What is measured

Steady concentration at each node.

## Metric and proposed tolerance

Relative error at the outlet and maximum over the nodes, against the column that matches the scheme's formulation; the other column shows the formulation error.

| Quantity | Proposed limit |
|---|---|
| `c_frac` | 0.01 |

Basis: a first proposal with no engine evidence.

## Reference dataset

`reference.csv` columns:

- `x_m`: distance from the inlet
- `c_plug_flow_mg_per_l`: exact plug-flow profile
- `c_20_reactors_mg_per_l`: exact profile of 20 mixed reactors in series

Regenerate with `python -m suites.analytical.transport.suite --gen-refs`.

## Sources

- Rossman, L.A. and Huber, W.C. (2016). Storm Water Management Model Reference Manual Volume III - Water Quality. EPA/600/R-16/093, U.S. EPA. https://nepis.epa.gov/Exe/ZyPURL.cgi?Dockey=P100P2NY.TXT *Role:* SWMM's mixing equations: the reactor balance (Eq. 5-4) and conduits as completely mixed reactors in series *Catalogue check:* opened: EPA NEPIS text copy (chapter 5 read).
- Chapra (1997). Surface Water-Quality Modeling. McGraw-Hill. *Role:* textbook treatment of plug-flow and mixed-flow reactors; background *Catalogue check:* opened: Crossref, review record only.
