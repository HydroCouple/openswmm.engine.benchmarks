# particle-cloud-moments

**Particle cloud from a point release: mean, variances and their sampling limits**

Suite `analytical/transport`, domain: pollutant transport, Lagrangian particles.

**Status: reference only.** The reference table is generated from the expressions below and the generator is unit-tested. The case has not been run against any engine, and its tolerances are proposals.

## Problem

The release of `point-source-2d-gaussian` as a particle model sees it: N
particles start at one point and are carried by the flow while taking random
steps. The cloud's mean position and its variances along and across the flow
are known exactly, and so is how far a finite sample may stray from them. The
table gives both, so the comparison has a stated statistical tolerance
instead of a judgement by eye.

## Reference solution

**Moments**

```
mean = (u t, 0),   var_x = 2 D_L t,   var_y = 2 D_T t,   cov_xy = 0
```

Origin: moments of the Gaussian of `point-source-2d-gaussian`; equivalently of a drift plus a Wiener process per particle.

**Sampling limits for N particles**

```
mean: z sigma / sqrt(N)
variance: z sigma^2 sqrt(2 / (N - 1))
covariance: z sigma_x sigma_y / sqrt(N - 1)
```

Origin: derived here from the sampling distributions of a Gaussian population; z = 3. The tests confirm the pass rate by simulation.

## Parameters

| Parameter | Value |
|---|---|
| `velocity_m_per_s` | 0.5 |
| `longitudinal_coefficient_m2_per_s` | 1 |
| `transverse_coefficient_m2_per_s` | 0.1 |
| `z` | 3 |

## Assumptions and limits

Independent particles, uniform flow and coefficients, no boundary reached.
The limits describe sampling error only: a time-stepping error in the
particle scheme shows as a miss that does not shrink as N grows.

## Engine model

The mesh and flow of `point-source-2d-gaussian`; N particles released at the
origin at t = 0 with the same mixing coefficients; positions written at 200
and 600 s. Repeat with different seeds to see the scatter. No deck has been
written.

## What is measured

Sample mean, variances and covariance of the particle positions.

## Metric and proposed tolerance

Each moment within its tabulated limit; with several seeds, the share of passes near 99.7 %.

| Quantity | Proposed limit |
|---|---|
| `each_moment` | tabulated (three standard deviations) |

Basis: statistical, not empirical: a correct model fails one moment in about 370 trials.

## Reference dataset

`reference.csv` columns:

- `t_s`: time since release
- `particles`: N
- `mean_x_m`: expected mean, along the flow
- `mean_y_m`: expected mean, across the flow
- `var_x_m2`: expected variance along
- `var_y_m2`: expected variance across
- `tol_mean_x_m`: limit on the mean along
- `tol_mean_y_m`: limit on the mean across
- `tol_var_x_m2`: limit on the variance along
- `tol_var_y_m2`: limit on the variance across
- `tol_cov_xy_m2`: limit on the covariance

Regenerate with `python -m suites.analytical.transport.suite --gen-refs`.

## Sources

- Yang, F., Liang, D., Wu, X. and Xiao, Y. (2019). On the application of the depth-averaged random walk method to solute transport simulations. J. Hydroinformatics 22(1):33-45. doi:10.2166/hydro.2019.015 *Role:* depth-averaged random walk for an instantaneous release in uniform flow; sensitivity to particle number *Catalogue check:* opened: repository page.
- Wu, X. and Liang, D. (2018). Study of pollutant transport in depth-averaged flows using random walk method. J. Hydrodynamics 31(2):303-316. doi:10.1007/s42241-018-0105-7 *Role:* depth-averaged random walk against analytical solutions *Catalogue check:* opened: repository page.
- Fischer, H.B., List, E.J., Koh, R.C.Y., Imberger, J. and Brooks, N.H. (1979). Mixing in Rivers. In Mixing in Inland and Coastal Waters, Academic Press, pp. 104-147. doi:10.1016/B978-0-08-051177-1.50009-X *Role:* instantaneous point-source solutions for rivers *Catalogue check:* opened: Crossref record.
