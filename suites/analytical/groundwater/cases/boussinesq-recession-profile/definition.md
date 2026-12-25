# boussinesq-recession-profile

**Boussinesq drainage recession: water-table shape (nonlinear similarity form)**

Suite `analytical/groundwater`, domain: 2D groundwater.

**Status: reference only.** The reference table is generated from the expressions below and the generator is unit-tested. The case has not been run against any engine, and its tolerances are proposals.

## Problem

An unconfined aquifer on a flat base drains to a channel at x = 0 whose level
is at the base; the divide is 100 m away. The nonlinear Boussinesq
equation has a solution that keeps its shape while it decays, the late-time
form of drainage recession. Started from that shape, a model should keep it.
This table is the shape; `boussinesq-recession-outflow` is the decay.

This is the nonlinear form (no linearisation): transmissivity is conductivity
times the local saturated thickness, which goes to zero at the channel.

## Reference solution

**Similarity solution**

```
h(x, t) = D phi(x / B) / (1 + a t),   a = c K D / (f B^2)
x / B = I(phi) / I(1),   I(phi) = integral 0..phi of s ds / sqrt(1 - s^3)
I(1) = B(2/3, 1/2) / 3,   c = B(2/3, 1/2)^2 / 6 = 1.1155
```

Origin: derived here by separating variables in f dh/dt = K d/dx (h dh/dx) with h = 0 at the channel and no flow at the divide. It is the classical late-time solution attributed to Boussinesq (1904), a record the catalogue did not search; Brutsaert and Nieber (1977) use its outflow form.

## Parameters

| Parameter | Value |
|---|---|
| `breadth_m` | 100 |
| `initial_head_at_divide_m` | 2 |
| `hydraulic_conductivity_m_per_s` | 0.0001 |
| `drainable_porosity` | 0.1 |
| `rate_a_per_s` | 2.23105e-07 |
| `mean_of_phi` | 0.773064 |

## Assumptions and limits

Dupuit flow on a horizontal base, a channel that fully penetrates the aquifer
and holds no water above the base, no recharge and no seepage face. Exact for
the nonlinear Boussinesq equation from the stated initial condition.

## Engine model

The target is the engine's 2D groundwater module: an unconfined aquifer on the
2D mesh whose lateral flux is Darcy flow through the saturated thickness, with
a specific yield for storage. The reference is for the saturated zone alone,
so the unsaturated zone must not delay or hold water (start it at equilibrium,
or use the engine's option that makes recharge reach the water table
directly). No deck has been written; the boundary and source features named
below must be matched to the engine's input sections when one is.

A strip mesh 100 m long, fixed head at the aquifer base at x = 0, no
flow at x = 100 m, hydraulic conductivity 0.0001 m/s, specific yield
0.1, no recharge. Initial water table from the `head_t0_m` column. The
profile is vertical at the channel (h grows as the square root of x), so the
first cells carry most of the error; refine towards x = 0.

## What is measured

Water-table height along the strip at several times, each divided by the height at the divide at that time.

## Metric and proposed tolerance

Maximum absolute error of the normalised profile over x >= 0.05 B, at t = 30, 60 and 120 days.

| Quantity | Proposed limit |
|---|---|
| `normalised_profile_abs` | 0.02 |

Basis: a first proposal with no engine evidence.

## Reference dataset

`reference.csv` columns:

- `x_m`: distance from the channel
- `phi`: relative height h / h(B)
- `head_t0_m`: initial water-table height

Regenerate with `python -m suites.analytical.groundwater.suite --gen-refs`.

## Sources

- Brutsaert and Nieber (1977). Regionalized drought flow hydrographs from a mature glaciated plateau. Water Resour. Res. 13(3):637-643. doi:10.1029/wr013i003p00637 *Role:* recession analysis built on this solution's outflow *Catalogue check:* opened: Crossref record.
- Troch, Berne, Bogaart, Harman, Hilberts, Lyon, Paniconi, Pauwels and et al. (2013). The importance of hydraulic groundwater theory in catchment hydrology: The legacy of Wilfried Brutsaert and Jean-Yves Parlange. Water Resour. Res. 49(9):5099-5116. doi:10.1002/wrcr.20407 *Role:* review of hydraulic (Dupuit-Boussinesq) groundwater theory; background, not the source of the formula *Catalogue check:* opened: Crossref record.
