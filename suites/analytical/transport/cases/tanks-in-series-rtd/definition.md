# tanks-in-series-rtd

**Residence-time distribution of completely mixed tanks in series**

Suite `analytical/transport`, domain: pollutant transport, Eulerian.

**Status: reference only.** The reference table is generated from the expressions below and the generator is unit-tested. The case has not been run against any engine, and its tolerances are proposals.

## Problem

A chain of n equal, completely mixed tanks with total residence time
2000 s. A step or an instantaneous release at the inlet arrives at the
outlet spread by the mixing in each tank: the response is a gamma
distribution with mean tau and variance tau^2 / n. This is exactly how SWMM 5
routes quality through a chain of conduits, so it is the reference for the
spreading that scheme produces by construction.

## Reference solution

**Residence-time density**

```
E(t) = (n / tau)^n t^(n-1) exp(-n t / tau) / (n - 1)!
```

Origin: derived here as the n-fold convolution of the single-tank response. The textbook usually cited (Levenspiel) is unconfirmed in the catalogue.

**Step response**

```
F(t) = 1 - exp(-n t / tau) sum_{j<n} (n t / tau)^j / j!
```

Origin: the integral of E, derived here.

**Equivalent dispersion**

```
D_eq = v dx / 2   (dx = L / n)
```

Origin: derived here by matching the variance tau^2 / n to the leading-order variance 2 D L / v^3 of advection-dispersion over a length L; valid for large n.

## Parameters

| Parameter | Value |
|---|---|
| `total_residence_time_s` | 2000 |
| `tank_counts` | 1, 5, 20 |

## Assumptions and limits

Equal tanks, constant flow, complete mixing in each, no reaction.

## Engine model

A channel of n equal conduits in steady uniform flow (n = 1, 5 and 20), clean
initially, inlet concentration stepped to C0 at t = 0. The outlet
concentration over C0 is the `f` column; its time derivative is the `e`
column. No deck has been written.

## What is measured

Outlet concentration over inlet concentration after a step, every 100 s for 6000 s.

## Metric and proposed tolerance

Maximum absolute error of F; mean and variance of the response (reference tau and tau^2 / n).

| Quantity | Proposed limit |
|---|---|
| `f_abs` | 0.02 |
| `mean_frac` | 0.01 |
| `variance_frac` | 0.05 |

Basis: a first proposal with no engine evidence.

## Reference dataset

`reference.csv` columns:

- `t_s`: time since the step or release
- `e_n1_per_s`: residence-time density, 1 tank
- `e_n5_per_s`: residence-time density, 5 tanks
- `e_n20_per_s`: residence-time density, 20 tanks
- `f_n1`: step response, 1 tank
- `f_n5`: step response, 5 tanks
- `f_n20`: step response, 20 tanks

Regenerate with `python -m suites.analytical.transport.suite --gen-refs`.

## Sources

- Rossman, L.A. and Huber, W.C. (2016). Storm Water Management Model Reference Manual Volume III - Water Quality. EPA/600/R-16/093, U.S. EPA. https://nepis.epa.gov/Exe/ZyPURL.cgi?Dockey=P100P2NY.TXT *Role:* SWMM's mixing equations: the reactor balance (Eq. 5-4) and conduits as completely mixed reactors in series *Catalogue check:* opened: EPA NEPIS text copy (chapter 5 read).
