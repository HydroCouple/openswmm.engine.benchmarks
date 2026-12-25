# ogata-banks

**Continuous injection with advection and dispersion (Ogata-Banks)**

Suite `analytical/transport`, domain: pollutant transport, Eulerian.

**Status: reference only.** The reference table is generated from the expressions below and the generator is unit-tested. The case has not been run against any engine, and its tolerances are proposals.

## Problem

Uniform flow at 0.5 m/s with a longitudinal dispersion coefficient of
5 m2/s. From t = 0 the inlet is held at concentration C0. A front
travels downstream at the flow velocity and spreads as the square root of
time. The case tests advection and dispersion together and gives the front
shape that numerical diffusion would be measured against.

## Reference solution

**Concentration**

```
C / C0 = 1/2 erfc((x - v t) / (2 sqrt(D t)))
       + 1/2 exp(v x / D) erfc((x + v t) / (2 sqrt(D t)))
```

Origin: Ogata and Banks (1961). The catalogue confirmed the record but could not open the paper, so the expression was written from the standard form and the tests check that it solves the equation with C(0, t) = C0.

## Parameters

| Parameter | Value |
|---|---|
| `velocity_m_per_s` | 0.5 |
| `dispersion_m2_per_s` | 5 |
| `length_m` | 2000 |
| `sample_spacing_m` | 50 |

## Assumptions and limits

Semi-infinite domain: the outlet must be beyond the front at the last time.
Constant velocity and dispersion coefficient; the inlet is a fixed
concentration (first-type boundary), not a fixed mass flux.

## Engine model

The reference is the exact solution of the transport equation, so it applies
to either transport scheme: the Eulerian scheme is compared cell by cell, a
particle scheme through binned concentrations, whose sampling error
`sampling-error-sqrtN` quantifies. No deck has been written.

A uniform channel (or a strip of 2D cells) at least 2000 m long in steady
uniform flow, with the dispersion coefficient set explicitly and the inlet
concentration fixed. SWMM 5's conduit transport has no explicit dispersion
term (its manual says so): for that scheme use `tanks-in-series-rtd` instead.

## What is measured

Concentration along the channel at 600, 1200 and 2400 s.

## Metric and proposed tolerance

Root-mean-square and maximum error of C / C0 at each time; the front position (C / C0 = 0.5) and its 16-84 % width.

| Quantity | Proposed limit |
|---|---|
| `c_over_c0_rms` | 0.02 |
| `c_over_c0_max` | 0.05 |

Basis: a first proposal with no engine evidence.

## Reference dataset

`reference.csv` columns:

- `t_s`: time
- `x_m`: distance from the inlet
- `c_over_c0`: concentration over inlet concentration

Regenerate with `python -m suites.analytical.transport.suite --gen-refs`.

## Sources

- Ogata, A. and Banks, R.B. (1961). A solution of the differential equation of longitudinal dispersion in porous media. Professional Paper 411-A, U.S. Geological Survey. doi:10.3133/pp411A *Role:* the solution *Catalogue check:* opened: Crossref record.
- Rossman, L.A. and Huber, W.C. (2016). Storm Water Management Model Reference Manual Volume III - Water Quality. EPA/600/R-16/093, U.S. EPA. https://nepis.epa.gov/Exe/ZyPURL.cgi?Dockey=P100P2NY.TXT *Role:* states the 1D advection-dispersion equation and that SWMM does not include longitudinal dispersion explicitly *Catalogue check:* opened: EPA NEPIS text copy (chapter 5 read).
