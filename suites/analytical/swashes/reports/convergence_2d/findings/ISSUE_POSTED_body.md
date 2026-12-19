### Summary

With `MOMENTUM_EQUATION FULL_SWE` and `RECONSTRUCTION_ORDER 2`, a closed basin that starts exactly at rest (flat free surface, zero velocity, no inflow) does not stay at rest. After 40-100 s of simulated time the free surface departs from its initial level and reaches 0.1-0.2 m with speeds near 1 m/s by 200 s. `RECONSTRUCTION_ORDER 1` on the same decks stays at rest to rounding.

Setting `OPENSWMM_2D_MUSCL_OFF=1` (reconstruction disabled, SSP-RK2 kept) also stays at rest, so the growth comes from the reconstruction / limiter / wall-face path and not from the two-stage time stepping.

Tested on `swmm6_rel` at 4c5fcc92 (2026-12-01) and at fdef8d32, CPU backend (`OPENSWMM_2D_BACKEND=cpu`), macOS x86-64, Release build. The first table and the two MUSCL-off rows were measured on both commits and agree to the digits shown; the CFL and strip-width rows are from fdef8d32 only. Not retested on the 12 later commits up to f7c09197; under `src/engine/2d` those change only GPU-plugin files and `ISurfaceSolver.hpp`.

### Minimal reproduction

`lake_flat_o2_nx25/model.inp` (inline under Files; 236 lines): a 25 m x 2 m flat-bed strip, 25 x 2 squares split into 100 triangles, all boundaries walls, uniform initial depth 0.5 m, Manning n = 1e-8.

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

The numbers come from a 2D convergence study built on the SWASHES suite in `openswmm.engine.benchmarks` (branch not pushed yet). The minimal reproducer is inline below; the bump-bed deck, the per-run CSVs and the full write-up are available on request.

<details>
<summary>lake_flat_o2_nx25/model.inp (flat bed, 25 x 2, CFL 0.5, 200 s)</summary>

```
[TITLE]
;; SWASHES lake-at-rest-immersed — Lake at rest with an immersed bump (SWASHES 3.1.1) — 2D strip 25x2 (edge ~1 m) for solver 2d-conv-o2

[OPTIONS]
FLOW_UNITS           CMS
INFILTRATION         HORTON
FLOW_ROUTING         DYNWAVE
LINK_OFFSETS         DEPTH
MIN_SLOPE            0
ALLOW_PONDING        NO
SKIP_STEADY_STATE    NO
THREADS              3
START_DATE           01/01/2026
START_TIME           00:00:00
REPORT_START_DATE    01/01/2026
REPORT_START_TIME    00:00:00
END_DATE             01/01/2026
END_TIME             0:03:20
REPORT_STEP          0:00:01
WET_STEP             0:00:01
DRY_STEP             0:00:01
ROUTING_STEP         1

[JUNCTIONS]
JD1     0     10        0          0         0

[OUTFALLS]
OD1     0     FREE          NO

[CONDUITS]
CD1     JD1   OD1  100     0.01   0   0   0

[XSECTIONS]
CD1     CIRCULAR  1.0    0      0      0      1

[COORDINATES]
JD1     -5.0   -5.0
OD1     -6.0   -5.0

[2D_OPTIONS]
INTEGRATOR             EXPLICIT
CFL_NUMBER             0.5
REPORT_2D              NO
OUTPUT_FILE            surface.h5
MAX_TIMESTEP           1.0
RAINFALL_MODE          NONE
MOMENTUM_EQUATION      FULL_SWE
RECONSTRUCTION_ORDER   2
LTS_TIERS              1
OUTPUT_PRECISION       FLOAT64

[2D_VERTICES]
;; UNITS: SI (m)
;;X  Y  Z
0 0 0
1 0 0
2 0 0
3 0 0
4 0 0
5 0 0
6 0 0
7 0 0
8 0 0
9 0 0
10 0 0
11 0 0
12 0 0
13 0 0
14 0 0
15 0 0
16 0 0
17 0 0
18 0 0
19 0 0
20 0 0
21 0 0
22 0 0
23 0 0
24 0 0
25 0 0
0 1 0
1 1 0
2 1 0
3 1 0
4 1 0
5 1 0
6 1 0
7 1 0
8 1 0
9 1 0
10 1 0
11 1 0
12 1 0
13 1 0
14 1 0
15 1 0
16 1 0
17 1 0
18 1 0
19 1 0
20 1 0
21 1 0
22 1 0
23 1 0
24 1 0
25 1 0
0 2 0
1 2 0
2 2 0
3 2 0
4 2 0
5 2 0
6 2 0
7 2 0
8 2 0
9 2 0
10 2 0
11 2 0
12 2 0
13 2 0
14 2 0
15 2 0
16 2 0
17 2 0
18 2 0
19 2 0
20 2 0
21 2 0
22 2 0
23 2 0
24 2 0
25 2 0

[2D_TRIANGLES]
;;V1 V2 V3 MANNINGS_N INIT_DEPTH
0 1 27 1e-08 0.5
0 27 26 1e-08 0.5
1 2 27 1e-08 0.5
2 28 27 1e-08 0.5
2 3 29 1e-08 0.5
2 29 28 1e-08 0.5
3 4 29 1e-08 0.5
4 30 29 1e-08 0.5
4 5 31 1e-08 0.5
4 31 30 1e-08 0.5
5 6 31 1e-08 0.5
6 32 31 1e-08 0.5
6 7 33 1e-08 0.5
6 33 32 1e-08 0.5
7 8 33 1e-08 0.5
8 34 33 1e-08 0.5
8 9 35 1e-08 0.5
8 35 34 1e-08 0.5
9 10 35 1e-08 0.5
10 36 35 1e-08 0.5
10 11 37 1e-08 0.5
10 37 36 1e-08 0.5
11 12 37 1e-08 0.5
12 38 37 1e-08 0.5
12 13 39 1e-08 0.5
12 39 38 1e-08 0.5
13 14 39 1e-08 0.5
14 40 39 1e-08 0.5
14 15 41 1e-08 0.5
14 41 40 1e-08 0.5
15 16 41 1e-08 0.5
16 42 41 1e-08 0.5
16 17 43 1e-08 0.5
16 43 42 1e-08 0.5
17 18 43 1e-08 0.5
18 44 43 1e-08 0.5
18 19 45 1e-08 0.5
18 45 44 1e-08 0.5
19 20 45 1e-08 0.5
20 46 45 1e-08 0.5
20 21 47 1e-08 0.5
20 47 46 1e-08 0.5
21 22 47 1e-08 0.5
22 48 47 1e-08 0.5
22 23 49 1e-08 0.5
22 49 48 1e-08 0.5
23 24 49 1e-08 0.5
24 50 49 1e-08 0.5
24 25 51 1e-08 0.5
24 51 50 1e-08 0.5
26 27 52 1e-08 0.5
27 53 52 1e-08 0.5
27 28 54 1e-08 0.5
27 54 53 1e-08 0.5
28 29 54 1e-08 0.5
29 55 54 1e-08 0.5
29 30 56 1e-08 0.5
29 56 55 1e-08 0.5
30 31 56 1e-08 0.5
31 57 56 1e-08 0.5
31 32 58 1e-08 0.5
31 58 57 1e-08 0.5
32 33 58 1e-08 0.5
33 59 58 1e-08 0.5
33 34 60 1e-08 0.5
33 60 59 1e-08 0.5
34 35 60 1e-08 0.5
35 61 60 1e-08 0.5
35 36 62 1e-08 0.5
35 62 61 1e-08 0.5
36 37 62 1e-08 0.5
37 63 62 1e-08 0.5
37 38 64 1e-08 0.5
37 64 63 1e-08 0.5
38 39 64 1e-08 0.5
39 65 64 1e-08 0.5
39 40 66 1e-08 0.5
39 66 65 1e-08 0.5
40 41 66 1e-08 0.5
41 67 66 1e-08 0.5
41 42 68 1e-08 0.5
41 68 67 1e-08 0.5
42 43 68 1e-08 0.5
43 69 68 1e-08 0.5
43 44 70 1e-08 0.5
43 70 69 1e-08 0.5
44 45 70 1e-08 0.5
45 71 70 1e-08 0.5
45 46 72 1e-08 0.5
45 72 71 1e-08 0.5
46 47 72 1e-08 0.5
47 73 72 1e-08 0.5
47 48 74 1e-08 0.5
47 74 73 1e-08 0.5
48 49 74 1e-08 0.5
49 75 74 1e-08 0.5
49 50 76 1e-08 0.5
49 76 75 1e-08 0.5
50 51 76 1e-08 0.5
51 77 76 1e-08 0.5
```

</details>
