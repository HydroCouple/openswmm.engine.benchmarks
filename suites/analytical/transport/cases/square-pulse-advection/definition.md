# square-pulse-advection

**Pure advection of a square pulse (numerical diffusion and overshoot)**

Suite `analytical/transport`, domain: pollutant transport, Eulerian.

**Status: reference only.** The reference table is generated from the expressions below and the generator is unit-tested. The case has not been run against any engine, and its tolerances are proposals.

## Problem

A square pulse 200 m long travels at 0.5 m/s with no
dispersion and no reaction. The exact answer is the same pulse further
downstream. Any spreading, overshoot or loss of mass is the scheme's own. The
table gives the exact cell means on a 10 m grid.

## Reference solution

**Translation**

```
C(x, t) = C(x - v t, 0)
```

Origin: exact solution of dC/dt + v dC/dx = 0.

**Numerical diffusion from the result**

```
D_num = (var(t) - w^2 / 12) / (2 t)
```

Origin: derived here: a pulse of width w has variance w^2 / 12 about its centroid, and diffusion adds 2 D t.

## Parameters

| Parameter | Value |
|---|---|
| `velocity_m_per_s` | 0.5 |
| `pulse_start_m` | 100 |
| `pulse_end_m` | 300 |
| `concentration_mg_per_l` | 100 |
| `cell_size_m` | 10 |
| `length_m` | 1500 |

## Assumptions and limits

Constant velocity; the pulse edges fall on cell faces at the three tabulated times.

## Engine model

The reference is the exact solution of the transport equation, so it applies
to either transport scheme: the Eulerian scheme is compared cell by cell, a
particle scheme through binned concentrations, whose sampling error
`sampling-error-sqrtN` quantifies. No deck has been written.

A uniform channel 1500 m long in steady uniform flow, dispersion off,
initial concentration 100 mg/L between 100 and 300 m and
zero elsewhere, clean inflow. Run to 2000 s; the pulse stays inside the
domain.

## What is measured

Cell concentrations at 1000 and 2000 s.

## Metric and proposed tolerance

L1 error norm; maximum and minimum concentration (overshoot and undershoot); mass; centroid; variance and the numerical diffusion coefficient it implies.

| Quantity | Proposed limit |
|---|---|
| `mass_frac` | 1e-06 |
| `overshoot_frac` | 0 |
| `centroid_m` | 5 |
| `l1_norm` | report |

Basis: conservation and boundedness are requirements; the L1 norm is scheme-dependent and is reported until there is engine evidence.

## Reference dataset

`reference.csv` columns:

- `x_cell_centre_m`: cell centre
- `c_t0_mg_per_l`: cell mean at t = 0
- `c_t1000_mg_per_l`: cell mean at 1000 s
- `c_t2000_mg_per_l`: cell mean at 2000 s

Regenerate with `python -m suites.analytical.transport.suite --gen-refs`.

## Sources

- Leonard, B.P. (1991). The ULTIMATE conservative difference scheme applied to unsteady one-dimensional advection. Comput. Methods Appl. Mech. Eng. 88(1):17-74. doi:10.1016/0045-7825(91)90232-U *Role:* advection of step and other profiles at constant velocity as a scheme test (profiles known to the catalogue from a snippet) *Catalogue check:* opened: Crossref record.
- Rossman, L.A. and Boulos, P.F. (1996). Numerical Methods for Modeling Water Quality in Distribution Systems: A Comparison. J. Water Resour. Plann. Manage. 122(2):137-146. doi:10.1061/(ASCE)0733-9496(1996)122:2(137) *Role:* comparison of Eulerian and Lagrangian water-quality methods on pipe networks *Catalogue check:* opened: Crossref record.
