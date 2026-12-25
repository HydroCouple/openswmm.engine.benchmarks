# sorbing-front-retarded: engine run report

Date: 2026-12-22.

One case of this suite has been run against an engine: `sorbing-front-retarded`.
The case was regraded after its first run; the next section says how, and
gives the current results (nine expected failures, with mass and retardation
exact). In the first run, graded against a fixed concentration at the inlet,
all nine variants FAIL the proposed limits on concentration and front
position and pass the mass limit. The failure has two causes, neither an
engine defect: the engine's inlet is a flux inlet where the reference fixes
the concentration, and the engine's first-order upwind advection adds
dispersion comparable to the case's own at the mesh spacings that were run.
Retardation itself is reproduced to output precision.

The other six cases are unchanged and stay SKIP. In the first run no
reference value, tolerance or case file was changed.

## Regrade and expected failures (2026-12-22, after the first run)

The first run graded the engine against the Ogata-Banks solution, which
fixes the concentration at the inlet. The engine cannot be given that inlet
(finding 1), so no mesh could have passed. The
case was regraded the same day. The sections after this one are the first
run's and are kept as written; where they say "the reference" they mean the
fixed-concentration solution.

What changed:

- **Reference.** The graded reference is now the solution behind an inlet of
  fixed solute flux, v C - D dC/dx = v C0 at x = 0
  (`references.sorbing_front_flux_inlet`, new columns
  `c_flux_inlet_over_c0_r*` of `reference.csv`). It is the standard
  third-type solution, usually attributed to Lindstrom et al. (1967); that
  record was confirmed by DOI and the paper was not read. The expression was
  checked here three ways: against the equation and the inlet condition in
  the tests, by a separately written finite-difference solution with that
  inlet (within 5.4e-4 at 0.25 m, for R = 1, 2 and 5), and against the mass
  v C0 t that has entered. The Ogata-Banks columns stay in the table for
  comparison and are not graded.
- **One limit added.** `retardation_scaling_max` = 0.001: the profile for R
  at time t against the profile for R = 1 at t / R. The property is exact
  for the equation with either inlet; the runs measure 3e-7 to 3e-6. The
  four limits of the first run (rms 0.02, max 0.05, front 0.03, mass 0.001)
  are unchanged.
- **Expected failures.** Against the flux-inlet solution every run still
  misses the concentration limits, because first-order upwind transport adds
  a numerical dispersion v dx / 2 (finding 2). Those cells are now XFAIL.
  A cell is XFAIL only if nothing but rms, max and front failed; a miss on
  the mass balance or on the retardation clock stays FAIL, and a cell that
  passes is XPASS, which gates, so the mark is taken out when the scheme or
  the mesh improves.

The suite now ends `[analytical/groundwater] XFAIL:6 SKIP:6` (`XFAIL:9
SKIP:6` with `--fine`) and exits with 0. Engine, decks and outputs are as in
the first run; the runs were repeated on 2026-12-22 at 19:16.

Worst value over the three times, against the flux-inlet reference:

| R | dx (m) | rms | max | front | mass | retardation clock | max against the fixed-concentration solution | max against flux inlet with D + v dx / 2 | verdict | misses |
|---|---|---|---|---|---|---|---|---|---|---|
| limit | | 0.02 | 0.05 | 0.03 | 0.001 | 0.001 | | | | |
| 1 | 5 | 0.0775 | 0.1516 | 0.0501 | 2.9e-08 |  | 0.2011 | 0.0186 | XFAIL | rms, max, front |
| 2 | 5 | 0.0647 | 0.1685 | 0.1136 | 3.9e-08 | 1.5e-06 | 0.2011 | 0.0234 | XFAIL | rms, max, front |
| 5 | 5 | 0.0523 | 0.1906 | 0.4487 | 3.7e-08 | 3.3e-06 | 0.3095 | 0.0283 | XFAIL | rms, max, front |
| 1 | 2.5 | 0.0479 | 0.1033 | 0.0237 | 4.5e-08 |  | 0.1441 | 0.0121 | XFAIL | rms, max |
| 2 | 2.5 | 0.0397 | 0.1091 | 0.0508 | 4.0e-08 | 7.2e-07 | 0.1797 | 0.0137 | XFAIL | rms, max, front |
| 5 | 2.5 | 0.0314 | 0.1354 | 0.1423 | 3.2e-08 | 1.5e-06 | 0.2575 | 0.0154 | XFAIL | rms, max, front |
| 1 | 1.25 | 0.0277 | 0.0612 | 0.0118 | 4.4e-08 |  | 0.1110 | 0.0074 | XFAIL | rms, max |
| 2 | 1.25 | 0.0229 | 0.0642 | 0.0240 | 4.6e-08 | 3.4e-07 | 0.1399 | 0.0079 | XFAIL | rms, max |
| 5 | 1.25 | 0.0178 | 0.0758 | 0.0710 | 5.7e-08 | 8.9e-07 | 0.2123 | 0.0091 | XFAIL | max, front |

Reading the table:

- The errors are 15 to 45 % smaller than against the fixed-concentration
  solution at the same mesh, and they now fall with the mesh at first order:
  the maximum goes from 0.15 to 0.19 at 5 m, to 0.10 to 0.14 at 2.5 m, to
  0.06 to 0.08 at 1.25 m. Extrapolated at first order, a 0.625 m mesh would
  meet the rms and max limits and a 0.3125 m mesh the front limit for R = 5.
  Each halving cost about six times the run time here (73 s at 2.5 m, 413 s
  at 1.25 m). Neither finer mesh was run.
- With the scheme's numerical dispersion added to the reference, the engine
  is within 0.007 to 0.028 of it at every mesh. The transport that is solved
  is the upwind scheme's, and nothing else is missing.
- The front error is relative to the front's position, so it is largest for
  R = 5, whose front has moved only 3.5 m after 20 days: less than one 5 m
  cell.
- Mass is conserved to 6e-8 and the retardation clock holds to 3e-6 in every
  run. These two are what the case is named for, and they pass.

The limits on concentration and front were proposed for a second-order
scheme. Whether to keep them and require a finer mesh or a higher-order
scheme, or to set limits for a first-order scheme, is open.

## Engine

| | |
|---|---|
| Version | `openswmm.engine 6.0.0-alpha.4` (`openswmm --version`) |
| Binary | `openswmm.engine/install/Darwin/bin/openswmm` and the `libopenswmm.engine.6.0.0.dylib` it loads, both built 2026-12-21 15:32, at or just after commit `01f61490` |
| Source read | `openswmm.engine`, branch `swmm6_rel` at `1dd61b13`; `src/engine/2d/subsurface`, `src/engine/2d/gw` and `src/engine/2d/output` do not differ from `01f61490` there (`git diff --stat` is empty). Line numbers below are at `1dd61b13` |
| Platform | Darwin arm64, one thread per run |

## Reproduce

From the repository root:

```
OPENSWMM_EXE=<path to openswmm> python run_regression.py --suite analytical/groundwater          # dx 5 and 2.5 m, about 1 min
OPENSWMM_EXE=<path to openswmm> python run_regression.py --suite analytical/groundwater --fine   # adds dx 1.25 m, about 8.5 min
```

`--exe <path>` works in place of the environment variable. In the first run
both commands ended `[analytical/groundwater] FAIL:6 SKIP:6` (`FAIL:9 SKIP:6`
with `--fine`) and exited with 1; since the regrade they end `XFAIL:6 SKIP:6`
(`XFAIL:9 SKIP:6`) and exit with 0. Without an engine the line is `SKIP:6 UNAVAILABLE:6` and the exit
code 0. Results are written
to `results/analytical_groundwater/`: `scores.json` (every metric at every
time), `report.md`, and for each variant
`sorbing-front-retarded/<variant>/strip.inp`, `.rpt`, `.h5` and `profiles.csv`
(engine, flux-inlet reference and fixed-concentration profiles side by side). The numbers in the
first-run sections below are from the `--fine` run of 2026-12-22 18:10.

Files: `decks.py` writes the deck, `sorbing.py` runs and grades it, `suite.py`
adds the cells, `tests/test_run_groundwater_sorbing.py` tests all three
without an engine.

## The deck

A strip of quadrilateral cells one cell wide (2.5 m) and 120 m long under
`[2D_AQUIFER]`, flat base at elevation 0, ground at 21 m, a `HEAD` edge at
each end, no rain, `[2D_OPTIONS] INFILTRATION NO`, `EVAPORATION NO`,
`GW_ET NONE`, closure `CLOSED_FORM` started at equilibrium.

| Stated | In the deck | Why |
|---|---|---|
| K = 0.002 m/s | `[2D_AQUIFER]` Ks = 7200 | Ks is in mm/hr in an SI project (`SubsurfaceSections.cpp:757`) |
| porosity 0.3 | ThetaS = 0.3 | |
| gradient 0.0015, thickness 20 m | `HEAD CONST 20.09` at x = 0, `19.91` at x = 120 m; each cell starts on the steady water table between them (`references.dupuit_head`) | mean thickness 20 m, drop 0.18 m |
| dispersivity 1 m, D = 1e-5 m2/s | `[GW_TRANSPORT_PARAMS]` AlphaL = 1, AlphaT = 0, Dm = 0 | the engine forms D = AlphaL x seepage velocity + Dm |
| bulk density 1855 kg/m3 | RhoS = 2650 | the input is grain density (below) |
| Kd 0, 0.161725, 0.6469 L/kg | `[GW_SORPTION]` Kd = 0, 0.161725067385, 0.646900269542 | L/kg, as stated |
| inflow at C0 | `[GW_BOUNDARY_QUALITY] 1 2 Tracer CONC 100`; `0` on the outflow edge | C0 = 100 mg/L; results are C / C0 |

Retardation factor as the engine forms it:

```
rho_b = RhoS (1 - ThetaS) = 2650 x 0.7 = 1855 kg/m3
Kd    = 0.161725067 L/kg x 1e-3 = 1.61725067e-4 m3/kg
R     = 1 + rho_b Kd / theta = 1 + 1855 x 1.61725067e-4 / 0.3 = 1 + 0.3 / 0.3 = 2
R     = 1 + 1855 x 6.46900270e-4 / 0.3 = 1 + 1.2 / 0.3 = 5
```

## How it is graded

- **Concentration.** Dissolved C / C0 at every cell centre at 20, 40 and 60
  days against the reference at the same point: root-mean-square and maximum
  error per time, worst time reported. The reference is evaluated with
  `references.sorbing_front`, the function `reference.csv` is written from, and
  the grader checks on every run that the committed CSV equals that function
  row by row. On the 5 m mesh every cell centre is a CSV sample point.
- **Front.** The position of C / C0 = 0.5, interpolated between cell centres,
  against the reference's (found by bisection); for R = 2 and 5 also the ratio
  of the R = 1 front to this one against the same ratio in the reference. The
  larger of the two relative errors is graded.
- **Mass.** Dissolved plus sorbed mass summed over the cells of the output
  against the net mass the engine's own ledger booked through the two edges.
- **Flow check first.** If the seepage velocity in the output is more than
  1 % from 1e-5 m/s the cell is ERROR and the solute is not graded.
- Limits are read from the case registry: rms 0.02, max 0.05, front 0.03,
  mass 0.001. A variant passes only if all four hold at all three times.

## Results

Worst value over the three times. All variants ran; none timed out.

| R | dx (m) | cells | rms | max | front | mass | verdict | fails on | engine steps | step (s) | wall (s) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| limit | | | 0.02 | 0.05 | 0.03 | 0.001 | | | | | |
| 1 | 5 | 24 | 0.0803 | 0.2011 | 0.1017 | 2.9e-08 | FAIL | rms, max, front | 518400 | 10.0 | 10.9 |
| 2 | 5 | 24 | 0.0696 | 0.2011 | 0.2045 | 3.9e-08 | FAIL | rms, max, front | 518400 | 10.0 | 10.8 |
| 5 | 5 | 24 | 0.0655 | 0.3095 | 0.7620 | 3.7e-08 | FAIL | rms, max, front | 518400 | 10.0 | 10.6 |
| 1 | 2.5 | 48 | 0.0515 | 0.1441 | 0.0767 | 4.5e-08 | FAIL | rms, max, front | 1814400 | 2.8571 | 72.1 |
| 2 | 2.5 | 48 | 0.0456 | 0.1797 | 0.1481 | 4.0e-08 | FAIL | rms, max, front | 1814400 | 2.8571 | 72.8 |
| 5 | 2.5 | 48 | 0.0465 | 0.2575 | 0.3845 | 3.2e-08 | FAIL | rms, max, front | 1814400 | 2.8571 | 73.6 |
| 1 | 1.25 | 96 | 0.0329 | 0.1110 | 0.0654 | 4.4e-08 | FAIL | rms, max, front | 7171201 | 0.7229 | 410.7 |
| 2 | 1.25 | 96 | 0.0326 | 0.1399 | 0.1241 | 4.6e-08 | FAIL | rms, max, front | 7171201 | 0.7229 | 414.7 |
| 5 | 1.25 | 96 | 0.0379 | 0.2123 | 0.2939 | 5.7e-08 | FAIL | rms, max, front | 7171201 | 0.7229 | 413.2 |

Front position, in metres. "v t / R" is where plug flow puts the front.

| R | dx (m) | t (d) | engine | reference | v t / R | error vs reference | front ratio R = 1 over R: engine / reference |
|---|---|---|---|---|---|---|---|
| 1 | 5 | 20 | 16.368 | 18.221 | 17.280 | 0.1017 | |
| 1 | 5 | 40 | 33.705 | 35.528 | 34.560 | 0.0513 | |
| 1 | 5 | 60 | 51.013 | 52.819 | 51.840 | 0.0342 | |
| 2 | 5 | 20 | 7.584 | 9.533 | 8.640 | 0.2045 | 2.158 / 1.911 |
| 2 | 5 | 40 | 16.368 | 18.221 | 17.280 | 0.1017 | 2.059 / 1.950 |
| 2 | 5 | 60 | 25.053 | 26.879 | 25.920 | 0.0679 | 2.036 / 1.965 |
| 5 | 5 | 20 | 2.166 | 4.248 | 3.456 | 0.4902 | 7.557 / 4.289 |
| 5 | 5 | 40 | 5.917 | 7.785 | 6.912 | 0.2399 | 5.696 / 4.564 |
| 5 | 5 | 60 | 9.410 | 11.276 | 10.368 | 0.1655 | 5.421 / 4.684 |
| 1 | 2.5 | 20 | 16.823 | 18.221 | 17.280 | 0.0767 | |
| 1 | 2.5 | 40 | 34.128 | 35.528 | 34.560 | 0.0394 | |
| 1 | 2.5 | 60 | 51.417 | 52.819 | 51.840 | 0.0265 | |
| 2 | 2.5 | 20 | 8.121 | 9.533 | 8.640 | 0.1481 | 2.071 / 1.911 |
| 2 | 2.5 | 40 | 16.823 | 18.221 | 17.280 | 0.0767 | 2.029 / 1.950 |
| 2 | 2.5 | 60 | 25.483 | 26.879 | 25.920 | 0.0519 | 2.018 / 1.965 |
| 5 | 2.5 | 20 | 2.833 | 4.248 | 3.456 | 0.3331 | 5.938 / 4.289 |
| 5 | 2.5 | 40 | 6.353 | 7.785 | 6.912 | 0.1840 | 5.372 / 4.564 |
| 5 | 2.5 | 60 | 9.872 | 11.276 | 10.368 | 0.1246 | 5.209 / 4.684 |
| 1 | 1.25 | 20 | 17.029 | 18.221 | 17.280 | 0.0654 | |
| 1 | 1.25 | 40 | 34.313 | 35.528 | 34.560 | 0.0342 | |
| 1 | 1.25 | 60 | 51.591 | 52.819 | 51.840 | 0.0232 | |
| 2 | 1.25 | 20 | 8.351 | 9.533 | 8.640 | 0.1241 | 2.039 / 1.911 |
| 2 | 1.25 | 40 | 17.029 | 18.221 | 17.280 | 0.0654 | 2.015 / 1.950 |
| 2 | 1.25 | 60 | 25.674 | 26.879 | 25.920 | 0.0448 | 2.009 / 1.965 |
| 5 | 1.25 | 20 | 3.069 | 4.248 | 3.456 | 0.2777 | 5.549 / 4.289 |
| 5 | 1.25 | 40 | 6.603 | 7.785 | 6.912 | 0.1518 | 5.196 / 4.564 |
| 5 | 1.25 | 60 | 10.093 | 11.276 | 10.368 | 0.1049 | 5.111 / 4.684 |

Diagnostics, not graded. Each is the largest absolute difference in C / C0
over the cell centres and the three times.

| R | dx (m) | reference vs exact flux-inlet solution | engine vs flux-inlet solution | engine vs flux-inlet solution with D + v dx / 2 | engine C_R(x, t) vs engine C_1(x, t / R) |
|---|---|---|---|---|---|
| 1 | 5 | 0.0693 | 0.1516 | 0.0186 | |
| 2 | 5 | 0.0970 | 0.1685 | 0.0234 | 1.5e-06 |
| 5 | 5 | 0.1564 | 0.1906 | 0.0283 | 3.3e-06 |
| 1 | 2.5 | 0.0686 | 0.1033 | 0.0121 | |
| 2 | 2.5 | 0.0994 | 0.1091 | 0.0137 | 7.2e-07 |
| 5 | 2.5 | 0.1569 | 0.1354 | 0.0154 | 1.5e-06 |
| 1 | 1.25 | 0.0693 | 0.0612 | 0.0074 | |
| 2 | 1.25 | 0.0994 | 0.0642 | 0.0079 | 3.4e-07 |
| 5 | 1.25 | 0.1614 | 0.0758 | 0.0091 | 8.9e-07 |

## Findings

1. **The engine has no fixed-concentration inlet.** Solute enters through a
   `HEAD` (or `FLOW`) edge only with the inflowing water, at the concentration
   of the `[GW_BOUNDARY_QUALITY]` row; no dispersive flux crosses a boundary
   edge. The inlet condition is v C - D dC/dx = v C0, not C = C0. That problem
   has its own closed form (`sorbing.flux_inlet`, checked in the tests against
   the equation, the inlet condition and the mass that enters). Its front is
   0.75 to 1.0 m (about one dispersivity) behind the reference's at every time,
   and it differs from the reference by up to 0.069 (R = 1), 0.099 (R = 2) and
   0.16 (R = 5) in C / C0. Fed to the grader with no numerical error at all, it
   fails the 0.05 and 0.03 limits for every variant (a test asserts this). No
   mesh refinement can make this deck pass. Diagnosis: case assumption that
   the engine's input cannot express.

2. **First-order upwind advection adds dispersion v dx / 2.** That is
   2.5e-5, 1.25e-5 and 6.25e-6 m2/s at 5, 2.5 and 1.25 m, against the case's
   1e-5 m2/s; the Courant number is about 1e-5, so the time step does not
   reduce it. The engine differs from the exact flux-inlet solution by 0.15 to
   0.19, 0.10 to 0.14 and 0.06 to 0.08 at the three spacings. Against the same
   solution with D + v dx / 2 the difference is 0.019 to 0.028, 0.012 to 0.015
   and 0.007 to 0.009: the engine is solving its own boundary problem with the
   dispersion that the scheme predicts. Diagnosis: numerical resolution. For
   the added term to be a tenth of the case's dispersion the spacing would
   have to be 0.2 m (600 cells).

3. **Retardation is reproduced to output precision.** The sorbing runs equal
   the R = 1 run on the same mesh read R times earlier, C_R(x, t) =
   C_1(x, t / R), to within 3.3e-6 in C / C0 (the output is single precision).
   The R = 2 front at 40 days and the R = 1 front at 20 days are both at
   16.368, 16.823 and 17.029 m on the three meshes. The density and Kd
   conventions of the deck therefore give exactly the stated R.

4. **The front converges on v t / R, as a flux inlet's should.** At R = 1 and
   60 days the engine's front is 0.83, 0.42 and 0.25 m behind v t / R = 51.84 m
   at 5, 2.5 and 1.25 m; the exact flux-inlet front is 0.02 m behind. The reference's front is 0.98 m ahead of v t / R.

5. **Mass is conserved.** Summed over the output cells, dissolved plus sorbed
   mass equals the ledger's net edge inflow to within 6e-8; the engine's own
   quality and water continuity errors are 0.000 %. The strip holds less mass
   than the reference problem's, because the reference's inlet also admits a
   dispersive flux: v t / R over the reference's integral of C dx is 0.98
   (R = 1, 60 days) down to 0.79 (R = 5, 20 days). The mass limit was therefore
   applied to the engine's own inlet flux, as the definition words it.

6. **The flow field is as stated.** Seepage velocity in the output is within
   0.45 % of 1e-5 m/s along the strip (0.9957 at the inlet, 1.0045 at the
   outlet), saturated thickness 20.086 to 19.914 m at the cell centres, and it
   does not move during the run. Edge inflow on the 2.5 m mesh is 777.67 m3
   against 777.60 m3 from the stated velocity.

7. **The reported concentration is not the dissolved one.** In the default
   (BULK) transport mode `Mesh2_face_gw_sat_conc` is total inventory over water
   volume, R times the dissolved concentration; the dataset's
   `concentration_basis` attribute says so. The grader divides by the deck's R
   and refuses any basis it does not know.

8. **The explicit step is set by the two HEAD edges.** The engine took 10,
   2.86 and 0.72 s steps (5.2e5, 1.8e6 and 7.2e6 steps for 60 days). The
   stability bound of a cell with a HEAD edge (`SubsurfaceSolver.cpp:586`)
   gives 13, 3.3 and 0.81 s with a specific yield of 0.3; the interior cells
   alone would allow 47, 12 and 2.9 s. A 0.625 m mesh would need about 2.9e7
   steps and, by the cost of the three meshes that ran, about 40 minutes per
   run; it was not run.

9. **The ratio of front positions in the reference is not R.** It is 1.91 to
   1.97 for R = 2 and 4.29 to 4.68 for R = 5, because the fixed-concentration
   front leads v t / R by about one dispersivity whatever R is. The definition
   says the ratio is R "to within the dispersion term"; that term is 2 to 14 %
   here, larger than the 3 % limit, so the grader compares with the
   reference's own ratio.

## Departures from the stated setup

- **Inlet type**: flux inlet, for want of a fixed-concentration one (finding 1).
- **Where the reference is taken**: at the engine's cell centres, with the
  function that generates `reference.csv`, not at the CSV's 2.5 m points.
  Interpolating either profile to the other's points would add an error of up
  to 0.03 in C / C0 on a 2.5 m mesh. The CSV row at x = 0 is the reference's
  boundary value; no cell is centred there and it is not graded.
- **Flat base**: the saturated thickness falls from 20.09 to 19.91 m, so the
  velocity varies by 0.45 % either side of the stated value. The definition
  allows under 1 %.
- **Unsaturated zone**: the case states nothing. The deck uses a ground
  surface 21 m above the base, residual content 0 and sorptive number 50 1/m,
  chosen for a large specific yield (the explicit step is proportional to
  it). With 0.05 and 10 1/m instead the concentrations at 5 m differ by 1e-6 of
  C0 and the heads and flows not at all.
- **Front position**: interpolated linearly in the inverse normal distribution
  of C / C0 between the two bracketing cells. Plain linear interpolation
  misplaces the reference's own front by up to 7 % on the 5 m mesh; this form
  by up to 2.4 % there (R = 5 at 20 days) and under 0.5 % at 2.5 m and below.
- **Front limit**: applied to the larger of the front error and the ratio
  error; the definition names only the ratio.
- **Mass limit**: applied to the engine's stored mass against the engine's
  booked inlet flux (finding 5).
- **Strip width** 2.5 m, one cell; C0 = 100 mg/L; the outflow edge is a HEAD
  edge whose water leaves at the cell's dissolved concentration.

## Open questions, settled from the source

Paths are under `openswmm.engine/src/engine/2d/`.

- **Density and Kd units.** `[GW_TRANSPORT_PARAMS]` takes grain density;
  the bulk density is `rho_s * (1 - theta_s)` (`subsurface/SubsurfaceSolver.cpp:2185`,
  default 2650 at `:2170`). `[GW_SORPTION]` Kd is L/kg, converted once to
  m3/kg (`:2198`). The mobile share of a cell's mass is 1 / R with
  R = 1 + rho_b Kd / theta (`subsurface/SubsurfaceTransportState.hpp:185-193`).
- **Dispersion.** The tensor is built from the seepage velocity,
  `-Ks / theta_s` times the head gradient (`subsurface/SubsurfaceSolver.cpp:1211`),
  as D_m + alpha_T |v| plus (alpha_L - alpha_T) v v / |v|
  (`subsurface/GroundwaterDispersion.hpp:84-88`): along the flow
  D = alpha_L |v| + D_m, as the case assumes. It is multiplied by theta x
  saturated thickness for the face flux (`SubsurfaceSolver.cpp:1214-1217`).
- **Inlet.** A `HEAD` edge exchanges water by one-sided Darcy flow between the
  edge and the cell centre (`gw/GwBoundaryForcing.cpp:295`, distance at `:134`).
  Inflowing volume carries the row's concentration (`:312`) and the mass is
  added to the cell (`subsurface/SubsurfaceSolver.cpp:4752`). Dispersion is
  evaluated on interior faces only (`:981`, `:1439`). Inflow without an
  explicit concentration for every species is refused
  (`gw/GwBoundaryForcing.cpp:192-198`).
- **Far boundary.** Outflow leaves at the cell's dissolved concentration
  (`subsurface/SubsurfaceSolver.cpp:4921`), with no dispersive flux. At 60 days
  C / C0 at 120 m is below 1e-4, so it plays no part.
- **Advection.** Each face carries the donor cell's dissolved concentration
  with the Darcy volume (`subsurface/SubsurfaceSolver.cpp:874`, `:1353`):
  first-order upwind.
- **Steady one-dimensional flow.** Unlisted edges are no-flow; the head rows
  and the per-cell `HG0` give the steady profile from the first step; the
  output confirms it (finding 6).
- **Time step.** Water and solute share one step per cell, the smallest of the
  saturated bound `C_GW A Sy / sum of conductances` (`:612`, C_GW 0.5), the
  column bound and the dispersion bound `min(0.5, C_DIFF) A / sum(D w / d)`
  (`:677`); with `LTS_TIERS 1` every cell takes the smallest. The steps the
  engine reports sit just under the saturated bound of the two HEAD-edge
  cells (finding 8); the dispersion bound, by its formula, is thousands of
  seconds here. The `.rpt` reports the step count and the mean step.
- **Reported concentration.** `subsurface/GroundwaterConcentration.hpp:34-47`
  and `output/Default2DOutputPlugin.cpp:1910` (finding 7).

## Manual against code

- `docs/manuals/engine/sections/Chapter2-InputFileReference.md:3845` marks
  `[GW_BOUNDARY_QUALITY]` as planned and `:3869` says active groundwater
  refuses its rows at initialisation. The engine accepted the rows and applied
  them: the report file books 77767 units of "Edge advective in", which is the
  edge inflow times C0. The design note
  `docs/design/groundwater-transport.md` describes the section as working.
- The same chapter, line 117, calls the `[GW_TRANSPORT_OPTIONS]` sections
  "authored but inert"; the section's own entry at line 3699 says the switch
  controls the running kernel, and the runs show dispersion acting.
- `docs/manuals/reference/quality/sections/Chapter11-PlannedFormulations.md:17`
  lists "boundary hydraulic bindings" for groundwater transport as not yet
  present; `[2D_AQUIFER_BOUNDARIES]` is implemented and documented in the input
  reference (line 3503).
- The design note writes the sorption relation with "bulk_density"; the input
  is grain density. The quality manual's equation 11-1 is written with grain
  density and agrees with the code.
- The 2D results file has no record at t = 0; the first is at the first report
  step. Not a disagreement, but a reader must not assume one.

## Not done

- A mesh finer than 1.25 m (finding 8).
- A fixed-concentration inlet. `[GW_BOUNDARY_QUALITY]` also accepts an imposed
  `MASSFLUX` series, which could carry the reference's own dispersive inlet
  flux; that would make the forcing depend on the answer and was not tried.
- The LAYERED transport mode, which reports dissolved concentration directly,
  and the second-order time scheme.
- The case's `definition.md` and `provenance.yaml` and the suite `README.md`
  still say that no case has been run against an engine. They are generated
  from the registry and pinned by `tests/test_analytical_literature.py`, which
  were not to be edited here.
- With an engine present the suite now returns FAIL cells, so
  `run_regression.py --suite analytical/groundwater` exits 1. Whether these
  cells should be marked as expected failures is open.
