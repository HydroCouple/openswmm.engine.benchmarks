# 2D analytic convergence study (brief Y1)

Everything below is **measured** unless marked *estimated*. All numbers come from the files in this folder:
`errors.csv` (one row per case x scheme x level x time x variable x mask x norm), `orders.csv`, `functionals.csv`,
`functionals_gci.csv`, `lake_rest.csv`, `runs.csv`, `sampson_shoreline_error_vs_time.csv/.png`, `loglog_<case>.png`,
and the per-level kept artefacts under `levels/` (see "What is committed"). Driver: `swasheslib/convergence2d.py`
(`python run_swashes.py convergence-2d run|analyze`). Status: revised after an independent review; the whole matrix was
rerun with the corrected deck settings below.

## Setup

- Engine: OpenSWMM `swmm6_rel` at **fdef8d32** (Release build from the Y0 task). This is **not** the branch tip
  (`origin/swmm6_rel` has since moved to 60318312); nothing here says anything about the tip. Every engine claim below is
  for fdef8d32 only.
- Machine: Intel i5-1038NG7, 3 solver threads (`THREADS 3`), `OPENSWMM_2D_BACKEND=cpu`, one run at a time under
  `caffeinate -i nice -n 10`. Total engine wall time of the 42 convergence runs: **89 s** (sum of `wall_s` in `runs.csv`;
  the largest was sampson-canal-2d o2 nx=360, 33 s). No level approached the 30 min cap; nothing is deferred to R2.
- Meshes: **triangles only** (gen2d union-jack). Quad and mixed meshes are **not run**: `gen2d.py` cannot generate them
  and it was deliberately not extended. The number of strip rows scales with nx (`strip_rows` in `runs.csv`: 2, 4, 8 rows for
  lake-at-rest and Sampson, 10/20/40 for the dam breaks), so the refinement is two-dimensional, not only along the flow.
- Schemes: `MOMENTUM_EQUATION FULL_SWE` written explicitly; `LTS_TIERS 1` (global dt) in both; `o1` =
  `RECONSTRUCTION_ORDER 1`, `o2` = `RECONSTRUCTION_ORDER 2` (limited reconstruction and SSP-RK2). **CFL_NUMBER 0.5**,
  the generator default; the engine's Chapter 7 order-2 example fragment uses **0.4** (`Chapter7-TwoDimensionalCpu.md` line 32),
  and the engine clamps only CFL > 0.5 (`ExplicitInertialSolver.cpp:287-296`). This matters for Finding 2. CFL and LTS
  notices go to **stderr**, not the `.rpt`; stderr was captured per level (`levels/*/*/engine_stderr.txt`, all empty) and the
  `.rpt` files (kept as `model_rpt.txt`) contain no CFL message either, so nothing was adjusted.
- Deck settings that differ from the suite's default decks (all in the driver; `gen2d.py` keeps its defaults and only gained two
  optional format arguments): INIT_DEPTH and vertex z written with **17 significant digits** (the default `.6g` / `.8g` leaves the
  initial state off the discrete rest state by up to about 5e-7 m on the bump -- the reviewer's estimate from the 6-digit rounding, which I did not measure separately -- and
  this, not the engine, seeded the ~1e-7 m values in the first version of this report); `[2D_OPTIONS] OUTPUT_PRECISION FLOAT64` (default FLOAT32); sub-second report steps as `H:MM:SS.ss` (Finding 1).
- Levels (ratio 2): lake-at-rest nx 25/50/100 (dx 1, 0.5, 0.25 m); Thacker nx 40/80/160 (dx 0.1/0.05/0.025 m);
  Ritter and Stoker nx 100/200/400 (dx 0.1/0.05/0.025 m, strip 1 m wide); Sampson nx 90/180/360 (dx 100/50/25 m).
  **Only three levels per case.**
- Run length: Ritter, Stoker, Thacker runs end at the last compare time (4 s planar, 6 s radial, 6 s dam breaks) instead of the
  case's longer `t_end`; lake-at-rest and Sampson use the case `t_end`.

## Method

- **h = dx = L/nx** (horizontal triangle edge).
- Errors are **absolute**, cell-wise, cell-area-weighted (all triangles have the same area dx*dy/2): L1 = sum A|e| (an **area
  integral**: m^3 for h and eta), L2 = sqrt(sum A e^2), Linf = max|e| (m). Also reported in `errors.csv` (norms `L1_over_A`,
  `L2_over_sqrtA`): L1/A_domain and L2/sqrt(A_domain), in metres.
- **Analytic value per cell = point value at the cell centroid.** The engine's value is a cell mean; for smooth fields the two
  differ by O(h^2), so this cannot cap the observable order below 2 but can add an O(h^2) floor; at wet/dry fronts and shocks the
  difference is O(h) in the straddling cells. **Bed:** the engine's discrete cell bed (`Mesh2_face_z`); the analytic depth is
  h_an + (z_an(centroid) - z_cell) where analytic-wet. `h_abed` (analytic bed) is in `errors.csv` for sensitivity.
- **Masks:** `all` (every cell), `awet` (analytic depth > 0) and `interior` (Thacker, Sampson, Ritter): analytic-wet cells whose disc
  of radius 3 dx around the centroid is entirely analytic-wet, so shoreline/front-limited error can be separated from interior
  error. For Thacker and Sampson the interior mask removes the shoreline band; for Ritter only the tip.
- **Output time:** closest frame; largest |t_out - t_compare| over all 42 runs: 5.4e-07 s. No interpolation.
- **Observed order** p = ln(e_coarse/e_fine)/ln 2 for each consecutive pair; **3-level (Richardson) order**
  p = ln((e3-e2)/(e2-e1))/ln r where the error sequence is strictly decreasing, and the **Richardson-extrapolated error**
  e_ext = e1 - (e2-e1)/(r^p - 1). "n/a" means non-monotone, or p <= 0, or e_ext <= 0 (an extrapolation of an absolute error below
  zero is not meaningful). No order is required or assumed.
- **GCI is not reported for error norms.** Applied to an error norm, Roache's asymptotic check reduces to e_fine/e_mid and GCI_fine
  to 1.25(1 - e_ext/e_fine), so neither is reported; GCI is given for solution functionals only (below). For a functional the same
  check with the *observed* p is f_fine/f_mid, i.e. also trivial, so the asymptotic ratio is reported with the *formal* order of the
  scheme (p = 1 for o1, 2 for o2); the GCI itself (Fs = 1.25) is given with the observed p (where the 3-level difference sequence is
  monotone and p > 0) and with the formal p, in the units of the functional.
- **Solution functionals:** Sampson shoreline position (left/right, 0.1 m depth contour of the column-mean depth) at each compare
  time; Ritter front position (right-most 5e-4 m contour of the column-mean depth, 10 % of the 5 mm left depth); Thacker wet region:
  equivalent radius sqrt(A_wet/pi) with wet = depth > 1e-3 m (10 x DRY_DEPTH) and, for the planar case, the wet-area centroid (x, y),
  which moves along the orbit (this stands in for "shoreline extent along the motion axis", which is ambiguous for an orbiting
  disc). Exact values use the same definition on the analytic solution.

## Results: depth h at the last compare time, all cells

(L1 in m^3, L2 in m^2.5, Linf in m. L1/A and L2/sqrt(A) in metres are in `errors.csv`, e.g. Thacker-radial o2 finest L1/A = 3.2e-4 m,
Sampson o1 finest L1/A = 0.11 m. The dam-break errors are sub-millimetre to millimetre: the step is 5 mm.)

| case | scheme | norm | e coarse | e mid | e fine | p coarse-mid | p mid-fine | 3-level p | Richardson e_ext | note |
|---|---|---|---|---|---|---|---|---|---|---|
| thacker-planar-2d (t=4) | o1 | L1 | 0.0478 | 0.0263 | 0.0135 | 0.86 | 0.96 | 0.757 | n/a | e_ext < 0 |
| thacker-planar-2d (t=4) | o1 | L2 | 0.0283 | 0.0159 | 0.00834 | 0.83 | 0.93 | 0.696 | n/a | e_ext < 0 |
| thacker-planar-2d (t=4) | o1 | Linf | 0.0331 | 0.0202 | 0.0112 | 0.71 | 0.86 | 0.505 | n/a | e_ext < 0 |
| thacker-planar-2d (t=4) | o2 | L1 | 0.0116 | 0.00526 | 0.00297 | 1.14 | 0.82 | 1.47 | 0.00167 |  |
| thacker-planar-2d (t=4) | o2 | L2 | 0.00715 | 0.00341 | 0.00189 | 1.07 | 0.85 | 1.3 | 0.000858 |  |
| thacker-planar-2d (t=4) | o2 | Linf | 0.0142 | 0.00847 | 0.00551 | 0.75 | 0.62 | 0.962 | 0.00238 |  |
| thacker-radial-2d (t=6) | o1 | L1 | 0.0358 | 0.0217 | 0.00849 | 0.72 | 1.35 | 0.0962 | n/a | e_ext < 0 |
| thacker-radial-2d (t=6) | o1 | L2 | 0.0207 | 0.0123 | 0.00473 | 0.75 | 1.38 | 0.133 | n/a | e_ext < 0 |
| thacker-radial-2d (t=6) | o1 | Linf | 0.0202 | 0.012 | 0.00388 | 0.74 | 1.63 | -0.00803 | n/a | p <= 0 |
| thacker-radial-2d (t=6) | o2 | L1 | 0.0236 | 0.0117 | 0.00517 | 1.01 | 1.18 | 0.855 | n/a | e_ext < 0 |
| thacker-radial-2d (t=6) | o2 | L2 | 0.0136 | 0.00642 | 0.0027 | 1.08 | 1.25 | 0.952 | n/a | e_ext < 0 |
| thacker-radial-2d (t=6) | o2 | Linf | 0.0135 | 0.00613 | 0.00333 | 1.14 | 0.88 | 1.4 | 0.00162 |  |
| ritter-dry-dam-break (t=6) | o1 | L1 | 0.000536 | 0.000421 | 0.000353 | 0.35 | 0.26 | 0.734 | 0.000249 |  |
| ritter-dry-dam-break (t=6) | o1 | L2 | 0.000307 | 0.000267 | 0.000254 | 0.20 | 0.07 | 1.66 | 0.000249 |  |
| ritter-dry-dam-break (t=6) | o1 | Linf | 0.000345 | 0.000333 | 0.000364 | 0.05 | -0.13 | n/a | n/a | non-monotone |
| ritter-dry-dam-break (t=6) | o2 | L1 | 0.000339 | 0.000299 | 0.000281 | 0.18 | 0.09 | 1.07 | 0.000263 |  |
| ritter-dry-dam-break (t=6) | o2 | L2 | 0.000238 | 0.000243 | 0.00025 | -0.03 | -0.04 | n/a | n/a | non-monotone |
| ritter-dry-dam-break (t=6) | o2 | Linf | 0.000724 | 0.000767 | 0.000796 | -0.08 | -0.05 | n/a | n/a | non-monotone |
| stoker-wet-dam-break (t=6) | o1 | L1 | 0.000381 | 0.000221 | 0.000128 | 0.79 | 0.79 | 0.787 | n/a | e_ext < 0 |
| stoker-wet-dam-break (t=6) | o1 | L2 | 0.000316 | 0.000211 | 0.000145 | 0.59 | 0.53 | 0.692 | 3.95e-05 |  |
| stoker-wet-dam-break (t=6) | o1 | Linf | 0.000745 | 0.000703 | 0.000745 | 0.08 | -0.08 | n/a | n/a | non-monotone |
| stoker-wet-dam-break (t=6) | o2 | L1 | 0.000158 | 7.78e-05 | 3.62e-05 | 1.02 | 1.10 | 0.95 | n/a | e_ext < 0 |
| stoker-wet-dam-break (t=6) | o2 | L2 | 0.000185 | 0.000134 | 7.89e-05 | 0.46 | 0.76 | -0.123 | n/a | p <= 0 |
| stoker-wet-dam-break (t=6) | o2 | Linf | 0.000692 | 0.000768 | 0.000679 | -0.15 | 0.18 | n/a | n/a | non-monotone |
| sampson-canal-2d (t=3000) | o1 | L1 | 6.34e+05 | 3.64e+05 | 1.95e+05 | 0.80 | 0.90 | 0.677 | n/a | e_ext < 0 |
| sampson-canal-2d (t=3000) | o1 | L2 | 652 | 381 | 209 | 0.78 | 0.87 | 0.657 | n/a | e_ext < 0 |
| sampson-canal-2d (t=3000) | o1 | Linf | 1.23 | 0.745 | 0.436 | 0.72 | 0.77 | 0.642 | n/a | e_ext < 0 |
| sampson-canal-2d (t=3000) | o2 | L1 | 1.03e+06 | 1.07e+06 | 8.27e+05 | -0.06 | 0.37 | n/a | n/a | non-monotone |
| sampson-canal-2d (t=3000) | o2 | L2 | 985 | 1.12e+03 | 1.1e+03 | -0.18 | 0.02 | n/a | n/a | non-monotone |
| sampson-canal-2d (t=3000) | o2 | Linf | 2.89 | 7.1 | 25 | -1.30 | -1.82 | n/a | n/a | non-monotone |

### Interior mask (cells farther than 3 dx from the analytic shoreline / front)

| case | scheme | norm | e coarse | e mid | e fine | p coarse-mid | p mid-fine | 3-level p | Richardson e_ext | note |
|---|---|---|---|---|---|---|---|---|---|---|
| thacker-planar-2d (t=4) | o1 | L1 | 0.0154 | 0.0148 | 0.00982 | 0.06 | 0.59 | -2.99 | n/a | p <= 0 |
| thacker-planar-2d (t=4) | o1 | L2 | 0.0145 | 0.0114 | 0.00699 | 0.35 | 0.70 | -0.473 | n/a | p <= 0 |
| thacker-planar-2d (t=4) | o1 | Linf | 0.0261 | 0.0165 | 0.0107 | 0.66 | 0.62 | 0.726 | 0.00186 |  |
| thacker-planar-2d (t=4) | o2 | L1 | 0.00283 | 0.00236 | 0.00182 | 0.26 | 0.38 | -0.206 | n/a | p <= 0 |
| thacker-planar-2d (t=4) | o2 | L2 | 0.00278 | 0.00201 | 0.00143 | 0.47 | 0.49 | 0.413 | n/a | e_ext < 0 |
| thacker-planar-2d (t=4) | o2 | Linf | 0.0109 | 0.00847 | 0.00538 | 0.37 | 0.66 | -0.327 | n/a | p <= 0 |
| thacker-radial-2d (t=6) | o1 | L1 | 0.0195 | 0.0159 | 0.00768 | 0.30 | 1.05 | -1.17 | n/a | p <= 0 |
| thacker-radial-2d (t=6) | o1 | L2 | 0.0159 | 0.0106 | 0.00455 | 0.59 | 1.22 | -0.187 | n/a | p <= 0 |
| thacker-radial-2d (t=6) | o1 | Linf | 0.0202 | 0.012 | 0.00388 | 0.74 | 1.63 | -0.00803 | n/a | p <= 0 |
| thacker-radial-2d (t=6) | o2 | L1 | 0.0131 | 0.00784 | 0.00391 | 0.74 | 1.00 | 0.415 | n/a | e_ext < 0 |
| thacker-radial-2d (t=6) | o2 | L2 | 0.0106 | 0.00513 | 0.00229 | 1.05 | 1.16 | 0.951 | n/a | e_ext < 0 |
| thacker-radial-2d (t=6) | o2 | Linf | 0.0135 | 0.0057 | 0.00264 | 1.25 | 1.11 | 1.35 | 0.000674 |  |
| ritter-dry-dam-break (t=6) | o1 | L1 | 0.000532 | 0.000421 | 0.000353 | 0.34 | 0.26 | 0.707 | 0.000244 |  |
| ritter-dry-dam-break (t=6) | o1 | L2 | 0.000307 | 0.000267 | 0.000254 | 0.20 | 0.07 | 1.66 | 0.000249 |  |
| ritter-dry-dam-break (t=6) | o1 | Linf | 0.000345 | 0.000333 | 0.000364 | 0.05 | -0.13 | n/a | n/a | non-monotone |
| ritter-dry-dam-break (t=6) | o2 | L1 | 0.000336 | 0.000299 | 0.000281 | 0.17 | 0.09 | 0.993 | 0.000262 |  |
| ritter-dry-dam-break (t=6) | o2 | L2 | 0.000237 | 0.000243 | 0.00025 | -0.03 | -0.04 | n/a | n/a | non-monotone |
| ritter-dry-dam-break (t=6) | o2 | Linf | 0.000724 | 0.000767 | 0.000796 | -0.08 | -0.05 | n/a | n/a | non-monotone |
| sampson-canal-2d (t=3000) | o1 | L1 | 4.91e+05 | 3.17e+05 | 1.8e+05 | 0.63 | 0.81 | 0.361 | n/a | e_ext < 0 |
| sampson-canal-2d (t=3000) | o1 | L2 | 549 | 346 | 197 | 0.67 | 0.81 | 0.46 | n/a | e_ext < 0 |
| sampson-canal-2d (t=3000) | o1 | Linf | 1.02 | 0.659 | 0.426 | 0.63 | 0.63 | 0.623 | n/a | e_ext < 0 |
| sampson-canal-2d (t=3000) | o2 | L1 | 7.39e+05 | 9.95e+05 | 7.59e+05 | -0.43 | 0.39 | n/a | n/a | non-monotone |
| sampson-canal-2d (t=3000) | o2 | L2 | 782 | 1.09e+03 | 1.07e+03 | -0.49 | 0.03 | n/a | n/a | non-monotone |
| sampson-canal-2d (t=3000) | o2 | Linf | 1.19 | 7.1 | 25 | -2.58 | -1.82 | n/a | n/a | non-monotone |

### Commentary (per case; what was observed)

- **Thacker planar (t = 4 s).** o1: p = 0.86/0.96 (L1), 0.83/0.94 (L2), 0.71/0.86 (Linf); o2: 1.14/0.83 (L1), 1.07/0.85 (L2), 0.75/0.62
  (Linf), 3-level p 1.47/1.30/0.96. **Not second order for o2, and not shoreline-limited alone**: on the interior mask the o2 pair
  orders are lower (L1 0.26/0.38 with a negative 3-level p; L2 0.47/0.49), so the interior error itself converges slowly (an
  oscillating, moving-front problem; phase error and the first-order shoreline fallback both act and I did not separate them). o2 is
  4.1x, 5.0x, 4.6x smaller than o1 in L1 at the three levels.
- **Thacker radial (t = 6 s).** o1: p = 0.72/1.35 (L1), 0.75/1.38 (L2), 0.74/1.63 (Linf): the pair orders rise; the 3-level order is 0.10 (L1),
  0.13 (L2) and undefined for Linf, i.e. no clean asymptotic behaviour on these meshes. o2: 1.01/1.18 (L1), 1.08/1.25 (L2), 1.14/0.88 (Linf);
  interior L2 1.05/1.16 and Linf 1.25/1.11. Close to first order, possibly rising towards but not reaching two. o2/o1 L1 ratio 1.5x, 1.9x, 1.6x
  (L1 improvement factors 1.5-1.9x).
- **Stoker (wet dam break, shock, t = 6 s).** o1: L1 p = 0.79/0.79, L2 0.59/0.54, Linf non-monotone (the discontinuity error stays about 7e-4 m,
  15 % of the 5 mm step). o2: L1 1.02/1.10, L2 0.46/0.76, Linf non-monotone. An L1 order near 1 is the expected shock-limited value.
  o2/o1 L1 ratio 2.4x, 2.8x, 3.5x.
- **Ritter (dry dam break, t = 6 s).** The errors **barely decrease**: o1 L1 p = 0.35/0.26, L2 0.20/0.07, Linf non-monotone; o2 L1 0.18/0.09, L2 and
  Linf negative (error grows slightly with refinement). The Richardson-extrapolated L1 error is 2.5e-4 (o1) and 2.6e-4 (o2), about 70-95 % of the
  finest-level error: most of the error is not removed by refinement at these levels. **Front position:** the suite's own `front_err_dx` metric
  is 8/19/37 cells (o1) and 8/18/36 cells (o2) at nx 100/200/400, i.e. **about 0.8-0.95 m at every level** (dx = 0.1/0.05/0.025 m), not decreasing:
  observed order of that front-position error is about 0. (My own 5e-4 m front contour is displaced less, |error| 0.005-0.19 m in the functional table; the
  suite metric thresholds at 1e-3 of the maximum reference depth, so it reads the thin leading edge. I did not test that explanation.) I did not attribute the error floor to a mechanism.
  o2/o1 L1 ratio 1.6x, 1.4x, 1.3x; o2 is *worse* in Linf (0.43-0.48x).
- **Sampson (km-scale canal, tau = 0 limit, t = 3000 s).** o1: L1 p = 0.80/0.90, L2 0.78/0.87, Linf 0.72/0.77 (3-level p 0.64-0.68); interior L1 0.63/0.81,
  Linf 0.63/0.63. **o2 does not converge**: L1 1.03e6/1.07e6/8.3e5 m^3, Linf eta 2.9, 7.1, 25 m (grows with refinement). o2/o1 L1 ratio 0.62, 0.34, 0.24
  (o2 worse). See Finding 3.
- **Overall:** no case reaches second order for o2 in any norm on any mask; no order was required. "o2 better than o1" holds for Thacker (L1: 1.5-1.9x radial,
  4.1-5.0x planar) and Stoker (2.4-3.5x), is marginal for Ritter L1, and reverses for Ritter Linf and for Sampson.

## Solution functionals and Roache GCI (Fs = 1.25)

Values at the three levels (coarse / mid / fine), the exact value (same definition), the Richardson-extrapolated value, and GCI_fine as an absolute
uncertainty in the unit of the functional (metres for positions and radii). "n/a" = non-monotone difference sequence or p <= 0.

| case | scheme | t (s) | functional | f coarse | f mid | f fine | exact | f_fine - exact | p (3-level) | Richardson f_ext | GCI_fine, observed p | GCI_fine, formal p | asym. ratio, formal p | note |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ritter-dry-dam-break | o1 | 2 | front_x_5e-4m | 5.46 | 5.43 | 5.41 | 5.47 | -0.0552 | 0.543 | 5.37 | 0.0532 | 0.0243 | 0.726 |  |
| ritter-dry-dam-break | o1 | 4 | front_x_5e-4m | 5.94 | 5.92 | 5.93 | 5.93 | -0.00494 | n/a | n/a | n/a | 0.00188 | 4.25 | non-monotone |
| ritter-dry-dam-break | o1 | 6 | front_x_5e-4m | 6.5 | 6.54 | 6.57 | 6.4 | 0.171 | 0.868 | 6.6 | 0.0359 | 0.0297 | 0.916 |  |
| ritter-dry-dam-break | o2 | 2 | front_x_5e-4m | 5.46 | 5.45 | 5.43 | 5.47 | -0.0404 | -0.391 | n/a | n/a | 0.00848 | 0.19 | p <= 0 |
| ritter-dry-dam-break | o2 | 4 | front_x_5e-4m | 5.98 | 5.96 | 5.95 | 5.93 | 0.0155 | 0.513 | 5.91 | 0.0449 | 0.00639 | 0.356 |  |
| ritter-dry-dam-break | o2 | 6 | front_x_5e-4m | 6.57 | 6.58 | 6.59 | 6.4 | 0.189 | 1.91 | 6.59 | 0.00192 | 0.00177 | 0.941 |  |
| sampson-canal-2d | o1 | 1000 | shore_left_0.1m | 1.59e+03 | 1.59e+03 | 1.59e+03 | 1.56e+03 | 24.8 | n/a | n/a | n/a | 7.03 | 0.109 | non-monotone |
| sampson-canal-2d | o1 | 1000 | shore_right_0.1m | 7.87e+03 | 7.64e+03 | 7.57e+03 | 7.53e+03 | 36.7 | 1.79 | 7.54e+03 | 34.5 | 85.1 | 1.72 |  |
| sampson-canal-2d | o1 | 2000 | shore_left_0.1m | 2.48e+03 | 2.56e+03 | 2.57e+03 | 2.58e+03 | -8.62 | 1.99 | 2.58e+03 | 7.49 | 22.3 | 2 |  |
| sampson-canal-2d | o1 | 2000 | shore_right_0.1m | 8.43e+03 | 8.49e+03 | 8.52e+03 | 8.55e+03 | -30.3 | 0.966 | 8.55e+03 | 39.4 | 37.6 | 0.98 |  |
| sampson-canal-2d | o1 | 3000 | shore_left_0.1m | 972 | 1.19e+03 | 1.29e+03 | 1.38e+03 | -81.6 | 1.16 | 1.37e+03 | 100 | 125 | 1.21 |  |
| sampson-canal-2d | o1 | 3000 | shore_right_0.1m | 7.2e+03 | 7.25e+03 | 7.28e+03 | 7.35e+03 | -61.2 | 0.834 | 7.33e+03 | 51.2 | 40.1 | 0.895 |  |
| sampson-canal-2d | o2 | 1000 | shore_left_0.1m | 1.48e+03 | 1.1e+03 | 1.27e+03 | 1.56e+03 | -295 | n/a | n/a | n/a | 70.4 | 0.648 | non-monotone |
| sampson-canal-2d | o2 | 1000 | shore_right_0.1m | 8.73e+03 | 8.1e+03 | 7.72e+03 | 7.53e+03 | 190 | 0.757 | 7.18e+03 | 679 | 156 | 0.403 |  |
| sampson-canal-2d | o2 | 2000 | shore_left_0.1m | 2.59e+03 | 2.55e+03 | 2.71e+03 | 2.58e+03 | 133 | n/a | n/a | n/a | 69.4 | 0.0613 | non-monotone |
| sampson-canal-2d | o2 | 2000 | shore_right_0.1m | 8.51e+03 | 8.25e+03 | 8.31e+03 | 8.55e+03 | -241 | n/a | n/a | n/a | 26.3 | 1.05 | non-monotone |
| sampson-canal-2d | o2 | 3000 | shore_left_0.1m | 453 | 1.09e+03 | 1.14e+03 | 1.38e+03 | -236 | 3.56 | 1.14e+03 | 6.18 | 22.3 | 3.1 |  |
| sampson-canal-2d | o2 | 3000 | shore_right_0.1m | 7.33e+03 | 7.56e+03 | 7.45e+03 | 7.35e+03 | 103 | n/a | n/a | n/a | 47 | 0.501 | non-monotone |
| thacker-planar-2d | o1 | 2 | wet_centroid_x | 1.78 | 1.62 | 1.54 | 1.53 | 0.0154 | 1.14 | 1.48 | 0.077 | 0.0929 | 1.05 |  |
| thacker-planar-2d | o1 | 2 | wet_centroid_y | 2.36 | 2.31 | 2.23 | 2.17 | 0.0649 | -0.843 | n/a | n/a | 0.102 | 0.269 | p <= 0 |
| thacker-planar-2d | o1 | 2 | wet_radius_eq_1e-3m | 1.11 | 1.06 | 1.02 | 0.995 | 0.0205 | 0.333 | 0.846 | 0.212 | 0.055 | 0.604 |  |
| thacker-planar-2d | o1 | 4 | wet_centroid_x | 1.98 | 2.21 | 2.32 | 2.39 | -0.0646 | 0.922 | 2.46 | 0.165 | 0.147 | 0.998 |  |
| thacker-planar-2d | o1 | 4 | wet_centroid_y | 1.68 | 1.61 | 1.63 | 1.69 | -0.0591 | n/a | n/a | n/a | 0.025 | 1.92 | non-monotone |
| thacker-planar-2d | o1 | 4 | wet_radius_eq_1e-3m | 1.13 | 1.05 | 1.01 | 0.995 | 0.0193 | 1.08 | 0.981 | 0.0416 | 0.0466 | 1.02 |  |
| thacker-planar-2d | o2 | 2 | wet_centroid_x | 1.65 | 1.56 | 1.53 | 1.53 | 0.00256 | 1.87 | 1.52 | 0.0117 | 0.0104 | 0.9 |  |
| thacker-planar-2d | o2 | 2 | wet_centroid_y | 2.3 | 2.22 | 2.18 | 2.17 | 0.0144 | 0.918 | 2.13 | 0.0588 | 0.0175 | 0.464 |  |
| thacker-planar-2d | o2 | 2 | wet_radius_eq_1e-3m | 1.08 | 1.02 | 0.998 | 0.995 | 0.00334 | 1.21 | 0.98 | 0.0233 | 0.0102 | 0.565 |  |
| thacker-planar-2d | o2 | 4 | wet_centroid_x | 2.19 | 2.32 | 2.37 | 2.39 | -0.0208 | 1.6 | 2.39 | 0.0275 | 0.0186 | 0.772 |  |
| thacker-planar-2d | o2 | 4 | wet_centroid_y | 1.65 | 1.64 | 1.67 | 1.69 | -0.0136 | n/a | n/a | n/a | 0.0151 | 0.0733 | non-monotone |
| thacker-planar-2d | o2 | 4 | wet_radius_eq_1e-3m | 1.1 | 1.02 | 0.997 | 0.995 | 0.00221 | 1.62 | 0.985 | 0.0152 | 0.0105 | 0.75 |  |
| thacker-radial-2d | o1 | 2 | wet_radius_eq_1e-3m | 1.13 | 1.15 | 1.02 | 0.858 | 0.163 | n/a | n/a | n/a | 0.154 | 0.0404 | non-monotone |
| thacker-radial-2d | o1 | 4 | wet_radius_eq_1e-3m | 1.04 | 1.1 | 1.12 | 0.998 | 0.124 | 1.47 | 1.13 | 0.0152 | 0.0269 | 1.41 |  |
| thacker-radial-2d | o1 | 6 | wet_radius_eq_1e-3m | 1.01 | 1.07 | 1.13 | 1.14 | -0.00389 | -0.176 | n/a | n/a | 0.0823 | 0.47 | p <= 0 |
| thacker-radial-2d | o2 | 2 | wet_radius_eq_1e-3m | 1.16 | 0.962 | 0.878 | 0.858 | 0.0192 | 1.19 | 0.812 | 0.0824 | 0.0353 | 0.521 |  |
| thacker-radial-2d | o2 | 4 | wet_radius_eq_1e-3m | 1.13 | 1.09 | 1.01 | 0.998 | 0.0143 | -0.807 | n/a | n/a | 0.0323 | 0.133 | p <= 0 |
| thacker-radial-2d | o2 | 6 | wet_radius_eq_1e-3m | 1.14 | 1.18 | 1.14 | 1.14 | 0.00486 | n/a | n/a | n/a | 0.0161 | 0.257 | non-monotone |

Reading: where monotone the functional errors are first-order-like (observed p mostly 0.5-2); the GCI with the observed p is of the order of the
finest-level error (e.g. Sampson o1 right shoreline at 2000 s: error -30 m, GCI 39 m). Many rows, particularly for o2, are non-monotone, so GCI is not
available there.

## Lake at rest

Both bump cases are closed (walls), the water initialised at the **discrete** rest state eta0 (0.5 m immersed, 0.1 m emerged; 17-digit INIT_DEPTH and
vertex z), float64 output. Maximum |eta - eta0| over wet cells and maximum speed over wet cells:

| case | scheme | nx | max abs eta dev, first frame (m) | max abs eta dev, end (m) | max abs eta dev, any frame (m) | max speed, first frame (m/s) | max speed, end (m/s) | max speed, any frame (m/s) |
|---|---|---|---|---|---|---|---|---|
| lake-at-rest-emerged | o1 | 25 | 0 | 1.39e-17 | 1.39e-17 | 2.45e-16 | 1.23e-16 | 2.78e-16 |
| lake-at-rest-emerged | o1 | 50 | 0 | 1.39e-17 | 1.39e-17 | 3.07e-16 | 1.62e-16 | 4.77e-16 |
| lake-at-rest-emerged | o1 | 100 | 0 | 0 | 1.39e-17 | 3.98e-16 | 1.12e-15 | 1.43e-15 |
| lake-at-rest-emerged | o2 | 25 | 1.11e-16 | 0.029 | 0.029 | 2.77e-15 | 0.535 | 0.535 |
| lake-at-rest-emerged | o2 | 50 | 1.67e-16 | 0.0247 | 0.0247 | 7.88e-15 | 0.251 | 0.352 |
| lake-at-rest-emerged | o2 | 100 | 2.64e-16 | 0.00278 | 0.00278 | 4.54e-15 | 0.0455 | 0.0496 |
| lake-at-rest-immersed | o1 | 25 | 0 | 0 | 0 | 6.79e-16 | 6.51e-16 | 6.93e-16 |
| lake-at-rest-immersed | o1 | 50 | 0 | 5.55e-17 | 1.11e-16 | 4.6e-16 | 8.67e-16 | 1.1e-15 |
| lake-at-rest-immersed | o1 | 100 | 1.11e-16 | 6.11e-16 | 7.77e-16 | 1.7e-15 | 2.24e-14 | 2.24e-14 |
| lake-at-rest-immersed | o2 | 25 | 6.11e-16 | 0.183 | 0.183 | 6.37e-15 | 0.865 | 1.23 |
| lake-at-rest-immersed | o2 | 50 | 6.11e-16 | 0.176 | 0.176 | 4.6e-15 | 0.684 | 0.859 |
| lake-at-rest-immersed | o2 | 100 | 2.44e-15 | 0.0826 | 0.0826 | 5.4e-14 | 0.466 | 0.612 |

**Criterion (fixed before reading the verdict): "at rest to machine precision" = max |eta - eta0| <= 1e-12 m and max speed <= 1e-12 m/s over every output frame.**

- **o1: MET on both bump cases at all three resolutions** (max eta deviation <= 7.8e-16 m; max speed <= 2.2e-14 m/s). The first version of this report called this
  "undetermined at output precision"; that was caused by the deck (INIT_DEPTH `.6g`: the start state was off rest by up to ~5e-7 m, which gave ~1e-7 m and ~1e-8 m/s)
  and by float32 output, which limits eta (about 6e-8) but not speeds. With 17-digit decks and float64 output the o1 values are at rounding level. Flat bed, o1: exactly 0 (met).
- **o2: NOT MET on all meshes** (final eta deviation 2.8e-3 to 0.18 m, speeds up to 1.2 m/s in any frame); see Finding 2.

## Sampson-Easton-Singh frictional canal

- **Source:** J. Sampson, A. Easton, M. Singh, ANZIAM J. 47 (EMAC2005) C373-C387 (2006), section 4.1 (tau < p), eqs (27)-(29), (34), (42)-(47), (50).
  **Also documented as SWASHES section 4.2.3** "Planar surface in a parabola with friction" (Delestre et al. 2013, arXiv:1110.0288): same a = 3000 m, h0 = 10 m,
  tau = 1e-3 s^-1, B = 5 m/s; SWASHES uses L = 10 000 m and T = 6000 s, here L = 9000 m. Implemented independently from the paper (`swasheslib/analytic.py`:
  `sampson_canal`, `sampson_zeta`, `sampson_shore`; `tau` is a required keyword, there is no default) and cross-checked against the SWASHES section 4.2.3
  formulas, transcribed by hand from the arXiv text, in `test_agrees_with_swashes_4_2_3` (tau = 1e-3 and 0; depth and shoreline agree to 1e-9). The critical and
  over-damped regimes (paper eqs 52-58) are **not implemented**. The text of the paper is not kept in the repository.
- **Geometry:** a parabolic *canal* (bed depends on x only, V = 0), here a 9000 m x 200 m walled strip.
- **Unit tests** (`tests/test_swashes_sampson.py`, 26 tests): PDE residual (continuity and x-momentum by central differences, tau = 1e-3, 0, 4e-3, four times),
  eq (36) for the closed form (45), tau = 0 limit equal to `thacker_planar_1d` (SWASHES 4.2.1) and the paper's frictionless shoreline (26), decay envelope
  exp(-tau t/2), the shoreline function, the SWASHES 4.2.3 cross-check, and that `tau` has no default.
- **Formulation mismatch (tau > 0 NOT scored).** The engine has Manning friction only. Manning was **not** substituted. The scored configuration is the frictionless
  limit (n = 1e-8, gen2d's substitute for n = 0) against the tau = 0 solution (`cases/sampson-canal-2d/reference.csv`). **All shoreline-error-over-time results in this
  report are for the tau = 0 limit only.** The tau = 1e-3 s^-1 solution is `reference_frictional.csv`: formulation mismatch, not scored. The suite matrix has no CellPolicy
  for this case (SKIP), so the existing run/grade path never compares the engine to a tau > 0 reference.
- **Shoreline definitions** (68 frames, every 50 s): primary = 0.1 m contour of the column-mean depth, linear interpolation between column centres; the analytic shoreline is
  taken on the same contour (no threshold bias). Second column = the 1 mm (engine DRY_DEPTH) contour, which **tracks the thin film** the engine leaves behind the retreating
  front. Error = numerical - analytic. Plot: `sampson_shoreline_error_vs_time.png` (top row 0.1 m contour, bottom row 1 mm contour).

  Error (m) over all 68 frames and both banks: max / rms / mean.

| scheme | nx | dx (m) | 0.1 m contour: max / rms / mean error (m) | 1 mm (film) contour: max / rms / mean error (m) |
|---|---|---|---|---|
| o1 | 90 | 100 | 438 / 202 / -29 | 2210 / 1258 / -89 |
| o1 | 180 | 50 | 191 / 89 / -14 | 2178 / 1203 / -71 |
| o1 | 360 | 25 | 93 / 40 / -6 | 2151 / 1239 / -112 |
| o2 | 90 | 100 | 1608 / 403 / -22 | 2319 / 1301 / -95 |
| o2 | 180 | 50 | 585 / 250 / -17 | 2155 / 1230 / -143 |
| o2 | 360 | 25 | 414 / 165 / -13 | 2348 / 1345 / -63 |

  The 0.1 m contour converges for o1 (rms 202, 89, 40 m, order about 1.2) and only slowly for o2 (rms 403, 250, 165 m, order about 0.6). The 1 mm contour sits at rms of
  roughly 1200-1350 m with no convergence for either scheme: the film behind the retreating front extends over kilometres at depths of millimetres to centimetres and does
  not shrink with h. That film is itself a result.
- **Is the flow 1D in y?** max |hv| (error; analytic hv = 0): o1 0.32, 0.17, 0.089 m^2/s (nx 90/180/360; hu is of order 50 m^2/s; converging at about first order); o2 12.4, 85, 391 m^2/s:
  not 1D, growing with refinement.

## Findings (engine / generator behaviour; not fixed)

### Finding 1: sub-second `REPORT_STEP` in gen2d decks collapses surface.h5 to one frame (generator bug; documented legacy parsing)

Evidence (`findings/report_step/`): the suite's own deck for thacker-radial-2d (written by `gen2d.build_inp`, `REPORT_STEP 0.25`, run length 0:00:07):

| deck | frames in surface.h5 | frame times |
|---|---|---|
| `suite_bare_0.25.inp` (as the suite writes it) | **1** | t = 7 s only (end of run) |
| `fixed_0-00-00.25.inp` (`REPORT_STEP 0:00:00.25`) | **28** | 0.25, 0.5, ..., 7.0 s |

The bare-decimal report prints "Report Time Step 00:00:07". Cause: the [OPTIONS] deck parser treats a bare decimal as legacy decimal **hours** (0.25 h = 900 s, clamped to
the run length): `src/engine/input/handlers/OptionsHandler.cpp` lines 539-571 (`legacyTime`, `legacyStepSeconds`; the comment at 543-544 keeps "legacy decimal-hour tokens");
`docs/manuals/engine/sections/Chapter2-InputFileReference.md` line 166 documents REPORT_STEP as HH:MM:SS. `WET_STEP` and `DRY_STEP` go through the same branch. So this is a
generator bug (`gen2d._step` writes the bare form and its docstring says a bare number is accepted as seconds), not an engine defect.

Consequences for the existing suite: with a single frame, `extract.py:116-118` sets `step = 0`, so that t = 7 s frame is labelled t = 0 and `extract_2d_strip` uses it for **every**
compare time (2, 4, 6 s). Therefore the **thacker-radial-2d and thacker-planar-2d baselines are invalid as accuracy measures** (they remain valid as regression pins of whatever that code
path computes); the note in `cases_transient.py` line 291 ("FULL_SWE is further from analytic ... 77.8 % vs 42.9 %") is **unsupported**, because no comparison at the right times was made;
the hydraulics-reference Thacker 2D figures may share the cause (**unverified**). I did **not** change `gen2d._step` or re-pin any baseline (that changes existing suite grades); my
driver rewrites fractional steps to `H:MM:SS.ss` in the deck text (`convergence2d._fix_step`, correct for steps of 60 s and more as well).

**Update 2026-12-01 (fixed after this report was written).** `gen2d._step` now writes fractional steps as `H:MM:SS.ss` and the driver workaround
(`convergence2d._fix_step`) is removed; the 14 level decks kept under `levels/` regenerate byte-identically. The two suite cells (solver `2d-explicit`, nx = 80, engine fdef8d32)
were rerun before and after and re-pinned; evidence in `findings/report_step/regrade.csv`, `regrade/`, script `regrade_thacker.py`:

| case | frames before -> after | analytic L1(h), old (end-of-run frame) | analytic L1(h), fixed (at compare times) | vs old pin, fixed deck | vs new pin |
|---|---|---|---|---|---|
| thacker-radial-2d | 1 -> 28 | 27.1 % | 30.1 % | BASELINE-FAIL (13.6 %) | BASELINE-PASS |
| thacker-planar-2d | 1 -> 52 | 77.8 % | 29.3 % | BASELINE-FAIL (78.8 %) | BASELINE-PASS |

Before the fix, engine fdef8d32 reproduced the existing pins to 1e-9 (BASELINE-PASS), so the old pins were this engine's end-of-run frame. Both cells remain far outside the
5 % analytic tolerance, so both stay `baseline` cells. The "77.8 % vs 42.9 %" FULL_SWE note is withdrawn in `cases_transient.py`. Not updated: `SWASHES_REPORT.md` (needs the
full matrix), the `2d-explicit-adv.csv` pins of the retired solver, and the hydraulics-reference Thacker figures (still unverified).

### Finding 2: RECONSTRUCTION_ORDER 2 does not keep a lake at rest (engine defect within the tested envelope)

Statement the evidence supports: **RECONSTRUCTION_ORDER 2 preserves exact rest data, but perturbations about rest grow on walled union-jack strips 2-8 rows wide. Growth on a flat bed
depends on CFL and strip width and occurs at the documented CFL 0.4; over the bump it occurs even at CFL 0.1.** Classification: an engine defect within the tested configuration envelope
(the engine clamps only CFL > 0.5, `ExplicitInertialSolver.cpp:287-296`; no order-2 CFL limit is documented), tested at fdef8d32 only. The convergence matrix used CFL 0.5 (the generator
default); the Chapter 7 order-2 example uses 0.4.

All runs below: o2, FULL_SWE, LTS_TIERS 1, strip W = 2 m (2 rows at nx = 25) unless stated, 17-digit decks, float64 output, t = 200 s unless stated. Cells: max |eta - eta0| (m) / max speed (m/s).

**Matrix (flat vs bump, o1 vs o2, nx 25 and 100, CFL 0.5)** (`findings/lake_o2_checks.csv`):

| bed | scheme | nx | t=1 s | t=10 s | t=100 s | t=200 s |
|---|---|---|---|---|---|---|
| flat | o1 | 25 | 0.0e+00 / 0.0e+00 | 0.0e+00 / 6.9e-17 | 0.0e+00 / 4.9e-17 | 0.0e+00 / 3.9e-17 |
| flat | o1 | 100 | 0.0e+00 / 0.0e+00 | 0.0e+00 / 7.9e-17 | 0.0e+00 / 3.9e-17 | 0.0e+00 / 3.9e-17 |
| flat | o2 | 25 | 0.0e+00 / 0.0e+00 | 0.0e+00 / 6.9e-17 | 1.5e-01 / 7.3e-01 | 1.9e-01 / 1.3e+00 |
| flat | o2 | 100 | 0.0e+00 / 0.0e+00 | 9.6e-15 / 2.9e-14 | 2.5e-02 / 3.3e-01 | 8.2e-02 / 5.7e-01 |
| immersed | o1 | 25 | 5.6e-17 / 5.9e-16 | 0.0e+00 / 6.6e-16 | 0.0e+00 / 6.5e-16 | 0.0e+00 / 6.5e-16 |
| immersed | o1 | 100 | 5.6e-17 / 7.6e-16 | 1.1e-16 / 1.7e-15 | 6.7e-16 / 1.2e-14 | 6.1e-16 / 2.2e-14 |
| immersed | o2 | 25 | 2.2e-16 / 3.0e-15 | 2.8e-15 / 1.6e-14 | 9.1e-02 / 1.1e+00 | 1.8e-01 / 8.6e-01 |
| immersed | o2 | 100 | 7.2e-16 / 4.0e-15 | 4.1e-14 / 8.3e-13 | 2.2e-02 / 2.8e-01 | 8.3e-02 / 4.7e-01 |

**Follow-ups at nx = 25** (`findings/o2_cfl_sensitivity/results_followups.csv`):

| run | bed | CFL | env | t=10 s | t=100 s | t=200 s | t=1000 s | first t with dev > 1e-8 m | first t with dev > 1e-3 m |
|---|---|---|---|---|---|---|---|---|---|
| flat_cfl0.5_base | flat | 0.5 | - | 0.0e+00 / 6.9e-17 | 1.5e-01 / 7.3e-01 | 1.9e-01 / 1.3e+00 | - | 53 | 75 |
| flat_cfl0.5_muscloff | flat | 0.5 | OPENSWMM_2D_MUSCL_OFF | 0.0e+00 / 6.9e-17 | 0.0e+00 / 8.8e-17 | 0.0e+00 / 8.8e-17 | - | none | none |
| immersed_cfl0.5_base | immersed | 0.5 | - | 2.8e-15 / 1.6e-14 | 9.1e-02 / 1.1e+00 | 1.8e-01 / 8.6e-01 | - | 41 | 62 |
| immersed_cfl0.5_muscloff | immersed | 0.5 | OPENSWMM_2D_MUSCL_OFF | 0.0e+00 / 6.6e-16 | 0.0e+00 / 6.5e-16 | 0.0e+00 / 6.7e-16 | - | none | none |
| immersed_cfl0.4 | immersed | 0.4 | - | 2.4e-15 / 4.6e-14 | 1.5e-01 / 1.1e+00 | 1.9e-01 / 1.1e+00 | - | 44 | 66 |
| immersed_cfl0.25 | immersed | 0.25 | - | 2.2e-15 / 1.7e-14 | 1.3e-01 / 1.2e+00 | 1.8e-01 / 1.3e+00 | - | 52 | 76 |
| immersed_cfl0.1 | immersed | 0.1 | - | 5.6e-16 / 5.6e-15 | 2.8e-07 / 1.4e-06 | 2.1e-01 / 1.2e+00 | - | 94 | 120 |
| flat_cfl0.1_1000s | flat | 0.1 | - | 0.0e+00 / 2.9e-15 | 0.0e+00 / 2.9e-15 | 0.0e+00 / 2.9e-15 | 0.0e+00 / 2.9e-15 | none | none |

Earlier CFL / strip-width runs (`findings/o2_cfl_sensitivity/results.csv`, `results_extra.csv`; default FLOAT32 and `.6g` decks): flat bed, CFL 0.4 and 0.25 grew by 100 s and 200 s respectively; flat
CFL 0.1 did not grow in 200 s; **a 10 m wide strip (10 rows) at CFL 0.5 grew much later** (6e-13 at 100 s, 1.5e-7 m at 200 s); the bump grew at CFL 0.1. Those runs started from the `.6g`
initial state; the immersed CFL 0.1 case grew faster there (0.093 m at 100 s) than in the corrected rerun above (2.7e-7 m at 100 s, 0.21 m at 200 s): the offset start state shortens the time to
visible growth but is not the cause.

What it shows:

- **Rest is exact at the start and the growth looks exponential:** the bump at CFL 0.1 goes 5.6e-16 (10 s), 2.7e-7 (100 s), 0.21 m (200 s); it first exceeds 1e-8 m at 94 s (CFL 0.5: 41 s; 0.4: 44 s;
  0.25: 52 s; flat bed at CFL 0.5: 53 s). Lower CFL **delays** the onset (94 s vs 41 s) but does not prevent it on the bump.
- **MUSCL off keeps rest exactly** (`OPENSWMM_2D_MUSCL_OFF=1`: reconstruction disabled, SSP-RK2 kept; `ExplicitInertialSolver.cpp:2057`, `:2617`): flat bed 0 m / 8.8e-17 m/s and bump 0 m / 6.7e-16 m/s
  over 200 s at CFL 0.5, against 0.19 m and 0.18 m with reconstruction. So the growth sits in the **reconstruction / limiter / wall-face path, not in the RK2 stage handling**.
- **Flat bed, CFL 0.1: no growth to 1000 s** (eta deviation exactly 0, speeds 2.9e-15 m/s, 152 000 internal steps): on a flat bed the lowest CFL tested is stable over five times the window in which
  CFL 0.5 grows. The bump is **not** cured by CFL 0.1.
- **Strip width:** with 10 rows (CFL 0.5, earlier run) growth is delayed strongly versus 2 rows; the 2-row strip makes it worse but is not the only trigger (the 10-row run was still rising at 200 s).
- **A bed-dependent part is real:** at the same CFL 0.1 the bump reaches 0.21 m at 200 s while the flat bed stays at exact rest to 1000 s. I therefore do not claim the defect is independent of the bed, and
  I do not claim it is a bed-slope defect either.

**Candidate sites (unverified leads, not conclusions):**
- wall-face reconstruction extrapolates without limiting (`ExplicitInertialSolver.cpp:2617-2645`; the Barth-Jespersen loop covers only connected interior faces, `:3150-3156`);
- `bjLimiter` returns phi = 1 for |wf - w| <= 1e-14 (`SweKernels.hpp:421-427`);
- wall cells fit their gradients from two neighbours only.

**Which variables order 2 reconstructs (answer to the open question; confirmed in source):** `computeLimitedGradientsSwe` (`ExplicitInertialSolver.cpp:3072`) builds gradients of the head eta
(`gex_[i]`, `gey_[i]`), the depth (`gex_[n+i]`, `gey_[n+i]`) and the velocities (`gux_` .. `gvy_`); lines 3189-3196 store them and `:2095-2104` use both eta and depth at the faces. Doc/code drift:
Chapter 7 (line 200) says Green-Gauss in wet interiors; the code uses inverse-distance^2 weighted least squares (`:3069-3135`).

**Reproduction:** `findings/lake_flat_o2_nx25/model.inp` (flat bed, 25 x 2 cells, CFL 0.5) and `levels/lake-at-rest-immersed/o2_nx25/model.inp`; engine fdef8d32, `OPENSWMM_2D_BACKEND=cpu`. Expected:
stays at rest. Observed: deviation above. With `OPENSWMM_2D_MUSCL_OFF=1` (`findings/o2_cfl_sensitivity/fu_*_muscloff/model.inp`): stays at rest.

### Finding 3: Sampson o2 error is large and flow-phase driven (unlike the lake-at-rest growth)

o2 Linf eta error at nx = 360: **21.9, 1.84, 25.0 m** at t = 1000, 2000, 3000 s (o1: 0.20, 0.23, 0.44 m); it **drops more than ten-fold at the flow turning points** (t near 2000 s) and builds again with each stroke;
across levels it grows with refinement (Linf eta 2.9, 7.1, 25 m at t = 3000 s). The error therefore rises and collapses with the flow phase instead of growing monotonically as the lake-at-rest deviation does (it is large: the worst cell is 47 m deep in a canal of 10 m still-water depth). Settling experiment
(`findings/sampson_o2_localisation/`, o2 nx = 180, float64, output every 10 s, 340 frames): for each frame the cell of max |hv| and the cell of max |eta error|, its depth relative to 10 x DRY_DEPTH (0.01 m)
and its distance to the nearer analytic shoreline:

- the max-|hv| cell is thinner than 10 x DRY_DEPTH in 0 of 340 frames; the max-|eta error| cell in 0 frames (and thinner than 100 x DRY in 25);
- the cell is at a median 13 dx (max-|eta error|) and 19 dx (max-|hv|) from the analytic shoreline (20 / 21 dx in the frames where the error is within a decade
  of its peak) and within 3 dx of it in only 56 (eta) and 27 (hv) of 340 frames.

So the o2 Sampson error is **not a thin-film or shoreline artefact**: it sits well inside the wet region at depths of metres. It peaks roughly a quarter period after the velocity maximum (a lag between |u| and the
error; the plain correlation coefficient with |u| is small, 0.09, because of that lag) and collapses near the turning points. Whether this is the same mechanism as Finding 2 is **not established**;
the common factor is that both are o2-only.

## Addendum 2026-12-01: fourth level and recheck on the engine tip

Added after the report above was reviewed. The tables and text above are unchanged and describe three levels on fdef8d32; the aggregate CSVs and log-log plots were regenerated
and now include the fourth level. `functionals_gci.csv` now uses the three finest levels, so for the two Thacker cases and Sampson its rows differ from the GCI table above.

### Finding 2 reproduces on swmm6_rel tip 4c5fcc92 (99 commits after fdef8d32)

Same ten decks (`findings/tip_recheck/`, `results.csv`, script `tip_recheck.py`); Release build with the Y0 configure settings, cpu backend, THREADS 3. Cells: max |eta - eta0| (m) / max speed (m/s).

| bed | scheme | nx | env | t=100 s | t=200 s |
|---|---|---|---|---|---|
| flat | o1 | 25 | - | 0 / 4.9e-17 | 0 / 3.9e-17 |
| flat | o1 | 100 | - | 0 / 3.9e-17 | 0 / 3.9e-17 |
| flat | o2 | 25 | - | 1.5e-01 / 7.3e-01 | 1.9e-01 / 1.3e+00 |
| flat | o2 | 100 | - | 2.5e-02 / 3.3e-01 | 8.2e-02 / 5.7e-01 |
| immersed | o1 | 25 | - | 0 / 6.5e-16 | 0 / 6.5e-16 |
| immersed | o1 | 100 | - | 6.7e-16 / 1.2e-14 | 6.1e-16 / 2.2e-14 |
| immersed | o2 | 25 | - | 9.1e-02 / 1.1e+00 | 1.8e-01 / 8.6e-01 |
| immersed | o2 | 100 | - | 2.2e-02 / 2.8e-01 | 8.3e-02 / 4.7e-01 |
| flat | o2 | 25 | OPENSWMM_2D_MUSCL_OFF | 0 / 8.8e-17 | 0 / 8.8e-17 |
| immersed | o2 | 25 | OPENSWMM_2D_MUSCL_OFF | 0 / 6.5e-16 | 0 / 6.7e-16 |

To the digits shown these equal the fdef8d32 values. The CFL and strip-width follow-ups, the convergence cases and the Sampson case were NOT rerun on the tip.

### Fourth level (fdef8d32): Thacker nx = 320, Sampson nx = 720

Pair orders p of the depth error at the last compare time, coarse to fine (the third value is new). Six runs, 559 s engine time; `levels/*/o?_nx320`, `levels/*/o?_nx720`.

| case | mask | norm | o1 | o2 |
|---|---|---|---|---|
| thacker-planar-2d | all | L1 | 0.86, 0.96, 0.98 | 1.14, 0.82, 0.64 |
| thacker-planar-2d | all | Linf | 0.71, 0.86, 0.83 | 0.75, 0.62, 0.40 |
| thacker-planar-2d | interior | L1 | 0.06, 0.59, 0.82 | 0.26, 0.38, 0.50 |
| thacker-radial-2d | all | L1 | 0.72, 1.35, 1.50 | 1.01, 1.18, 0.91 |
| thacker-radial-2d | all | Linf | 0.74, 1.63, 0.82 | 1.14, 0.88, 0.52 |
| thacker-radial-2d | interior | L1 | 0.30, 1.05, 1.62 | 0.74, 1.00, 0.78 |
| sampson-canal-2d | all | L1 | 0.80, 0.90, 0.92 | -0.06, 0.37, 0.78 |
| sampson-canal-2d | all | Linf | 0.72, 0.77, 0.76 | -1.30, -1.82, -0.53 |
| sampson-canal-2d | interior | L1 | 0.63, 0.81, 0.87 | -0.43, 0.39, 0.75 |

What it shows:
- **o1 settles near 1** on Thacker planar (0.98) and Sampson (0.92). Thacker radial o1 is not settled (1.35, 1.50 in L1 while Linf drops back to 0.82).
- **o2 does not approach 2 and its L1 order falls with refinement on both Thacker cases** (planar 1.14, 0.82, 0.64; radial 1.01, 1.18, 0.91; Linf 0.40 and 0.52 at the finest pair). On
  Thacker radial the o2 advantage over o1 is nearly gone at nx = 320 (L1 2.75e-3 vs 3.01e-3 m^3); on planar o2 is still 3.6 times smaller (1.91e-3 vs 6.83e-3).
- **Sampson o2 Linf keeps growing**: 2.9, 7.1, 25, 36 m at dx = 100, 50, 25, 12.5 m. Its L1 order rises to 0.78 but the L1 error (4.8e5 m^3) is still 4.7 times the o1 error (1.03e5).
- So the three-level picture was not a pre-asymptotic artefact: a fourth level makes the o2 shortfall clearer, not smaller.

The `extract.npz` field files of these six levels (97 MB) are kept on disk but not committed (`.gitignore` here); their `errors.csv`, `functionals.csv`, `run_info.json` and engine reports are.

## Addendum 2026-12-03: rerun on the engine with the #228 fix (57ca5975)

Engine issue HydroCouple/openswmm.engine#228 (Finding 2) was closed on 2026-12-02 with a fix in b95bec1e: wall faces now take the same Barth-Jespersen bound as
connected faces. The whole study (7 cases, 2 schemes, all levels incl. the fourth: 48 runs, same decks, same settings) was rerun on swmm6_rel 57ca5975, which
contains the fix. Results are in `reports/convergence_2d_57ca5975/` (same layout; `extract.npz` not committed); everything above this addendum is still fdef8d32.

### Lake at rest, order 2

`findings/fix_recheck_57ca5975/results.csv` (same ten decks as `tip_recheck/`): flat and immersed bump, nx 25 and 100, order 2: max |eta - eta0| 5.1e-15 to 7.3e-15 m at
200 s (was 0.08 to 0.19 m). Order 1 and MUSCL-off unchanged.

Study levels (`lake_rest.csv`), order 2, max |eta - eta0| at end / max speed at end:

| case | nx | fdef8d32 | 57ca5975 |
|---|---|---|---|
| immersed | 25 / 50 / 100 | (see Lake at rest above: 2.8e-3 to 0.18 m) | 7.3e-15 / 7.0e-15 / 7.0e-15 m; speeds <= 3.6e-14 m/s |
| emerged | 25 | 2.9e-02 m / 0.54 m/s | 6.4e-15 m / 6.6e-14 m/s |
| emerged | 50 | 2.5e-02 m / 0.25 m/s | **1.3e-02 m / 0.13 m/s** |
| emerged | 100 | 2.8e-03 m / 0.045 m/s | 3.4e-15 m / 5.8e-14 m/s |

**Residual failure: lake-at-rest-emerged, order 2, nx = 50 (4 rows, 400 cells) still leaves rest** (0.013 m, 0.13 m/s at 200 s; 0.18 m/s peak). Rerun once: bit-identical.
The neighbouring levels nx 25 and 100 of the same case hold rest. This case has a wet/dry shoreline on the emerged bump; the immersed and flat cases, which the fix's
regression tests cover, do not. Cause not investigated. Reproducer: `reports/convergence_2d_57ca5975/levels/lake-at-rest-emerged/o2_nx50/` (deck regenerates with
`convergence2d.build_level("lake-at-rest-emerged", "o2", 50)`).

### Observed orders, L1 of depth, all cells, last compare time (pair orders coarse to fine)

| case | o1 fdef8d32 | o1 57ca5975 | o2 fdef8d32 | o2 57ca5975 |
|---|---|---|---|---|
| thacker-planar-2d | 0.86, 0.96, 0.98 | same | 1.14, 0.82, 0.64 | same |
| thacker-radial-2d | 0.72, 1.35, 1.50 | same | 1.01, 1.18, 0.91 | same |
| sampson-canal-2d | 0.80, 0.90, 0.92 | same | -0.06, 0.37, 0.78 | **0.96, 1.08, 1.25** |
| stoker-wet-dam-break | 0.79, 0.79 | same | 1.02, 1.10 | 1.05, 1.10 |
| ritter-dry-dam-break | 0.35, 0.26 | same | 0.18, 0.09 | 0.11, 0.05 |

"same" = identical to the digits shown. Order 1 is unchanged in every case.

- **Finding 3 (Sampson order 2) was the wall-face defect.** With the fix the Sampson o2 L1 error is 1.16e5, 5.94e4, 2.80e4, 1.18e4 m^3 (was 1.03e6 ... 4.8e5) and
  Linf(h) is 0.32, 0.21, 0.15, 0.098 m (was 2.9, 7.1, 25, 36 m, growing). At the finest level o2 is now 8.7 times more accurate than o1 in L1. The Sampson strip is
  2 to 16 rows wide, i.e. dominated by wall cells, which is where the missing bound acted. Its observed order is still 1.0 to 1.25, not 2 (Linf 0.5 to 0.6).
- **The Thacker shortfall is NOT the wall-face defect.** Both Thacker cases are unchanged to the digits shown: order-2 L1 orders at or below 1 and falling with
  refinement. Their walls are dry (the paraboloid shoreline lies inside the domain), so the wall-face bound never acts. This remains an open, separate observation.
- Ritter and Stoker order 2 move slightly (Ritter o2 a little lower); the conclusions above stand.

## Addendum 2026-12-16: rerun on swmm6_rel 4eb5ff84, after the second #228 fix

Engine #228 was reopened for the emerged-bump case of the previous addendum and closed again on 7 Dec with a second fix (9846813b: shoreline cells borrow second-ring
wet neighbours for the least-squares fit). The maintainer asked for the Thacker order-2 orders to be re-measured on top of it. The whole study was rerun on swmm6_rel
4eb5ff84 (16 Dec; 266 commits after 57ca5975), same decks and settings: 48 runs, all ok, 264.0 s engine wall time, THREADS 3, cpu backend, one run at a time.
Results are in `reports/convergence_2d_4eb5ff84/` (same layout; `extract.npz` not committed). All numbers below are measured.

- **Emerged bump now holds rest at order 2.** max |eta - eta0| over the run: 5.7e-15 m (25 x 2), 3.7e-16 m (50 x 4), 2.9e-16 m (100 x 8); max speed <= 1.2e-13 m/s.
  The 50 x 4 mesh read 1.3e-02 m and 0.13 m/s on 57ca5975. Finding 2 is closed on all three beds.
- **Order 1 is unchanged.** Every order-1 error in `orders.csv` is identical to the 57ca5975 value to the printed precision (max relative change 0).
- **Thacker order 2: errors smaller, orders not better.** L1 depth error at the final compare time, order 2, coarsest to finest level:
  planar (t = 4 s) pair orders 1.00, 0.68, 0.49 (were 1.14, 0.82, 0.64); radial (t = 6 s) 1.04, 1.11, 0.76 (were 1.01, 1.18, 0.91).
  The finest-level error fell 3 % (planar, 1.91e-3 to 1.85e-3) and 8 % (radial, 2.75e-3 to 2.52e-3); the two middle levels fell 13 to 22 %. Because the coarser levels
  improved more than the fine ones the measured orders went down. Order 2 is still at or below first order and falling with refinement on both cases: **open**.
- **Sampson order 2.** L1 pair orders at t = 3000 s: 0.86, 1.21, 1.21 (were 0.96, 1.08, 1.25); L-infinity depth error at dx = 100, 50, 25, 12.5 m: 0.29, 0.19, 0.14,
  0.077 m (were 0.32, 0.21, 0.15, 0.098 m).
- **Dam breaks.** Order-2 errors moved by a few percent at most; orders remain below 1 as expected at a discontinuity.

**Correction 2026-12-28: the order-2 comparison with 57ca5975 mixes two engine changes** (raised in the PR #18 review). Between 57ca5975 and 4eb5ff84 the engine's
order-2 default time scheme also changed, from SSP-RK2 to HANCOCK (d6fd7262), and the study decks named no time scheme. So every order-2 difference from 57ca5975
quoted above (Thacker, Sampson, dam breaks, emerged bump) is the sum of the second shoreline fix and the new time scheme, and this rerun does not separate them. The
fdef8d32 results in the body of this report and the 57ca5975 results are SSP-RK2 (those engines have no `ORDER2_TIME_SCHEME` key); the 4eb5ff84 results are HANCOCK.
Order 1 is not affected.

- Size of the time-scheme part on the planar case: the maintainer measured RK2 errors 1 to 7 % larger than HANCOCK on a current engine build
  (HydroCouple/openswmm.engine#388, which now tracks the Thacker order-2 result). Measured here on 4eb5ff84 (`findings/time_scheme/results.csv`): L1 depth error at
  t = 4 s, order 2, RK2 against HANCOCK, +7.1 % (nx = 40), +4.1 % (nx = 80), +1.3 % (nx = 160). On the planar case the error fell from 57ca5975 to 4eb5ff84 by 28 %, 21 %
  and 13 % at nx = 40, 80, 160 (`errors.csv` of the two reruns), so the time scheme is the smaller part there; at nx = 320 the fall is 3 %, which is within the
  size of the time-scheme effect on the coarser levels, and RK2 was not run at nx = 320 on 4eb5ff84. The other cases were not run under RK2 on 4eb5ff84 either, so
  their split is not known.
- The order-2 decks now name the scheme: `convergence2d.SCHEMES["o2"]` writes `ORDER2_TIME_SCHEME HANCOCK`, as HydroCouple/openswmm.engine.benchmarks#24 does for
  the UK cases. With the key written, the three planar levels above reproduce the stored 4eb5ff84 errors to every printed digit (same file), so
  `reports/convergence_2d_4eb5ff84/` was not regenerated. Decks generated from now on do not reproduce the fdef8d32 or 57ca5975 order-2 results, and those
  engines do not know the key. The order-2 decks kept under `findings/` are the decks as run on those engines and were left unchanged.

**Suite cells.** The two Thacker `2d-explicit` cells grade BASELINE-PASS on 4eb5ff84 against the pins taken on fdef8d32 (profile difference 1.9e-9 m at most), so
the pins were not changed. Analytic L1(h): 30.1 % radial, 29.3 % planar, as before.

**Bare-decimal REPORT_STEP is still read as hours.** `findings/report_step/recheck_4eb5ff84/`: the suite's thacker-radial-2d deck with the old token (`0.25`) writes
1 output frame on 4eb5ff84; with `0:00:00.25` it writes 28 (0.25 s to 7 s). The `gen2d._step` fix on this branch is therefore still needed; upstream `dev` at
fbfc7d73 still writes the bare decimal.

## Acceptance criteria (brief Y1)

| criterion | verdict | evidence |
|---|---|---|
| Lake at rest to machine precision, all meshes, o1 | **MET** | `lake_rest.csv`: eta dev <= 7.8e-16 m, speed <= 2.2e-14 m/s (float64 output, 17-digit deck) |
| Lake at rest to machine precision, all meshes, o2 | **NOT MET** | 2.8e-3 to 0.18 m, speeds up to 1.2 m/s; Finding 2 |
| Observed order reported for every case x scheme | **MET** (no order required) | `orders.csv`, tables above; undefined where non-monotone |
| 3 refinement levels per case, ratio 2 | **MET** | |
| Triangle, quad and mixed meshes | **NOT MET (triangles only)** | gen2d cannot generate quads or mixed meshes |
| First and second order (o1, o2) | **MET** | |
| Observed order p and Roache GCI (Fs = 1.25) | **MET for p; GCI for solution functionals only** | `functionals_gci.csv`; GCI on error norms is degenerate and not reported |
| Log-log error vs h plots with slopes 1 and 2 | **MET** | `loglog_<case>.png` |
| Sampson tau > 0 (frictional) solution scored | **NOT SCORED (formulation mismatch)** | engine has no linear friction |
| Sampson frictionless-limit shoreline error over time | **MET (tau = 0 limit only)** | `sampson_shoreline_error_vs_time.csv/.png` |
| Finest level under 2 h | **MET** | longest run 33 s |
| `metadata.yaml` with tiers `[nightly]` / `[weekly]` | **NOT DONE (open question)** | the suite has no `metadata.yaml` and no tier field; `harness.validate` prints "no cases to validate" for this case directory, as it does for the existing `thacker-planar-2d` |

## What is committed (git)

- Committed: `report.md`, the aggregate CSVs and PNGs in this folder, and `findings/` (scripts, decks and results).
- Not committed (since the PR #18 review, 2026-12-28): `levels/`, the per-run output of each level (`errors.csv`, `functionals.csv`, `shoreline.csv`, `run_info.json`, `extract.npz`,
  `engine_stderr.txt`, `model_rpt.txt` and the coarsest `model.inp` of each case x scheme). It is git-ignored here and in `convergence_2d_4eb5ff84/` and `convergence_2d_57ca5975/`
  (26 MB, 2.7 MB and 2.7 MB on disk). Paths under `levels/` quoted in this report therefore exist only after a local `convergence-2d run`; the decks regenerate from the driver.
- `python run_swashes.py convergence-2d analyze` regenerates all CSVs/PNGs from a local `levels/` without an engine.

## Not done / unverified

- Quad and mixed meshes; a fourth level (estimated, not run: Thacker nx = 320 would cost about 8x the nx = 160 run).
- The tau > 0 Sampson regimes; any engine fix; attribution of the Ritter error floor; whether Findings 2 and 3 share a mechanism; the candidate sites in Finding 2 are leads, not diagnoses.
- Behaviour at the branch tip (60318312) was not tested.
- The existing thacker baselines were not re-evaluated (Finding 1), only shown to be compared at the wrong time.

## Intended tiers (open question)

The brief asks for `metadata.yaml` tiers (`[nightly]` coarse, `[weekly]` finest). This suite has no `metadata.yaml` and no tier field, so none was invented. Intended: nightly = the coarsest level
of each case x scheme (the 14 coarsest runs take about 3 s together); weekly = all three levels (about 90 s in total). **Open question:** where a tier belongs for the SWASHES suite.

## Reproduce

    source results/y0-bench/env.sh        # OPENSWMM_EXE etc.
    python run_swashes.py convergence-2d run [--cases GLOB] [--levels 1,2] [--schemes o1]
    python run_swashes.py convergence-2d analyze
    python reports/convergence_2d/findings/lake_o2_checks.py
    python reports/convergence_2d/findings/o2_cfl_sensitivity/o2_followups.py
    python reports/convergence_2d/findings/sampson_o2_localisation/localise.py
