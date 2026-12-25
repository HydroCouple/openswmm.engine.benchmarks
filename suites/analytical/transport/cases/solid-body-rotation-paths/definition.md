# solid-body-rotation-paths

**Particle paths in solid-body rotation: exact circle, and the drift of Euler and Runge-Kutta steps**

Suite `analytical/transport`, domain: pollutant transport, Lagrangian particles.

**Status: reference only.** The reference table is generated from the expressions below and the generator is unit-tested. The case has not been run against any engine, and its tolerances are proposals.

## Problem

A particle in solid-body rotation travels a circle and returns to its start
after one period (3600 s here). Numerical integration does not quite
close the circle: an Euler step moves the particle outward every time, a
classical Runge-Kutta step very slightly inward. Both drifts are known in
closed form, so the test identifies the order of the integrator in use and
shows whether the step is small enough.

## Reference solution

**Exact path**

```
x = xc + cos(omega t) (x0 - xc) - sin(omega t) (y0 - yc)
y = yc + sin(omega t) (x0 - xc) + cos(omega t) (y0 - yc)
```

Origin: solution of dx/dt = -omega (y - yc), dy/dt = omega (x - xc).

**Radius change per step, h = omega dt**

```
Euler:     sqrt(1 + h^2)
midpoint:  sqrt(1 + h^4 / 4)
RK4:       sqrt(1 - h^6 / 72 + h^8 / 576)
```

Origin: derived here from the amplification factor of each scheme for dz/dt = i omega z; the tests integrate the path numerically and compare.

## Parameters

| Parameter | Value |
|---|---|
| `period_s` | 3600 |
| `start_radius_m` | 50 |

## Assumptions and limits

Exact velocity at the particle position, equal time steps.

## Engine model

Diffusion off; the velocity field u = -omega y, v = omega x imposed (as in
`rotating-gaussian-hill`, with the same caveat that a prescribed velocity
field is needed); one particle released 50 m from the axis; position
written each step for one revolution. On a mesh the velocity is interpolated,
which adds an error the closed forms do not include: refine the mesh until
the result stops changing before reading the integrator's drift. No deck has
been written.

## What is measured

Distance from the axis and angle after one revolution.

## Metric and proposed tolerance

Radius ratio and phase error against the row for the integrator and step count in use.

| Quantity | Proposed limit |
|---|---|
| `radius_ratio_abs` | 0.001 |
| `phase_rad` | 0.001 |

Basis: the closed forms are exact for an exact velocity field; the limit allows for interpolation on a fine mesh and is a first proposal.

## Reference dataset

`reference.csv` columns:

- `steps_per_revolution`: time steps in one period
- `dt_s`: time step
- `radius_ratio_euler`: final over initial radius, Euler
- `radius_ratio_midpoint`: final over initial radius, midpoint (RK2)
- `radius_ratio_rk4`: final over initial radius, classical RK4
- `phase_error_euler_rad`: angle turned minus 2 pi, Euler
- `phase_error_midpoint_rad`: angle turned minus 2 pi, midpoint
- `phase_error_rk4_rad`: angle turned minus 2 pi, RK4

Regenerate with `python -m suites.analytical.transport.suite --gen-refs`.

## Sources

- Lange, M. and van Sebille, E. (2017). Parcels v0.9. Geosci. Model Dev. 10(11):4175-4186. doi:10.5194/gmd-10-4175-2017 *Role:* radial rotation as an analytic test of particle advection (test description from a snippet) *Catalogue check:* opened: Crossref record; test description from a snippet.
