# theis-radial-drawdown

**Transient radial drawdown to a well of constant discharge (Theis)**

Suite `analytical/groundwater`, domain: 2D groundwater.

**Status: reference only.** The reference table is generated from the expressions below and the generator is unit-tested. The case has not been run against any engine, and its tolerances are proposals.

## Problem

A well pumps 1 L/s from a flat, uniform aquifer that is initially
level. The drawdown spreads radially; at radius r and time t it is given by
the Theis well function. The case tests lateral diffusion of the water table
on a 2D mesh, radial symmetry on a mesh that has none, and the storage term.

## Reference solution

**Drawdown**

```
s(r, t) = Q / (4 pi T) W(u),   u = r^2 S / (4 T t)
W(u) = E1(u) = integral from u to infinity of exp(-y) / y dy
```

Origin: Theis (1935). Evaluated here by the series and continued fraction of E1; the tests check it against quadrature and against the radial diffusion equation.

## Parameters

| Parameter | Value |
|---|---|
| `hydraulic_conductivity_m_per_s` | 0.0001 |
| `saturated_thickness_m` | 20 |
| `transmissivity_m2_per_s` | 0.002 |
| `specific_yield` | 0.1 |
| `discharge_m3_per_s` | 0.001 |
| `minimum_boundary_distance_m` | 1000 |

## Assumptions and limits

Theis's aquifer has constant transmissivity. An unconfined aquifer's
transmissivity falls with the water table, so the reference holds for
drawdown much smaller than the saturated thickness: here the largest value in
the table is 0.237 m, about
1.2 % of 20 m, and the
departure is of that relative order. Halving the discharge halves it, which
is how to separate it from discretisation error. Infinite extent, a fully
penetrating well of negligible radius, and instant release from storage.

## Engine model

The target is the engine's 2D groundwater module: an unconfined aquifer on the
2D mesh whose lateral flux is Darcy flow through the saturated thickness, with
a specific yield for storage. The reference is for the saturated zone alone,
so the unsaturated zone must not delay or hold water (start it at equilibrium,
or use the engine's option that makes recharge reach the water table
directly). No deck has been written; the boundary and source features named
below must be matched to the engine's input sections when one is.

A square or circular mesh reaching at least 1000 m from the well in
every direction, refined towards it; hydraulic conductivity 0.0001 m/s,
saturated thickness 20 m, specific yield 0.1; a constant
withdrawal at the centre; fixed head or no-flow at the outer boundary (the
drawdown there is below 1e-8 m at the end, so either will do). The well is a
point in the reference: compare at radii of several cell sizes or more.

## What is measured

Drawdown at five radii and five times, averaged over the cells at each radius; the spread around each ring (a symmetry check); and the storage change against Q t.

## Metric and proposed tolerance

Relative error of the ring-mean drawdown at each (r, t) with drawdown above 0.01 m; maximum over those points.

| Quantity | Proposed limit |
|---|---|
| `drawdown_frac` | 0.05 |
| `ring_spread_frac` | 0.02 |
| `storage_balance_frac` | 0.001 |

Basis: a first proposal with no engine evidence. The reference's own linearisation error is about 1 %.

## Reference dataset

`reference.csv` columns:

- `t_days`: time since pumping began
- `r_m`: distance from the well
- `u`: Theis argument r^2 S / (4 T t)
- `drawdown_m`: drawdown

Regenerate with `python -m suites.analytical.groundwater.suite --gen-refs`.

## Sources

- Theis (1935). The relation between the lowering of the piezometric surface and the rate and duration of discharge of a well using ground-water storage. Eos Trans. AGU 16(2):519-524. doi:10.1029/tr016i002p00519 *Role:* the solution *Catalogue check:* opened: Crossref record.
