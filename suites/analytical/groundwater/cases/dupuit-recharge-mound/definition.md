# dupuit-recharge-mound

**Steady water table between two fixed heads with uniform recharge (Dupuit)**

Suite `analytical/groundwater`, domain: 2D groundwater.

**Status: reference only.** The reference table is generated from the expressions below and the generator is unit-tested. The case has not been run against any engine, and its tolerances are proposals.

## Problem

A strip of unconfined aquifer 200 m long lies between two water bodies
held at 6 m and 4 m above its flat base, and receives uniform
recharge. At steady state the square of the water-table height is a parabola
in x. With these values the recharge builds a crest 50 m from the
higher boundary, so water leaves through both sides. The case tests the
nonlinear lateral flux (conductivity times saturated thickness) and the
recharge source in one steady balance.

## Reference solution

**Water table**

```
h(x)^2 = h1^2 - (h1^2 - h2^2) x / L + (N / K) x (L - x)
```

Origin: derived here by integrating d/dx (K h dh/dx) + N = 0 with the two fixed heads. The classical Dupuit result; the catalogue did not search for the original, so none is cited.

**Flow and crest**

```
q(x) = K (h1^2 - h2^2) / (2 L) - N (L / 2 - x)
x_crest = L / 2 - K (h1^2 - h2^2) / (2 N L)
```

Origin: derived here from the same integration; q(L) - q(0) = N L.

## Parameters

| Parameter | Value |
|---|---|
| `length_m` | 200 |
| `head_x0_m` | 6 |
| `head_xL_m` | 4 |
| `hydraulic_conductivity_m_per_s` | 0.0001 |
| `recharge_m_per_s` | 1e-07 |
| `crest_x_m` | 50 |
| `crest_head_m` | 6.20484 |

## Assumptions and limits

Horizontal flow, uniform over the saturated thickness (the Dupuit
assumption), which is also what a depth-integrated model solves: for such a
model the reference is exact, and what remains is discretisation error. No
seepage face at the boundaries.

## Engine model

The target is the engine's 2D groundwater module: an unconfined aquifer on the
2D mesh whose lateral flux is Darcy flow through the saturated thickness, with
a specific yield for storage. The reference is for the saturated zone alone,
so the unsaturated zone must not delay or hold water (start it at equilibrium,
or use the engine's option that makes recharge reach the water table
directly). No deck has been written; the boundary and source features named
below must be matched to the engine's input sections when one is.

A strip mesh 200 m long (any width, no-flow sides), fixed heads at the
two ends, hydraulic conductivity 0.0001 m/s, recharge 1e-07 m/s applied
to the water table. Run to steady state from any initial level; specific
yield affects only how long that takes.

## What is measured

Water-table height along the strip at steady state, and the outflow through each end.

## Metric and proposed tolerance

Maximum absolute head error over the strip, as a fraction of h1 - h2; relative error of each boundary outflow; the two outflows must sum to N L.

| Quantity | Proposed limit |
|---|---|
| `head_frac_of_h1_minus_h2` | 0.01 |
| `outflow_frac` | 0.02 |
| `balance_frac` | 0.001 |

Basis: a first proposal with no engine evidence; the balance limit is a conservation check and should hold to solver tolerance.

## Reference dataset

`reference.csv` columns:

- `x_m`: distance from the higher boundary
- `head_m`: water-table height above the base
- `flow_m2_per_s`: discharge per unit width in +x

Regenerate with `python -m suites.analytical.groundwater.suite --gen-refs`.

## Sources

- Troch, Berne, Bogaart, Harman, Hilberts, Lyon, Paniconi, Pauwels and et al. (2013). The importance of hydraulic groundwater theory in catchment hydrology: The legacy of Wilfried Brutsaert and Jean-Yves Parlange. Water Resour. Res. 49(9):5099-5116. doi:10.1002/wrcr.20407 *Role:* review of hydraulic (Dupuit-Boussinesq) groundwater theory; background, not the source of the formula *Catalogue check:* opened: Crossref record.
- Kirkham (1958). Seepage of steady rainfall through soil into drains. Eos Trans. AGU 39(5):892-908. doi:10.1029/tr039i005p00892 *Role:* steady rainfall seepage to drains: a related steady-recharge problem *Catalogue check:* opened: Crossref record.
