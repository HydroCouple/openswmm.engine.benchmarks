# point-source-2d-gaussian

**Instantaneous point release in uniform 2D flow (Gaussian cloud)**

Suite `analytical/transport`, domain: pollutant transport, Eulerian.

**Status: reference only.** The reference table is generated from the expressions below and the generator is unit-tested. The case has not been run against any engine, and its tolerances are proposals.

## Problem

1 kg of a conservative substance is released at a point into uniform
flow 0.5 m deep moving at 0.5 m/s. With constant longitudinal and
transverse mixing coefficients the cloud is a Gaussian that travels with the
flow and spreads at different rates along and across it. The case tests 2D
advection with anisotropic mixing, and mass conservation.

## Reference solution

**Concentration**

```
C = M / (4 pi h t sqrt(D_L D_T))
    exp(-(x - u t)^2 / (4 D_L t) - y^2 / (4 D_T t))
```

Origin: the fundamental solution of the depth-averaged advection-diffusion equation. Solutions of this kind are given by Fischer et al. (1979) for rivers and Wexler (1992) for aquifers; neither was read for this exact form, and the tests check it against the equation and the released mass.

## Parameters

| Parameter | Value |
|---|---|
| `mass_kg` | 1 |
| `depth_m` | 0.5 |
| `velocity_m_per_s` | 0.5 |
| `longitudinal_coefficient_m2_per_s` | 1 |
| `transverse_coefficient_m2_per_s` | 0.1 |

## Assumptions and limits

Uniform depth and velocity, constant coefficients, unbounded domain, complete mixing over the depth.

## Engine model

The reference is the exact solution of the transport equation, so it applies
to either transport scheme: the Eulerian scheme is compared cell by cell, a
particle scheme through binned concentrations, whose sampling error
`sampling-error-sqrtN` quantifies. No deck has been written.

A flat rectangular 2D mesh in steady uniform flow, wide and long enough that
the cloud does not reach a boundary by 600 s (at least 150 m either side of
the release and 500 m downstream). Mixing coefficients set explicitly, along
and across the flow. An Eulerian run starts from the reference field at
t = 200 s, since a point cannot be resolved on a mesh; a particle run
releases at the point. The same release as `particle-cloud-moments`.

## What is measured

Concentration along the flow through the peak and across it, at 200 and 600 s.

## Metric and proposed tolerance

Maximum error as a fraction of the peak; peak value and position; variances along and across the flow (reference 2 D t); total mass.

| Quantity | Proposed limit |
|---|---|
| `c_frac_of_peak` | 0.05 |
| `variance_frac` | 0.05 |
| `mass_frac` | 1e-06 |

Basis: a first proposal with no engine evidence.

## Reference dataset

`reference.csv` columns:

- `t_s`: time since release
- `x_m`: distance along the flow from the release
- `y_m`: distance across the flow
- `c_kg_per_m3`: depth-averaged concentration

Regenerate with `python -m suites.analytical.transport.suite --gen-refs`.

## Sources

- Fischer, H.B., List, E.J., Koh, R.C.Y., Imberger, J. and Brooks, N.H. (1979). Mixing in Rivers. In Mixing in Inland and Coastal Waters, Academic Press, pp. 104-147. doi:10.1016/B978-0-08-051177-1.50009-X *Role:* instantaneous point-source solutions for rivers *Catalogue check:* opened: Crossref record.
- Wexler, E.J. (1992). Analytical solutions for one-, two-, and three-dimensional solute transport in ground-water systems with uniform flow. Techniques of Water-Resources Investigations (TWRI) Book 3, Chap. B7, U.S. Geological Survey. doi:10.3133/twri03B7 *Role:* point-source solutions in uniform flow *Catalogue check:* opened: Crossref record; contents from a snippet.
