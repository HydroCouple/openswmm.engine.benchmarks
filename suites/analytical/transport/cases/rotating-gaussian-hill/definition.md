# rotating-gaussian-hill

**Gaussian hill in solid-body rotation, with and without diffusion**

Suite `analytical/transport`, domain: pollutant transport, Eulerian.

**Status: reference only.** The reference table is generated from the expressions below and the generator is unit-tested. The case has not been run against any engine, and its tolerances are proposals.

## Problem

A Gaussian hill of standard deviation 10 m, centred 50 m
from the axis, is carried once round in 3600 s by solid-body
rotation. Without diffusion it must return unchanged. With isotropic
diffusion it stays Gaussian while its variance grows linearly. The flow
crosses the mesh in every direction, so the case shows grid-orientation
error that a channel test cannot.

## Reference solution

**Field**

```
C = sigma0^2 / (sigma0^2 + 2 D t) exp(-r^2 / (2 (sigma0^2 + 2 D t)))
r = distance from the centre (x0 cos(omega t), x0 sin(omega t))
```

Origin: derived here: rigid rotation commutes with isotropic diffusion, and a Gaussian's variance grows by 2 D t. An example page attributes the test with diffusion to Kuzmin and Turek (2004); that attribution is unconfirmed.

## Parameters

| Parameter | Value |
|---|---|
| `period_s` | 3600 |
| `sigma0_m` | 10 |
| `centre_radius_m` | 50 |
| `diffusion_m2_per_s` | 0.01 |

## Assumptions and limits

Prescribed, steady, divergence-free velocity; isotropic constant diffusion; boundaries far from the hill.

## Engine model

A 2D mesh covering at least 100 m around the axis, with the velocity field
u = -omega y, v = omega x imposed. This needs transport driven by a
prescribed velocity field; whether the engine offers that is not established
here, and no deck has been written.

## What is measured

The field after a quarter, half and whole revolution.

## Metric and proposed tolerance

L2 error norm over the mesh; peak value; centre position; fitted standard deviation; minimum value (undershoot).

| Quantity | Proposed limit |
|---|---|
| `peak_frac` | 0.05 |
| `centre_m` | 1 |
| `undershoot` | 0 |
| `l2_norm` | report |

Basis: boundedness is a requirement; the other limits are first proposals with no engine evidence.

## Reference dataset

`reference.csv` columns:

- `t_s`: time
- `centre_x_m`: hill centre, x
- `centre_y_m`: hill centre, y
- `peak_no_diffusion`: peak value, D = 0
- `sigma_no_diffusion_m`: standard deviation, D = 0
- `peak_diffusion`: peak value with diffusion
- `sigma_diffusion_m`: standard deviation with diffusion

Regenerate with `python -m suites.analytical.transport.suite --gen-refs`.

## Sources

- Zalesak, S.T. (1979). Fully multidimensional flux-corrected transport algorithms for fluids. J. Comput. Phys. 31(3):335-362. doi:10.1016/0021-9991(79)90051-2 *Role:* rotation as a test of multidimensional advection schemes (the slotted disk) *Catalogue check:* opened: Crossref record.
- LeVeque, R.J. (1996). High-resolution conservative algorithms for advection in incompressible flow. SIAM J. Numer. Anal. 33(2):627-665. doi:10.1137/0733033 *Role:* advection tests in incompressible flow fields *Catalogue check:* opened: Crossref record.
