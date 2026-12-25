<!--
DRAFT - not posted. Target: HydroCouple/openswmm.engine issues.
Status: measured on swmm6_rel at fdef8d32 and rechecked on tip 4c5fcc92
(2026-12-01): reproduces. Recheck again if the tip has moved before posting.
Searched open and closed issues on
2026-12-01 for reconstruction / MUSCL / lake / well-balanced /
RECONSTRUCTION_ORDER: no duplicate found.
-->

# [BUG] `RECONSTRUCTION_ORDER 2` does not keep a lake at rest: perturbations grow to 0.1-0.2 m on walled strips

### Summary

With `MOMENTUM_EQUATION FULL_SWE` and `RECONSTRUCTION_ORDER 2`, a closed basin that starts exactly at rest (flat free surface, zero velocity, no inflow) does not stay at rest. After 40-100 s of simulated time the free surface departs from its initial level and reaches 0.1-0.2 m with speeds near 1 m/s by 200 s. `RECONSTRUCTION_ORDER 1` on the same decks stays at rest to rounding.

Setting `OPENSWMM_2D_MUSCL_OFF=1` (reconstruction disabled, SSP-RK2 kept) also stays at rest, so the growth comes from the reconstruction / limiter / wall-face path and not from the two-stage time stepping.

Tested on `swmm6_rel` at 4c5fcc92 (2026-12-01) and at fdef8d32, CPU backend (`OPENSWMM_2D_BACKEND=cpu`), macOS x86-64, Release build. The first table and the two MUSCL-off rows were measured on both commits and agree to the digits shown; the CFL and strip-width rows are from fdef8d32 only.

### Minimal reproduction

`lake_flat_o2_nx25/model.inp` (attached; 236 lines): a 25 m x 2 m flat-bed strip, 25 x 2 squares split into 100 triangles, all boundaries walls, uniform initial depth 0.5 m, Manning n = 1e-8.

```
[2D_OPTIONS]
INTEGRATOR             EXPLICIT
CFL_NUMBER             0.5
MAX_TIMESTEP           1.0
RAINFALL_MODE          NONE
MOMENTUM_EQUATION      FULL_SWE
RECONSTRUCTION_ORDER   2
LTS_TIERS              1
OUTPUT_PRECISION       FLOAT64
```

```
OPENSWMM_2D_BACKEND=cpu openswmm model.inp model.rpt model.out
```

Expected: `max |eta - eta0|` and `max speed` stay at rounding level for the whole run.

Observed (max |eta - eta0| in m / max speed in m/s over all cells):

| bed | order | cells along | t = 1 s | t = 10 s | t = 100 s | t = 200 s |
|---|---|---|---|---|---|---|
| flat | 1 | 25 | 0 / 0 | 0 / 6.9e-17 | 0 / 4.9e-17 | 0 / 3.9e-17 |
| flat | 1 | 100 | 0 / 0 | 0 / 7.9e-17 | 0 / 3.9e-17 | 0 / 3.9e-17 |
| flat | 2 | 25 | 0 / 0 | 0 / 6.9e-17 | 1.5e-01 / 7.3e-01 | 1.9e-01 / 1.3e+00 |
| flat | 2 | 100 | 0 / 0 | 9.6e-15 / 2.9e-14 | 2.5e-02 / 3.3e-01 | 8.2e-02 / 5.7e-01 |
| immersed bump | 1 | 25 | 5.6e-17 / 5.9e-16 | 0 / 6.6e-16 | 0 / 6.5e-16 | 0 / 6.5e-16 |
| immersed bump | 1 | 100 | 5.6e-17 / 7.6e-16 | 1.1e-16 / 1.7e-15 | 6.7e-16 / 1.2e-14 | 6.1e-16 / 2.2e-14 |
| immersed bump | 2 | 25 | 2.2e-16 / 3.0e-15 | 2.8e-15 / 1.6e-14 | 9.1e-02 / 1.1e+00 | 1.8e-01 / 8.6e-01 |
| immersed bump | 2 | 100 | 7.2e-16 / 4.0e-15 | 4.1e-14 / 8.3e-13 | 2.2e-02 / 2.8e-01 | 8.3e-02 / 4.7e-01 |

The initial state is the discrete rest state to rounding (vertex elevations and `INIT_DEPTH` written with 17 significant digits, FLOAT64 output), so the growth does not start from an input offset. The "immersed bump" bed is the SWASHES lake-at-rest bump.

### What narrows it down

All at 25 cells along, 2 rows, order 2. Onset = first output time with deviation above 1e-8 m.

| bed | CFL | environment | t = 100 s | t = 200 s | onset (s) |
|---|---|---|---|---|---|
| flat | 0.5 | - | 1.5e-01 / 7.3e-01 | 1.9e-01 / 1.3e+00 | 53 |
| flat | 0.5 | `OPENSWMM_2D_MUSCL_OFF=1` | 0 / 8.8e-17 | 0 / 8.8e-17 | none |
| bump | 0.5 | - | 9.1e-02 / 1.1e+00 | 1.8e-01 / 8.6e-01 | 41 |
| bump | 0.5 | `OPENSWMM_2D_MUSCL_OFF=1` | 0 / 6.5e-16 | 0 / 6.7e-16 | none |
| bump | 0.4 | - | 1.5e-01 / 1.1e+00 | 1.9e-01 / 1.1e+00 | 44 |
| bump | 0.25 | - | 1.3e-01 / 1.2e+00 | 1.8e-01 / 1.3e+00 | 52 |
| bump | 0.1 | - | 2.8e-07 / 1.4e-06 | 2.1e-01 / 1.2e+00 | 94 |
| flat | 0.1 | - (run to 1000 s) | 0 / 2.9e-15 | 0 / 2.9e-15 | none to 1000 s |

- **Reconstruction is the trigger.** With MUSCL off both beds stay at rest for 200 s at CFL 0.5.
- **A smaller CFL delays the onset but does not remove it over the bump** (41 s at 0.5, 94 s at 0.1). On the flat bed CFL 0.1 shows no growth to 1000 s (152 000 internal steps); CFL 0.4 and 0.25 do grow there.
- **The growth looks exponential from rounding level**: bump at CFL 0.1 goes 5.6e-16 m (10 s), 2.8e-7 m (100 s), 0.21 m (200 s).
- **Strip width matters.** A 10-row strip at CFL 0.5 on the flat bed grows much later than the 2-row strip (6e-13 m at 100 s, 1.5e-7 m at 200 s, still rising). That run used the default 6-digit deck and FLOAT32 output.
- CFL 0.4 is the value used in the Chapter 7 order-2 example; the engine clamps only CFL > 0.5 for FULL_SWE (`ExplicitInertialSolver.cpp:287-296`), so all runs above are inside the accepted range.

### Possible sites (leads from reading the code, NOT verified)

None of these has been tested by changing the code.

- Wall faces: the reconstructed states at wall faces appear to be extrapolated without limiting (`ExplicitInertialSolver.cpp:2617-2645`); the Barth-Jespersen loop visits connected interior faces only (`:3150-3156`).
- `bjLimiter` returns phi = 1 when `|wf - w| <= 1e-14` (`SweKernels.hpp:421-427`), so rounding-level differences are never limited.
- Wall cells fit their gradients from two neighbours only; in a 2-row strip every cell is a wall cell.

Related doc/code drift noticed on the way: Chapter 7 (line 200) describes Green-Gauss gradients in wet interiors; the code uses inverse-distance-squared weighted least squares (`ExplicitInertialSolver.cpp:3069-3135`).

### Scope and limits of this report

- Triangular union-jack meshes only; walled strips 2 to 10 rows wide; CPU backend; global time step (`LTS_TIERS 1`). Quad or mixed meshes, wider domains, the Kokkos plugin and local time stepping were not tested.
- Two engine commits (fdef8d32 and 4c5fcc92), one machine.
- Possibly related, not established: on smooth analytic cases (Thacker planar and radial, Sampson canal; four refinement levels, fdef8d32) order 2 gave observed L1 orders of 1 or less that fall with refinement on Thacker, and on the Sampson canal its L-infinity error grew with refinement (2.9, 7.1, 25, 36 m). Those are a separate observation with a different error pattern and are not claimed as the same defect.

### Files

From `openswmm.engine.benchmarks`, branch `bench/y1-convergence-2d` (local, not pushed), under `suites/analytical/swashes/reports/convergence_2d/`:

- `findings/lake_flat_o2_nx25/model.inp` - minimal reproducer (flat bed, CFL 0.5)
- `levels/lake-at-rest-immersed/o2_nx25/model.inp` - bump bed
- `findings/o2_cfl_sensitivity/fu_*_muscloff/model.inp` - same decks, run with `OPENSWMM_2D_MUSCL_OFF=1`
- `findings/lake_o2_checks.csv`, `findings/o2_cfl_sensitivity/results_followups.csv` - the numbers in the tables (fdef8d32)
- `findings/tip_recheck/results.csv` - the same matrix on 4c5fcc92
- `report.md`, section "Finding 2" - full write-up
