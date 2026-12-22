# Scoring rules for Y3 (A Coruña facility), written before any engine run

Written 17 December 2026, 21:35 local. No engine run of this model had been started; the
mesh and deck generator did not exist yet. What had been looked at: the dataset's documents,
its measured series (to learn their layout and units) and the paper's text. The rules are
fixed here so that no choice below can be made after seeing which one flatters the engine.
Any later change is listed at the end with its time and reason.

Sources: Sañudo, Cea, Puertas, Naves and Anta (2024), Hydrological Processes 38(1) e15068
(CC BY 4.0), "the paper"; Zenodo record 7941067 (CC BY 4.0), "the dataset".

## What is measured, and three things about the data found before modelling

Twelve block tests (T1 to T12), 600 s each at 5 Hz, rain starting at 120 s. Per test: flow
into inlets 1 to 4, flow at the sewer outfall, nine surface depths. For T1 to T3 only: a
steady flow for the downstream grate (inlet 5) and for each of the four manhole lids, and a
roof hydrograph for each of the four roofs. T4 and T5 also carry roof hydrographs.

1. **Units.** The flow columns are labelled m3/s but hold litres per second. Evidence: T1's
   outfall plateau is 0.72 to 0.74; 30.3 mm/h on about 88 m2 is 0.74 l/s. Taken as l/s.
2. **Roof series.** In T1 to T3 the roof hydrographs fall from about 240 s, although the
   rain lasts until 360 s and the inlet and outfall series show it lasting until 360 s. So
   they were recorded under a shorter rain (about 120 s). In T6 to T12 the roof columns are
   empty. Roofs are therefore scored only where a series exists, and in T1 to T3 only up to
   240 s (rise and plateau). This is on the data-request list.
3. **Zero offsets.** Before the rain the Set 1 outfall reads −0.01 to −0.03 l/s. That is
   larger than the repeatability the paper quotes (0.004 l/s).

## Measured uncertainty used here

The paper gives: sensor resolution 0.13 mm; two repeats agreeing within 0.004 l/s for the
steady flows of T1 to T3; steady mass balance closing within 1 %. It gives no uncertainty
for a transient hydrograph, and the second repeat is not in the dataset. Bands used:

- Flow (a steady value or a peak): 0.004 l/s + 1 % of the measured value + the absolute
  mean reading of that channel over 0 to 100 s in the same test when the true flow then is
  zero (Set 1). For Set 2 the third term is the absolute difference of the channel's
  0 to 100 s mean between the two halves of that window (drift), since the flow is not zero.
- Volume over the scoring window: 1 % + (the zero-offset term × window length).
- Peak time: 2 s (1 s block means on both sides).
- Depth: 0.13 mm. This is the resolution, a lower bound on the true uncertainty.

## Baseline model (the one that is scored)

Geometry, all from the dataset: street surface from `SURFACE.asc` (5 cm DEM), clipped to the
street and pavement outlines of `surface_geometry_input_Iber.shp`; sewer from the SWMM
geometry files and Table 3 of the facility description; inlet rectangles, grate strip and
manhole circles from the same shapefile.

- Mesh: quadrilateral cells on a rectilinear grid with grid lines forced onto the outlines
  (domain edge, curbs, inlets, grate, inflow edges). Bed level bilinear from the DEM.
  Nominal sizes 10, 5 and 2.5 cm. The DEM is 5 cm, so the 2.5 cm mesh adds numerical
  resolution but no topographic detail.
- Roughness: street 0.016, roofs 0.025, pipes 0.008 (the paper's values). The dataset's
  SWMM geometry file carries 0.005 for pipes; the paper's text is followed.
- Rain on the street: the dataset's rain maps (30, 50, 80 mm/h), bilinear to cell centres,
  negative map values set to zero, applied per cell through the engine's forcing interface,
  switched on and off at the hyetograph times. Hyetographs (procedure document Figure 2 and
  the paper): H1/H2/H3 constant 30/50/80 for 240 s; H4 three 15 s bursts of 30, 50, 80 with
  45 s gaps; H5 bursts of 15, 30, 45 s at 50 with 45 s gaps; H6 six 30 s periods of
  30, 50, 80, 80, 50, 30. The burst times were read from a figure and checked against the
  measured roof hydrographs of T4 and T5 (peaks 60 and 75 s apart); H6 cannot be checked
  that way (no roof series) and is marked as read from the figure.
- Roofs: four SWMM subcatchments (non-linear reservoir, as in the paper), plan area and
  gutter length from the shapefile, slope from Table 1, 100 % impervious, no depression
  storage, each with its own rain gage carrying the map mean over its footprint, draining
  to the manhole Table 1 names.
- Inlets 1 to 4, the grate, the manholes: each is its own 1D node coupled to **every mesh
  cell whose centre lies inside the element's outline**, law `WEIR_ORIFICE` with the
  engine's `DEFAULT` coefficients, crest at the mesh bed (`CREST=MESH_BED`), the element's
  documented opening area and perimeter shared equally among its cells (the engine gives
  each mapped cell the whole structure, so `LID_OPEN_FRACTION` is set to 1/N; the totals
  then equal the documented 0.5 × 0.2 m, 2.5 × 0.13 m and 0.58 m diameter at every mesh
  size). `H_EPS` left at the engine default (0.02 m): the facility is near full scale.
  Inlet and grate nodes drain to their manhole through a 90 mm pipe. The pipe's length is
  the plan distance and its outlet level is an assumption (2 % fall); the inlet score uses
  the exchange through the grate cells, not the pipe flow, so this assumption cannot
  change an inlet score.
- Manhole lids: the paper says the lids were "partially sealed" and that their capacity
  was "manually calibrated" against the steady T1 to T3 manhole flows. The same split is
  used: one number, the open fraction of the lid (the same for all four), is chosen so the
  summed steady manhole inflow of **T2** matches the measurement, on the 5 cm mesh, in at
  most 8 runs. T1 and T3 are then a check of the calibration and T4 to T12 are validation.
  Manhole scores on T1 to T3 are labelled "calibrated". Beside this the two uncalibrated
  ends (lid fully open; manholes not coupled) are run on T2 and T5 and reported.
- Surface solver: `FULL_SWE`, first order (the paper solves the full shallow-water
  equations). Wet/dry: `DRY_DEPTH` 0.0001 m and `H_MOVE` 0.0001 m, the paper's single
  wet-dry threshold of 0.1 mm. The engine defaults (1 mm and 3 mm) are a sensitivity.
- Pond mode and spill: engine defaults (`FOOTPRINT`). The tests are not surcharged; any
  sewer-to-surface spill in a run is reported.
- Sewer: dynamic wave. Free outfall. No pipe inflow (the paper: not used).
- Set 2 surface inflow: 1.0 l/s at each generator edge (SD1, SD2), the paper's nominal
  figure, uniform along the edge, from the start of the simulation.
- Antecedent wetness (the paper: warm-up rain, then a dry spell): 120 s of the 50 mm/h map,
  300 s without rain, then the 600 s test window. The model's outfall flow at the start of
  the window is reported beside the measured one.

## Order of work, fixed in advance

1. **Coarse first**: one 10 cm run of T2 to get a wall time before anything finer.
2. **Routing step, by halving.** T2 (steady) and T4 (15 s bursts) on the 5 cm mesh at
   1 s (the paper's step), 0.5, 0.25 and 0.125 s, with the lid fraction at 1 (calibration
   comes after). The step used for everything after is the largest one for which halving
   moves no outfall peak, outfall volume, inlet peak or summed manhole inflow by more than
   its band. If none qualifies the smallest is used and every result is "step not settled".
3. **Lid calibration** on T2 as above.
4. **Scored runs**: T1 to T12 at 5 cm. Then T1 to T12 at 2.5 cm if the measured wall time
   says a test stays under one hour; otherwise only what fits and the rest is deferred.
   T2 and T4 also at 10 cm for the mesh series.
5. **Convergence check** (below), then **sensitivities**.

## Metrics

Model and measurement are both reduced to 1 s block means over the 600 s window. Flows in l/s.

- Per element (each inlet, each roof where a series exists, the outfall) and test:
  Nash-Sutcliffe efficiency (NSE), Kling-Gupta efficiency (KGE, 2009 form), mean absolute
  error (MAE, the paper's second measure), peak error (%), peak-time error (s), volume
  error (%). For Set 2 the peak and its time are those of the rain response; NSE and KGE
  are computed on the series as it is.
- Grate and manholes (T1 to T3): steady model flow, mean over 300 to 340 s, against the
  single measured steady value.
- Depth at each gauge: MAE in mm on the depth as recorded (the paper's measure), and
  separately on the rise above each series' own 60 to 110 s mean. The second removes the
  residual ponds the paper describes and is the fairer of the two; both are reported.
- Whole-facility water balance: rain plus inflow against outfall volume, and the engine's
  own 1D routing and 2D continuity errors, with the coupling suite's 2 % limit.
- **Element against outfall.** For each test: the mean NSE and mean absolute volume and
  peak error over inlets 1 to 4, beside the outfall's. And the direct test of cancelling:
  the sum of the four inlet volume errors (signed, in litres) beside the sum of their
  absolute values. If the signed sum is much smaller than the absolute sum, element errors
  cancel on the way to the outfall; if they are equal, they do not.

No pass threshold is set for NSE, KGE or MAE: the paper gives none. They are reported and
set beside the Iber-SWMM figures the paper states (outfall mean NSE 0.93 and MAE 0.05 l/s
over Set 1; depth MAE about 0.5 mm at DS3, DS5, DS6, 1.2 mm at DS4, 1.9 mm at DS7; the
volume shares of Table 2). A peak, steady value or volume is **inside the band** when model
minus measurement is within the band above.

## Convergence rule (carried over from Y2)

A result at cell size h and routing step dt is **numerically settled** only if the same
test at half the cell size (same step) and at half the step (same cell size) each move it by
no more than its measured band. If the finer run does not exist the check is "not shown",
which does not count as settled. A result **passes** only when it is settled and inside the
band. Inside the band but not settled is reported as exactly that. NSE, KGE and MAE carry
no band; they are quoted with the settled status of that element's peak and volume.

Specific to this rig, reported whatever the outcome: capture by each inlet, by the grate
and by the manholes on the three meshes for T2 and T4. On the Sheffield rig the draining
exchange halved with every halving of the cells; the multi-cell mapping above is meant to
avoid that, and whether it does is a result, not an assumption.

## Explored, not scored

Run on T2 and T4 at 5 cm unless stated, reported as a spread beside the baseline; none
replaces the baseline whichever fits better:

- coupling law `ORIFICE` (engine default, Cd 0.65, the same shared areas);
- one mapped cell per element (at its centre) instead of the footprint, at 10, 5 and 2.5 cm;
- `H_EPS` scaled down (0.02/6 m, the value the engine's Rubinato decks use);
- `COUPLING_POND_MODE CHAMBER`;
- surface solver `LOCAL_INERTIAL` (engine default) and `DIFFUSIVE_WAVE`;
- wet/dry thresholds at the engine defaults;
- rain through rain gages (`RAINFALL_MODE SYSTEM`, one gage, the street mean) instead of
  the per-cell map;
- pipe roughness 0.005 (the dataset's file);
- Set 2 only (T8, T10): surface inflow set to half the measured pre-rain outfall flow at
  each edge instead of the nominal 1.0 l/s.

## Failures

Every run that errors, breaks the 2 % continuity limit, spills from the sewer, is not
settled, or misses a band is listed in the report. No tolerance is widened.

## Changes after this point

- 17 Dec 2026, before any engine run: the gage-rain sensitivity uses `RAINFALL_MODE
  NEAREST_NEIGHBOUR` with only the street gage given a location, not `SYSTEM`. Reason: `SYSTEM`
  would average the four roof gages into the street rain. No result had been seen.
- 17 Dec 2026, after the routing-step pilot (8 runs, lid 1, 5 cm): **routing step 1 s** chosen
  by the declared rule. Between 1 s and 0.125 s the T2 and T4 outfall peaks move by at most
  0.001 l/s, volumes by 0.1 l, inlet peaks by 0.0005 l/s and manhole volume by 0.04 l, all far
  inside the bands.
- Same date, seen in that pilot and therefore a result, not a choice: with the lids fully open
  (fraction 1, the upper end of the calibration range) the T2 summed steady manhole inflow is
  0.081 l/s against 0.187 l/s measured. The one calibration number cannot reach the target
  because it cannot exceed 1. **The calibration fails**; the baseline keeps fraction 1 (the
  nearest allowed value), one run at 0.5 is made to show the direction, and no other
  parameter is introduced to close the gap. Manhole scores are reported as failures.
- 20 December 2026, after all results, from the review of the pull request: the street gage of the
  gage-rain sensitivity had been placed at (0, 0), which the engine reads as not located, so its
  two runs used the mean of all five gages after all. The gage is moved and the T2 and T4 runs
  are repeated. One sensitivity is added for T2 and T4: manholes, inlet boxes and grate box as
  storage nodes with their plan areas (0.454, 0.074 and 0.325 m²) instead of junctions, to find the
  cause of the 1D continuity error. The baseline and its scores do not change.
