# bed-two-body-relaxation

**Water body and bed zone relaxing to the deep-ground temperature (exact two-body solution)**

Suite `analytical/heat`, domain: heat transport.

**Status: reference, first run on an engine.** The reference table is generated from the expressions below and the generator is unit-tested. The case was first run on an engine on 2026-12-22 (openswmm.engine 6.0.0-alpha.4, the build of 2026-12-21). `ENGINE_RUN_REPORT.md` in the suite folder gives what was run, the measured errors, how the run departs from the setup below and what could not be graded. Its tolerances are still proposals.

## Problem

Still water at 20 degC lies over a bed zone at 12 degC,
which conducts to deep ground held at 12 degC. The surface flux is
switched off. The water warms the bed quickly, and the pair then drains
slowly to the ground. The two temperatures are the solution of a 2x2 linear
system, known exactly. The case tests the bed zone's three conductances, its
two heat capacities and the simultaneous two-body step, with and without
hyporheic exchange.

## Reference solution

**Conductances and capacities per unit contact area**

```
G_cond = alpha rho_s c_s / Y_bed      G_adv = rho_w c_p v_hyp
G_wb   = G_cond + G_adv               G_bg  = alpha rho_s c_s / Y_gr
C_w    = rho_w c_p V_w / A_bed = rho_w c_p R      C_b = rho_s c_s Y_bed
```

Origin: engine manual, section 9.3.11, divided by the contact area A_bed. The manual takes A_bed as wetted perimeter times length, so V_w / A_bed is the hydraulic radius R; that step is derived here.

**The pair, with the surface flux off**

```
C_w dT_w/dt = G_wb (T_b - T_w)
C_b dT_b/dt = G_wb (T_w - T_b) + G_bg (T_gr - T_b)
```

Origin: engine manual, section 9.3.11, with J = 0.

**Exact solution**

```
theta = (T_w - T_gr, T_b - T_gr),   d theta/dt = A theta
A = [[-G_wb / C_w, G_wb / C_w], [G_wb / C_b, -(G_wb + G_bg) / C_b]]
l1, l2 = (tr +- sqrt(tr^2 - 4 det)) / 2,   tr = -(G_wb / C_w + (G_wb + G_bg) / C_b),   det = G_wb G_bg / (C_w C_b)
eigenvectors (G_wb / C_w, l + G_wb / C_w)
theta(t) = [(A - l2 I) exp(l1 t) - (A - l1 I) exp(l2 t)] theta(0) / (l1 - l2)
```

Origin: derived here: the matrix exponential of a 2x2 matrix with distinct real eigenvalues. The manual states that the engine advances the pair by this exponential; the expression itself is not in the manual.

**Conserved energy**

```
C_w (T_w0 - T_w) + C_b (T_b0 - T_b) = E_gr(t)
E_gr(t) = G_bg integral 0..t of (T_b - T_gr) ds
```

Origin: the identity is engine manual section 9.3.11 (the sum of the two equations) integrated in time; the closed form of E_gr was derived here by integrating the solution, and the tests check both sides.

## Parameters

| Parameter | Value |
|---|---|
| `hydraulic_radius_m` | 0.25 |
| `bed_thickness_m` | 0.2 |
| `hyporheic_velocities_m_per_s` | 0, 5e-06 |
| `water_start_temperature_c` | 20 |
| `bed_start_temperature_c` | 12 |
| `bed_thermal_diffusivity_m2_per_s` | 1e-06 |
| `ground_depth_m` | 2 |
| `ground_temperature_c` | 12 |
| `sediment_density_kg_per_m3` | 1670 |
| `sediment_specific_heat_j_per_kg_k` | 1807 |
| `water_density_kg_per_m3` | 1000 |
| `water_specific_heat_j_per_kg_c` | 4184 |

## Assumptions and limits

Constant water volume and wetted perimeter, uniform temperature in each
body, constant deep-ground temperature, no surface flux. With these the
engine's step is the same matrix exponential, so the comparison should not
depend on the routing step.

## Engine model

The target is the engine's heat transport (`HEAT_TRANSPORT`, the reserved
species `__TEMPERATURE__`) with the flux modules of the OpenSWMM Engine Water
Quality Reference Manual, Chapter 9. Every equation here was taken from that
manual, and the section is named with each formula. The manual lags the code
in places, so the engine's source must be checked against these equations
when the deck is written. No deck has been written.

One conduit holding still water with hydraulic radius 0.25 m (for
example a rectangular channel 1 m wide holding 0.5 m of water between two
nodes at the same level), no inflow; `SEDIMENT_EXCHANGE ON` with the default
bed properties; `SURFACE_EXCHANGE` and `RADIATIVE_EXCHANGE` off;
`HYPORHEIC_VELOCITY` 0 and 5e-6 m/s; water start temperature from
`[HEAT_SOURCES] INITIAL_STATE`, bed start temperature at its default (the
ground temperature). Whether the bed temperature is written to the results
or must be read through the API has not been established.

Solver columns to compare, the engine's `QUALITY_SOLVER` options, all of which carry temperature (engine manual, section 9.4): `LEGACY`, `EULERIAN_ARD`, `LAGRANGIAN`.

## What is measured

Water and bed temperature at the tabulated times over 30 days, and the heat lost by the pair.

## Metric and proposed tolerance

Maximum absolute error of each temperature; closure of the energy identity as a fraction of the initial excess heat C_w (T_w0 - T_gr).

| Quantity | Proposed limit |
|---|---|
| `temperature_abs_c` | 0.02 |
| `energy_closure_frac` | 0.0001 |

Basis: a first proposal with no engine evidence. The documented step is exact for this problem, so the limits allow for the conduit's geometry and output rounding only.

## Reference dataset

`reference.csv` columns:

- `v_hyp_m_per_s`: hyporheic exchange velocity
- `t_h`: time
- `t_water_c`: water temperature
- `t_bed_c`: bed temperature
- `heat_to_ground_j_per_m2`: heat passed to the deep ground per unit contact area

Regenerate with `python -m suites.analytical.heat.suite --gen-refs`.

## Sources

- Bencala, K.E. and Walters, R.A. (1983). Simulation of solute transport in a mountain pool-and-riffle stream: A transient storage model. Water Resour. Res. 19(3):718-724. doi:10.1029/wr019i003p00718 *Role:* transient storage zone beside a stream, which the engine manual names as the lineage of its bed zone (section 9.3.11); the paper was not read *Catalogue check:* opened: Crossref record.
- Runkel, R.L. (1998). One-Dimensional Transport with Inflow and Storage (OTIS): A Solute Transport Model for Streams and Rivers. Water-Resources Investigations Report 98-4018, U.S. Geological Survey. doi:10.3133/wri984018 *Role:* transient-storage stream model, named by the engine manual with Bencala and Walters; the report was not read *Catalogue check:* opened: Crossref record and USGS Publications Warehouse record.
