# sorbing-front-retarded

**Advancing front of a linearly sorbing solute in uniform groundwater flow (retarded front behind a flux inlet)**

Suite `analytical/groundwater`, domain: 2D groundwater.

**Status: reference, first run on an engine.** The reference table is generated from the expressions below and the generator is unit-tested. The case was first run on an engine on 2026-12-22 (openswmm.engine 6.0.0-alpha.4, the build of 2026-12-21). `ENGINE_RUN_REPORT.md` in the suite folder gives what was run, the measured errors, how the run departs from the setup below and what could not be graded. Its tolerances are still proposals.

## Problem

Groundwater moves uniformly through a strip of aquifer at a seepage velocity
of 1e-05 m/s. From t = 0 the inflow boundary carries a solute at
concentration C0. A solute that does not sorb advances with the water and
spreads by dispersion. One that sorbs linearly to the grains moves the same
way, but R times more slowly, because R - 1 parts of it sit on the solid for
every part in the water. The table gives the front for R = 1, 2 and 5, so
the retarded fronts can be compared with the conservative one. The case
tests advection, dispersion and equilibrium sorption in the aquifer's
saturated zone, and the mass balance between dissolved and sorbed solute.

Two inlets are tabulated. With a fixed concentration at the inlet the
solution is that of Ogata and Banks. With a fixed solute flux, where solute
enters only with the inflowing water, it is a different closed form whose
front sits about D / v behind. The engine has the second kind of inlet, so
an engine run is graded against the flux-inlet columns (regraded on
2026-12-22, after the first engine run); the Ogata-Banks columns are kept
for comparison.

## Reference solution

**Retardation factor**

```
R = 1 + Kd rho_bulk / theta
```

Origin: derived here from the engine's relation C = M / (V_water + Kd rho_bulk V_bulk) (design note `docs/design/groundwater-transport.md`): with V_water = theta V_bulk the mass in a bulk volume is M = (theta + Kd rho_bulk) V_bulk C = R theta V_bulk C, so storage is R theta dC/dt while only the dissolved part is carried and dispersed. It is the usual retardation factor of linear equilibrium sorption.

**Concentration**

```
R dC/dt + v dC/dx = D d2C/dx2,   C(0, t) = C0,   C(x, 0) = 0
C / C0 = 1/2 erfc((R x - v t) / (2 sqrt(D R t)))
       + 1/2 exp(v x / D) erfc((R x + v t) / (2 sqrt(D R t)))
```

Origin: the solution of Ogata and Banks (1961) with velocity and dispersion coefficient divided by R; the division was derived here, and the tests check the expression against the retarded equation. Evaluated with the `ogata-banks` reference of the transport suite, so R = 1 is that case's formula.

**Concentration behind a flux inlet (graded on the engine)**

```
R dC/dt + v dC/dx = D d2C/dx2,   v C - D dC/dx = v C0 at x = 0,   C(x, 0) = 0
a = (R x - v t) / (2 sqrt(D R t)),   b = (R x + v t) / (2 sqrt(D R t)),   P = v^2 t / (D R)
C / C0 = 1/2 erfc(a) + sqrt(P / pi) exp(-a^2)
       - 1/2 (1 + v x / D + P) exp(v x / D) erfc(b)
```

Origin: the standard solution for a third-type inlet, usually attributed to Lindstrom et al. (1967); the paper was not read and the expression was not taken from it. The tests check it against the equation, the inlet condition and the mass v C0 t that enters.

**Retardation as a change of clock**

```
C_R(x, t) = C_1(x, t / R)
```

Origin: derived here: dividing the equation by R leaves the conservative equation in the time t / R, for either inlet. A scheme that is first order in space keeps this property, so it tests sorption apart from numerical dispersion.

**Mass in the strip, per unit area**

```
R theta integral of C dx = theta integral 0..t of (v C - D dC/dx) at x = 0
```

Origin: derived here: dissolved plus sorbed mass equals what crossed the inlet by advection and dispersion. The tests check it by quadrature.

## Parameters

| Parameter | Value |
|---|---|
| `seepage_velocity_m_per_s` | 1e-05 |
| `dispersivity_m` | 1 |
| `dispersion_m2_per_s` | 1e-05 |
| `porosity` | 0.3 |
| `bulk_density_kg_per_m3` | 1855 |
| `retardation_factors` | 1, 2, 5 |
| `kd_l_per_kg` | 0, 0.161725, 0.6469 |
| `hydraulic_conductivity_m_per_s` | 0.002 |
| `head_gradient` | 0.0015 |
| `saturated_thickness_m` | 20 |
| `length_m` | 120 |
| `sample_spacing_m` | 2.5 |

## Assumptions and limits

Uniform, steady flow; linear, instantaneous and reversible sorption; an
inlet of fixed solute flux for the graded columns and of fixed concentration
for the comparison columns; a strip long
enough that the outflow boundary is ahead of the front (at 60
days the conservative front is at 52 m and
C / C0 is below 1e-4 at 120 m). In an unconfined strip the velocity
rises slightly towards the outflow as the water table falls; with the
values above that is under 1 % and shifts the front by the same fraction.

## Engine model

The target is solute transport in the engine's 2D mesh aquifer, saturated
zone, with sorption and dispersion. The engine manual lists it as
experimental (its section 11.2), and the sorption relation is stated only in
the engine's design note `docs/design/groundwater-transport.md`; both must
were checked against the source when the deck was written
(`ENGINE_RUN_REPORT.md` in the suite folder).

A strip mesh at least 120 m long (any width, no-flow sides) between two
fixed heads, with the unsaturated zone holding no solute and adding no
recharge. A hydraulic conductivity of 0.002 m/s, a porosity of 0.3
and a head gradient of 0.0015 give the seepage velocity; with a
saturated thickness near 20 m the thickness, and so the velocity,
varies by under 1 % along the strip. Longitudinal dispersivity 1
m and no molecular diffusion, so D = 1e-05 m2/s. Bulk density
1855 kg/m3 and the tabulated Kd for each R. The inflow boundary
carries the solute at C0 with the inflowing water: a flux inlet, the only
kind the engine's input offers.

Settled when the deck was written. Kd is entered in L/kg and the density
entered is the grain density, so the deck gives rho_s = rho_bulk / (1 - n)
(the manual's equation 11-1, R_f = 1 + (1 - n) rho_s Kd / n, is the same R).
The engine's output is the total inventory over the water volume, which for
a sorbing solute is R times the dissolved concentration; the grader divides
by R, because the reference is the dissolved concentration.

## What is measured

Dissolved concentration along the strip at 20, 40 and 60 days for each retardation factor; the position of C / C0 = 0.5; dissolved plus sorbed mass in the strip.

## Metric and proposed tolerance

Against the flux-inlet columns: root-mean-square and maximum error of C / C0 at each time; the ratio of the front positions for R = 1 and for R = 2 or 5 (reference R, to within the dispersion term); the mass in the strip against the inlet flux; and the largest difference between the profile for R at time t and the profile for R = 1 at t / R.

| Quantity | Proposed limit |
|---|---|
| `c_over_c0_rms` | 0.02 |
| `c_over_c0_max` | 0.05 |
| `front_position_frac` | 0.03 |
| `mass_balance_frac` | 0.001 |
| `retardation_scaling_max` | 0.001 |

Basis: first proposals. The concentration limits are those proposed for `ogata-banks`, and the mass limit is a conservation check; neither was changed when the reference was changed to the flux inlet on 2026-12-22. The limit on the retardation clock was added then: the property is exact for the equation, and the first run measured 3e-6. With first-order upwind transport the engine fails the concentration and front limits at 1.25 to 5 m cells through numerical dispersion; those cells are marked expected failures while the retardation clock and the mass hold.

## Reference dataset

`reference.csv` columns:

- `t_days`: time since the inlet concentration was applied
- `x_m`: distance from the inlet
- `c_over_c0_r1`: fixed-concentration inlet: dissolved concentration over C0, no sorption (R = 1)
- `c_over_c0_r2`: fixed-concentration inlet, R = 2
- `c_over_c0_r5`: fixed-concentration inlet, R = 5
- `c_flux_inlet_over_c0_r1`: flux inlet (graded on the engine): dissolved concentration over C0, R = 1
- `c_flux_inlet_over_c0_r2`: flux inlet, R = 2
- `c_flux_inlet_over_c0_r5`: flux inlet, R = 5

Regenerate with `python -m suites.analytical.groundwater.suite --gen-refs`.

## Related cases

`ogata-banks` in the transport suite is the conservative solution in a channel; the R = 1 column here is the same formula with groundwater values.

## Sources

- Ogata, A. and Banks, R.B. (1961). A solution of the differential equation of longitudinal dispersion in porous media. Professional Paper 411-A, U.S. Geological Survey. doi:10.3133/pp411A *Role:* the conservative solution *Catalogue check:* opened: Crossref record.
- Lindstrom, F.T., Haque, R., Freed, V.H. and Boersma, L. (1967). The movement of some herbicides in soils. Linear diffusion and convection of chemicals in soils. Environ. Sci. Technol. 1(7):561-565. doi:10.1021/es60007a001 *Role:* usually cited for the flux-inlet solution; record confirmed by DOI, paper not read *Catalogue check:* opened: Crossref record.
- Wexler, E.J. (1992). Analytical solutions for one-, two-, and three-dimensional solute transport in ground-water systems with uniform flow. Techniques of Water-Resources Investigations (TWRI) Book 3, Chap. B7, U.S. Geological Survey. doi:10.3133/twri03B7 *Role:* analytical solutions for solute transport in ground water with uniform flow; background, contents known from a snippet *Catalogue check:* opened: Crossref record; contents from a snippet.
