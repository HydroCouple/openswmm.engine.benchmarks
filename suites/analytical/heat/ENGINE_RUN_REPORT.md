# analytical/heat: first engine run

Date: 2026-12-22.

Engine: `openswmm.engine 6.0.0-alpha.4` (the `--version` line), the
executable `install/Darwin/bin/openswmm` of the engine checkout, built
2026-12-21 15:32 at or just after commit `01f61490`. The checkout stood at
`swmm6_rel` @ `161c02ed`; no transport, reaction or heat source changed
between the two commits. Platform: macOS, arm64.

Reproduce, from the repository root:

```
OPENSWMM_EXE=<engine checkout>/install/Darwin/bin/openswmm python run_regression.py --suite analytical/heat
```

The run takes about two minutes. It writes `results/analytical_heat/scores.json`,
`results/analytical_heat/report.md` and one folder per run under
`results/analytical_heat/runs/` with the deck, the report and the output.
Summary of this run: `PASS:49 SKIP:3`. No tolerance, reference value or deck
was changed to alter a verdict. The tolerances are the proposals of each
`definition.md`.

The decks are written by `decks.py`, the graders are in `grade.py`, and the
list of variants is in `enginerun.py`.

## pond-equilibrium-temperature

Proposed tolerances: final temperature 0.02 degC, series 0.05 degC, time
constant 0.02 (fraction). Routing step 60 s unless the variant names one.
Thirty days, hourly reports (four-hourly for the 14400 s variant).

| variant | solver | final T error (degC) | series max error (degC) | time constant error | verdict |
|---|---|---|---|---|---|
| warm-sunny | LEGACY | 7.8e-07 | 2.2e-05 | 0.00061 | PASS |
| warm-sunny | EULERIAN_ARD | 7.8e-07 | 2.2e-05 | 0.00061 | PASS |
| warm-sunny | LAGRANGIAN | 7.8e-07 | 2.2e-05 | 0.00061 | PASS |
| warm-sunny/dt=14400s | LEGACY | 7.8e-07 | 0.0009 | 0.00064 | PASS |
| warm-sunny/dt=3600s | LEGACY | 7.8e-07 | 6.9e-05 | 0.00062 | PASS |
| warm-sunny/dt=900s | LEGACY | 7.8e-07 | 2.4e-05 | 0.00061 | PASS |
| warm-sunny/dt=10s | LEGACY | 7.8e-07 | 2.2e-05 | 0.00061 | PASS |
| cool-overcast | LEGACY | 3.2e-07 | 4.1e-05 | 0.0012 | PASS |
| cool-overcast | EULERIAN_ARD | 3.2e-07 | 4.1e-05 | 0.0012 | PASS |
| cool-overcast | LAGRANGIAN | 3.2e-07 | 4.1e-05 | 0.0012 | PASS |
| cool-overcast/dt=14400s | LEGACY | 3.2e-07 | 0.0047 | 0.0012 | PASS |
| cool-overcast/dt=3600s | LEGACY | 3.2e-07 | 0.00025 | 0.0012 | PASS |
| cool-overcast/dt=900s | LEGACY | 3.2e-07 | 2.5e-05 | 0.0012 | PASS |
| cool-overcast/dt=10s | LEGACY | 3.2e-07 | 4.1e-05 | 0.0012 | PASS |
| shaded-reach | LEGACY | 3.3e-05 | 8.2e-06 | 0.0024 | PASS |
| shaded-reach | EULERIAN_ARD | 3.3e-05 | 8.2e-06 | 0.0024 | PASS |
| shaded-reach | LAGRANGIAN | 3.3e-05 | 8.2e-06 | 0.0024 | PASS |
| shaded-reach/dt=14400s | LEGACY | 3.3e-05 | 9.4e-05 | 0.0024 | PASS |
| shaded-reach/dt=3600s | LEGACY | 3.3e-05 | 1.1e-05 | 0.0024 | PASS |
| shaded-reach/dt=900s | LEGACY | 3.3e-05 | 8.2e-06 | 0.0024 | PASS |
| shaded-reach/dt=10s | LEGACY | 3.3e-05 | 8.2e-06 | 0.0024 | PASS |

Findings:

- The three transport solvers give the same numbers to every digit shown. A
  storage node with no flow has no transport, so the solver option does not
  act on this case.
- The final temperature does not depend on the routing step: it is the same
  32-bit number at 14400, 3600, 900, 60 and 10 s.
- The "final T error" of `shaded-reach`, 3.3e-05 degC, is not an engine
  error. That set approaches equilibrium slowly enough that after 30 days
  the exact solution is still 3.4e-05 degC away; the reference's own
  integration gives that number.
- The "time constant error" is not an engine error either. The same fit
  applied to the reference's own solution gives 0.00064, 0.00116 and 0.00243
  for the three sets: it is the difference between the e-folding time over
  hours 160 to 240 and the linearised time constant at equilibrium.
- Approach against routing step. With the engine's default variable step the
  series error does not fall steadily (cool-overcast: 0.0047, 0.00025,
  2.5e-05, 4.1e-05, 4.1e-05 degC at 14400, 3600, 900, 60, 10 s). The floor
  is a reporting offset of half a second, described under the two-body case.
  With `VARIABLE_STEP 0` (a scratch run, not a suite cell) the error falls
  by four for each halving of the step, which is second order:

  | routing step (s) | warm-sunny | cool-overcast | shaded-reach |
  |---|---|---|---|
  | 14400 | 8.9e-04 | 4.7e-03 | 8.9e-05 |
  | 7200 | 2.2e-04 | 1.1e-03 | 2.2e-05 |
  | 3600 | 5.4e-05 | 2.8e-04 | 5.3e-06 |
  | 1800 | 1.4e-05 | 6.9e-05 | 1.5e-06 |
  | 900 | 2.9e-06 | 1.7e-05 | 9.7e-07 |

  Series maximum error in degC. Near 1e-06 degC the 32-bit output sets the
  floor. The final temperature is the same at every step. Script:
  `tests/_work/vv_literature/engine_runs_heat/supplement.py`.
- A four-hour step stays within a tenth of the series tolerance.

Setup, and departures from the case text:

- The deck is in US units (CFS; air temperature in degF, wind in mph), which
  are the engine's native units for climate data. In SI the engine converts
  wind with 1.608 km/h per mph (`src/engine/core/UnitConversion.hpp:86`),
  not 1.609344; US units avoid that 0.08 % difference.
- The engine refuses a model with no outfall (ERROR 145). The deck adds an
  outfall and a conduit whose inlet is above the water, which never flows.
- A routing step above five minutes needs `WET_STEP` set to it, or the engine
  reduces the routing step to the wet-weather step (WARNING 07). The report
  step is raised to the routing step when that is longer (ERROR 195
  otherwise).
- The case text names `[WINDSPEED]` as a section. Wind and humidity are rows
  of `[TEMPERATURE]` (`WINDSPEED MONTHLY ...`, `HUMIDITY <percent>`).

## bed-two-body-relaxation

Proposed tolerances: each temperature 0.02 degC, energy closure 1e-04
(fraction). Routing step 60 s unless the variant names one. Thirty days,
reports every ten minutes (hourly for the 3600 s variant).

| variant | solver | water max error (degC) | bed max error | energy closure | implied bed max error (degC) | verdict |
|---|---|---|---|---|---|---|
| v_hyp=0 | LEGACY | 4.3e-05 | not graded | not graded | 0.00051 | PASS |
| v_hyp=0 | EULERIAN_ARD | 4.3e-05 | not graded | not graded | 0.00051 | PASS |
| v_hyp=0 | LAGRANGIAN | 4.3e-05 | not graded | not graded | 0.00051 | PASS |
| v_hyp=0/dt=3600s | LEGACY | 4.3e-05 | not graded | not graded | 0.021 | PASS |
| v_hyp=0/dt=5s | LEGACY | 4.3e-05 | not graded | not graded | 0.00051 | PASS |
| v_hyp=5e-06 | LEGACY | 7.1e-05 | not graded | not graded | 0.002 | PASS |
| v_hyp=5e-06 | EULERIAN_ARD | 7.1e-05 | not graded | not graded | 0.002 | PASS |
| v_hyp=5e-06 | LAGRANGIAN | 7.1e-05 | not graded | not graded | 0.002 | PASS |
| v_hyp=5e-06/dt=3600s | LEGACY | 7.1e-05 | not graded | not graded | 0.078 | PASS |
| v_hyp=5e-06/dt=5s | LEGACY | 7.1e-05 | not graded | not graded | 0.002 | PASS |

Findings:

- The verdict is for the water temperature only. The engine does not write
  the bed temperature to the output file or the report, and the C API has no
  call that returns it. The bed column and the energy closure, which needs
  the bed temperature, are not graded.
- "Implied bed" is a diagnostic, not a grade: the bed temperature that the
  water's own heat balance implies, T_b = T_w + (rho c R / G_wb) dT_w/dt, by
  central differences of the reported water temperature, against the
  reference bed column. Its error (5e-04 and 2e-03 degC at ten-minute
  reports) is the differencing error; the larger values of the 3600 s
  variants come from their hourly reports.
- The water error is the same at 3600, 60 and 5 s, as expected of the exact
  matrix-exponential step, and the same for the three solvers (the water
  does not move).
- The 4.3e-05 and 7.1e-05 degC are a reporting offset, not a solution error.
  With the default variable step the first routing step is the minimum step
  of 0.5 s (`src/engine/hydraulics/DynamicWave.cpp:5891`), every later step
  ends half a second after a whole step, and the temperature written at a
  report time is the state at the end of the step that crosses it, without
  the interpolation that flows and depths get
  (`src/engine/core/SWMMEngine.cpp:8925-8926`, `8986-8987`). Evidence for
  v_hyp = 0 over the first 400 reports: against the exact solution half a
  second later the error is 9.5e-07 degC; with `VARIABLE_STEP 0` it is
  9.5e-07 degC against the exact solution at the report time. The
  v_hyp = 5e-06 variant was not rerun this way.

Setup: one open rectangular conduit 1 m wide holding 0.5 m of water between
two junctions at one level, 100 m long (hydraulic radius 0.25 m; the reported
volume over the wetted perimeter gives 0.2500000 m), no inflow, flow zero in
every report. Bed start temperature left at its default. US units. An
outfall hangs off the reach by a conduit that never flows.

## bed-daily-signal

Proposed tolerances: amplitude ratio 0.02 (fraction), lag 0.1 h, mean bed
temperature 0.05 degC. `LEGACY` solver, routing step 1 s unless named,
thirty days, the last two graded, five-minute reports.

| variant | solver | water amplitude (degC) | ratio, engine | ratio error | lag error (h) | mean bed error (degC) | resolution | verdict |
|---|---|---|---|---|---|---|---|---|
| inferred/bed=0.05m/v_hyp=0 | LEGACY | 2.39 | 0.9606 | 5.1e-05 | 0.00011 | 2.4e-07 | 4.2e-05 | PASS |
| inferred/bed=0.05m/v_hyp=5e-06 | LEGACY | 2.39 | 0.9732 | 3.8e-05 | 7.8e-05 | 1.6e-07 | 3.1e-05 | PASS |
| inferred/bed=0.05m/v_hyp=2e-05 | LEGACY | 2.4 | 0.9868 | 2.2e-05 | 4.1e-05 | 9.7e-08 | 1.7e-05 | PASS |
| inferred/bed=0.1m/v_hyp=0 | LEGACY | 2.08 | 0.7828 | 0.00012 | 0.0004 | 4.7e-07 | 0.0001 | PASS |
| inferred/bed=0.1m/v_hyp=5e-06 | LEGACY | 2.02 | 0.8964 | 7.7e-05 | 0.00019 | 2.2e-07 | 5.4e-05 | PASS |
| inferred/bed=0.1m/v_hyp=2e-05 | LEGACY | 2.01 | 0.9695 | 3.7e-05 | 7e-05 | 1.4e-07 | 2.2e-05 | PASS |
| inferred/bed=0.2m/v_hyp=0 | LEGACY | 2.23 | 0.3215 | 0.00018 | 0.0021 | 5.5e-07 | 0.00051 | PASS |
| inferred/bed=0.2m/v_hyp=5e-06 | LEGACY | 1.77 | 0.6235 | 0.00014 | 0.00044 | 3.7e-07 | 0.00011 | PASS |
| inferred/bed=0.2m/v_hyp=2e-05 | LEGACY | 1.53 | 0.9022 | 7.1e-05 | 0.0001 | 1.3e-07 | 2.8e-05 | PASS |
| inferred/bed=0.5m/v_hyp=0 | LEGACY | 2.63 | 0.05496 | 0.0016 | 0.028 | 8.3e-05 | 0.0074 | PASS |
| inferred/bed=0.5m/v_hyp=5e-06 | LEGACY | 1.86 | 0.2377 | 0.00025 | 0.0015 | 4.8e-07 | 0.00038 | PASS |
| inferred/bed=0.5m/v_hyp=2e-05 | LEGACY | 1.1 | 0.6286 | 0.00017 | 1.1e-05 | 1.5e-07 | 4.4e-05 | PASS |
| inferred/bed=0.2m/v_hyp=5e-06/dt=10s | LEGACY | 1.77 | 0.6227 | 0.0014 | 0.00025 | 4.2e-06 | 0.0005 | PASS |
| (case) | EULERIAN_ARD |  |  |  |  |  |  | SKIP |
| (case) | LAGRANGIAN |  |  |  |  |  |  | SKIP |

This case is not run as its definition states, in two respects.

1. The water is not a prescribed 18 +- 4 degC sinusoid. No input file can
   prescribe a water temperature in time: `[HEAT_SOURCES]` refuses a time
   series, `[INFLOWS]` rows for `__TEMPERATURE__` are read and then ignored
   with a warning, and the node temperature override exists only in the
   runtime forcing API. The deck uses the route the definition names: two
   inflows of constant temperature (22 and 14 degC) whose flows vary in
   opposition at constant total flow, joined through `DUMMY` conduits. The
   mixed inflow is the intended sinusoid (mean 18.00000, amplitude 4.00000,
   fit residual 5e-07 degC). The water in the reach is not: the reach has
   volume and a bed, so its water has mean 17.72 to 17.77 degC and amplitude
   1.10 to 2.63 degC, depending on the bed. The reference is the response of
   the bed relative to the water above it, so the grade uses the simulated
   water of the reach, as the definition allows. The mean bed temperature is
   compared at the simulated water mean, not at 18 degC.
2. The bed temperature is not read, because the engine does not write it. It
   is inferred from the heat balance of the water in the reach, taken as one
   mixed body (which is what the `LEGACY` solver computes): the heat the
   inflow brings, less the heat the water stores, is the flux to the bed,
   and the bed temperature is the water temperature less that flux over the
   reference's own water-bed conductance. A bed with the wrong capacity,
   ground conductance or hyporheic term gives a wrong inferred ratio and
   lag. The water-bed conductance itself is taken from the reference in the
   last step. Treat these cells as a check of the bed's effect on the water,
   not as a direct reading of the bed.

"Resolution" is the same inference on a run with the bed switched off, as a
fraction of the amplitude ratio: what the method reports when there is no
bed flux. A variant is graded only when it is below half the ratio
tolerance; all are.

Findings:

- All twelve combinations of bed thickness and hyporheic velocity agree with
  the reference within 0.2 % in ratio, 0.03 h in lag and 1e-04 degC in mean.
  The weakest is the 0.5 m bed with no hyporheic flow, where the bed
  amplitude is 5 % of the water's.
- At a 10 s routing step the ratio error grows from 1.4e-04 to 1.4e-03. The
  residual flux of the control run grows with it, from 0.0025 to 0.011
  W/m2/K, so the inference itself is coarser at the longer step. How much of
  the change is the engine's was not isolated.
- `EULERIAN_ARD` and `LAGRANGIAN` are `SKIP`: they resolve the reach along
  its length, the one-body balance does not hold, and there is no bed
  temperature to read.

Setup: open rectangular reach 2 m wide, 0.10 m deep (held by a fixed outfall
stage), 500 m long, 0.008 m3/s; hydraulic radius 0.092 m. US units.

## ground-column-daily-signal

Proposed tolerances: amplitude ratio 0.05 (fraction), lag 0.25 h, damping
depth 0.03 (fraction). The engine model is experimental. Routing step 15 s
unless named; twenty days, the last one graded. The solver column is
`porous-ground` because `QUALITY_SOLVER` does not govern the mesh aquifer.

| variant | solver | depths graded | ratio max error | lag max error (h) | damping depth error | verdict |
|---|---|---|---|---|---|---|
| alpha=3e-07 | porous-ground | 3 | 0.0029 | 0.013 | 0.0014 | PASS |
| alpha=6e-07 | porous-ground | 4 | 0.0021 | 0.0088 | 0.00096 | PASS |
| alpha=1e-06 | porous-ground | 4 | 0.0011 | 0.007 | 0.00084 | PASS |
| alpha=6e-07/dt=60s | porous-ground | 4 | 0.004 | 0.02 | 0.0018 | PASS |
| alpha=6e-07/dt=300s | porous-ground | 4 | 0.014 | 0.08 | 0.0061 | PASS |

Findings:

- The damped wave is reproduced at the three diffusivities: amplitude within
  0.3 %, lag within one minute, damping depth within 0.15 %.
- The errors grow with the routing step (ratio 0.0021, 0.0040, 0.014 at 15,
  60, 300 s for alpha = 6e-07). Two causes, both read from the source: the
  conduction step is backward Euler, and the surface temperature is sampled
  once per routing step at its start, so the column lags the boundary by
  about one routing step.
- Depths are graded where the reference amplitude ratio is above 0.05, as the
  definition says: 0.05, 0.10, 0.20 m, and 0.30 m for the two larger
  diffusivities.

Setup: an SI deck with a two-triangle dry mesh over a saturated aquifer
1.28 m thick, porosity 0.40, 128 thermal layers of 1 cm, adiabatic base, the
surface temperature as a time series with five-minute knots. The engine has
no diffusivity input: the grain conductivity is chosen so that the engine's
own mixing rules, (1 - n) lambda_s + n lambda_w over (1 - n) rho_s c_s +
n rho_w c_w, give the tabulated diffusivity. Layer temperatures come from
the 2D HDF5 output (`REPORT_2D_VARIABLES ... HEAT`) at layer centres and are
interpolated to the tabulated depths; the surface amplitude is taken as
prescribed.

## stream-temperature-dataset

`SKIP`: planned, no dataset selected. Untouched.

## Questions settled from the engine source

Paths are under `src/engine` of the engine checkout unless they start with
`include`.

| question | answer | where |
|---|---|---|
| Where surface and radiative exchange act | On storage nodes (area and volume from the storage curve, so area over volume is 1 / depth for vertical sides) and on open conduits (top width x length x barrels over the link volume). Junctions and outfalls have no surface. | `transport/components/HeatFluxModules/HeatFluxes.cpp:173-191`, `204`, `237` |
| The update | One linearised, semi-implicit relaxation against the summed flux, slope by a 1e-03 degC probe | `SurfaceExchange.cpp:95`, `SurfaceExchange.hpp:119` |
| Constants | Bowen 0.061, Stefan-Boltzmann 5.67e-08, Kelvin offset 273.15: as the references assume | `SurfaceExchange.hpp:83`, `RadiativeExchange.hpp:83`, `core/Constants.hpp:119` |
| Bed contact area | wetted perimeter (area over hydraulic radius) x length x barrels; water capacity rho c_p x link volume, so rho c_p x hydraulic radius per unit bed area: as the cases assume | `BedExchange.cpp:290-316`, `450-453` |
| Bed step | exact step of the water-bed pair; a bed exists under conduits only | `BedExchange.cpp:128`, `HeatFluxes.cpp:251` |
| Bed temperature in the outputs | Not written. It is held in `bed_state.link_temp` and saved only in a checkpoint, which the command line cannot request; the heat C API has no getter | `data/BedZoneData.hpp:170`, `core/SWMMEngineCheckpoint.cpp`, `include/openswmm/engine/openswmm_heat.h` |
| A water temperature in time | Not from an input file. `[HEAT_SOURCES] TIMESERIES` is refused; `[INFLOWS] __TEMPERATURE__` rows are ignored with a warning; the node override is forcing-API only | `transport/components/HeatModule/HeatComponent.cpp:1158-1159`, `hydrology/Inflow.cpp:234-241`, `core/SWMMEngine.cpp:2660-2663` |
| Holding water still | A storage node with no connected flow (pond); a conduit between two junctions at one level (bed). Every model needs an outfall (ERROR 145) | run on the engine |
| Ground column | Reachable from an input file: `[GW_TRANSPORT_OPTIONS] THERMAL_MODEL POROUS_EQUILIBRIUM`, `THERMAL_LAYERS`, `SURFACE_THERMAL_BC TIMESERIES`, `DEEP_THERMAL_BC ADIABATIC`; layer temperatures in the 2D HDF5 output | `2d/gw/GwTransportSections.cpp:319-327`, `399-432`; `2d/heat/PorousHeat.cpp:28-38`, `96-135`; `2d/heat/GroundHeat.cpp:619-625`; `2d/output/Default2DOutputPlugin.cpp:1564-1581` |

## Where the manuals and the code differ

- Quality manual, section 9.3.2, names `[WINDSPEED]` as a section and "the
  humidity series". The code reads `WINDSPEED` and `HUMIDITY` as rows of
  `[TEMPERATURE]` (`input/handlers/HydrologyHandler.cpp:397`, `419`). The
  input reference (engine manual, Chapter 2) lists the `WINDSPEED` row and
  has no `HUMIDITY` row.
- Quality manual, section 9.3.6, has a note that the land-cover longwave
  term uses the air temperature, while its own key table lists
  `LANDCOVER_TEMPERATURE`, which the code honours
  (`RadiativeExchange.cpp:201`). The cases leave it unset, so the two agree
  here.
- The quality manual does not state the Bowen coefficient, the
  Stefan-Boltzmann constant or the Kelvin offset.
- The engine manual, Chapter 2, calls the groundwater-transport sections
  "authored but inert" and does not list `THERMAL_MODEL`, `THERMAL_LAYERS`,
  `THERMAL_MAX_STEP` or `DEEP_THERMAL_BC ADIABATIC`. They are read and they
  act: the ground column above runs on them.
- The manuals do not say that an SI wind speed is converted with 1.608, or
  that a reported temperature is the end-of-step value and not interpolated
  to the report time.
- `[INFLOWS]` accepts a `__TEMPERATURE__` row without error and ignores it
  at run time with a warning.

## Not done

- The bed temperature and the energy closure of the two-body case, and a
  direct bed reading for the daily case: not observable from the command
  line. Grading them needs an output variable, an API getter, or a harness
  that drives the engine through its library.
- `bed-daily-signal` under `EULERIAN_ARD` and `LAGRANGIAN`.
- The ground column with partly saturated ground, and its explicit (RK2)
  time-stepping route, which was far slower in a probe (216 s of wall time).
- The status lines of the generated `definition.md` and `provenance.yaml`
  files and the case table of the README still say that no engine run
  exists. They come from the shared generator, which this work did not
  change.
