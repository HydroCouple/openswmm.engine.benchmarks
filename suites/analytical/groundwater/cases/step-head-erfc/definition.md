# step-head-erfc

**Response to a step change in boundary head (linearised, erfc)**

Suite `analytical/groundwater`, domain: 2D groundwater.

**Status: reference only.** The reference table is generated from the expressions below and the generator is unit-tested. The case has not been run against any engine, and its tolerances are proposals.

## Problem

A level water table 20 m above the base meets a channel whose level
rises by 0.2 m at t = 0 and stays there. The rise diffuses into the
aquifer as a complementary error function. The case tests the transient
storage term and the lateral flux at a boundary: bank storage in its simplest
form.

## Reference solution

**Head**

```
h(x, t) = h0 + dh erfc(x / (2 sqrt(D t))),   D = T / S = K b / Sy
```

Origin: the standard solution of the linear diffusion equation on a half line for a step at the boundary. No reference for it is in the confirmed catalogue, so none is cited; the tests check the equation, the boundary values and the water balance.

**Inflow at the boundary**

```
q(t) = dh sqrt(T S / (pi t)),   V(t) = 2 dh sqrt(T S t / pi)
```

Origin: derived here from the head solution: -T dh/dx at x = 0 and its time integral.

## Parameters

| Parameter | Value |
|---|---|
| `hydraulic_conductivity_m_per_s` | 0.0001 |
| `initial_saturated_thickness_m` | 20 |
| `transmissivity_m2_per_s` | 0.002 |
| `specific_yield` | 0.1 |
| `head_step_m` | 0.2 |
| `diffusivity_m2_per_s` | 0.02 |
| `minimum_length_m` | 1600 |

## Assumptions and limits

Linearised: transmissivity is taken at the initial saturated thickness. The
step is 1 % of that thickness, so the true (nonlinear)
response differs at that relative order; halving the step halves the
difference. Semi-infinite aquifer.

## Engine model

The target is the engine's 2D groundwater module: an unconfined aquifer on the
2D mesh whose lateral flux is Darcy flow through the saturated thickness, with
a specific yield for storage. The reference is for the saturated zone alone,
so the unsaturated zone must not delay or hold water (start it at equilibrium,
or use the engine's option that makes recharge reach the water table
directly). No deck has been written; the boundary and source features named
below must be matched to the engine's input sections when one is.

A strip mesh at least 1600 m long (the head change there is below
1e-8 of the step after 20 days), fixed head 20.2 m at x = 0,
no flow at the far end, initial head 20 m, hydraulic conductivity
0.0001 m/s, specific yield 0.1, no recharge.

## What is measured

Head along the strip at 1, 5 and 20 days, and the inflow through the boundary with its running total.

## Metric and proposed tolerance

Maximum absolute head error as a fraction of the step; relative error of the cumulative inflow at each time.

| Quantity | Proposed limit |
|---|---|
| `head_frac_of_step` | 0.03 |
| `cumulative_inflow_frac` | 0.03 |

Basis: a first proposal with no engine evidence; the linearisation accounts for about a tenth of it (0.2 % of the step in head, 0.3 % in inflow).

## Reference dataset

`reference.csv` columns:

- `t_days`: time since the step
- `x_m`: distance from the boundary
- `head_m`: water-table height above the base

Regenerate with `python -m suites.analytical.groundwater.suite --gen-refs`.

## Sources

- Troch, Berne, Bogaart, Harman, Hilberts, Lyon, Paniconi, Pauwels and et al. (2013). The importance of hydraulic groundwater theory in catchment hydrology: The legacy of Wilfried Brutsaert and Jean-Yves Parlange. Water Resour. Res. 49(9):5099-5116. doi:10.1002/wrcr.20407 *Role:* review of hydraulic (Dupuit-Boussinesq) groundwater theory; background, not the source of the formula *Catalogue check:* opened: Crossref record.
