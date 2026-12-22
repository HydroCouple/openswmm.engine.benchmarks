# Y3: A Coruña BLOCK facility, rainfall to sewer through inlets, grate and manholes

Engine `4eb5ff84`, CPU backend, 3 threads, Intel Core i5-1038NG7. 82 runs, all completed, 1.5 h
of wall time in total. Rules: `scoring_rules.md` (written before the first run; four dated
entries were added afterwards and are listed in section 8). Every number below comes from
`tables.md` and the CSV files beside this report, which `suites/coupling/coruna/report.py`
regenerates.

The two `gage_rain` and two `storage_nodes` runs were made on 20 December 2026 on an Apple M1 Max
with the same engine commit. The T2 and T4 baselines rerun there match the rows here in every
printed digit. That machine was busy, so the wall times of those four runs are not comparable
with the others.

## 1. What was tested

A full-size street section (49.5 m² of street, four roofs of 38.9 m²) under a rain simulator.
Water reaches the sewer through four kerb inlets, one long grate, four partly sealed manhole
lids and the four roof downpipes, and leaves at one outfall. Twelve tests: T1–T6 rain only,
T7–T12 the same rain plus about 1 l/s of surface inflow at each of two points. Measured: flow
into inlets 1–4 and at the outfall (all tests), roof runoff (T1–T5 only, partly), nine surface
depth gauges, and one steady value for the grate and each manhole in T1–T3. See
`data_inventory.md`.

The model: a 2D street mesh built from the dataset's elevation model, rain applied cell by cell
from the measured rain maps, roofs as subcatchments, and every inlet, the grate and each manhole
as a 1D node coupled to the mesh cells inside its outline. Physical parameters are the paper's.
It is a reconstruction, not the authors' Iber-SWMM model.

## 2. Headline

| Question | Answer |
|---|---|
| Did every test run? | Yes, 12 of 12 at 5 cm and at 2.5 cm cells. No exclusions. |
| Run time at 2.5 cm | 2 to 5.5 minutes per test (budget: 1 hour). |
| Element-tests inside both uncertainty bands and settled | **4 of 80** (outfall T3 and T8, inlet 4 T9, roof 3 T5). |
| Outfall hydrograph shape | Good for steady rain (NSE 0.86–0.90 in T1–T3, 0.85 in T6); poor for short bursts (0.49 in T4, 0.74 in T5). |
| Individual inlets | Wrong by 20–60 % in volume in most tests; inlets 2 and 3 take too much, inlet 4 too little. |
| Manholes | Take about half the measured flow even with lids fully open. The planned calibration could not reach the target and **failed**. |
| Do element errors cancel at the outfall? | **Yes, largely.** The outfall looks far better than the elements feeding it (section 5). |
| Does the result depend on the routing step? | No (1 s to 0.125 s: no change beyond the third digit). |
| Does it depend on the cell size? | Outfall: no. Inlet split: slightly, and outside the tight bands for most inlet volumes. |
| Against Iber-SWMM | Outfall error about twice Iber-SWMM's in rain-only tests, equal with surface inflow; inlet 3 clearly worse; depths comparable. |

The bands are tight (0.004 l/s + 1 % + sensor offset), taken from the paper's repeatability
figure. A "no" in the band columns means "outside measurement uncertainty", not "useless".

## 3. Outfall (5 cm cells)

| Test | NSE | KGE | MAE (l/s) | Iber-SWMM MAE (printed) | Peak error | Peak time error (s) | Volume error | Passes |
|---|---|---|---|---|---|---|---|---|
| T1 | 0.86 | 0.84 | 0.075 | 0.04 | −5 % | −11 | +14 % | no |
| T2 | 0.89 | 0.90 | 0.113 | 0.06 | −2 % | −22 | +7 % | no (volume) |
| T3 | 0.90 | 0.94 | 0.152 | 0.09 | −2 % | −27 | +3 % | yes |
| T4 | 0.49 | −0.20 | 0.055 | 0.03 | +44 % | −26 | +118 % | no |
| T5 | 0.74 | 0.58 | 0.083 | 0.05 | +16 % | −24 | +41 % | no |
| T6 | 0.85 | 0.88 | 0.146 | 0.08 | +4 % | −22 | +9 % | no |
| T7 | 0.69 | 0.86 | 0.128 | 0.12 | −3 % | −73 | −3 % | no |
| T8 | 0.78 | 0.85 | 0.161 | 0.16 | +1 % | −2 | −1 % | yes |
| T9 | 0.80 | 0.85 | 0.235 | 0.24 | +3 % | −137 | +1 % | no (peak) |
| T10 | −0.39 | 0.67 | 0.146 | 0.15 | +4 % | −29 | −5 % | no |
| T11 | 0.11 | 0.68 | 0.185 | 0.17 | +4 % | −25 | −5 % | no |
| T12 | 0.73 | 0.84 | 0.242 | 0.24 | +4 % | −15 | −4 % | no |

Three things stand out (figures `hydrographs_set1.png`, `hydrographs_set2.png`):

1. **The model's outfall responds 20–30 s too early**, rising and falling. The inlet hydrographs
   start on time, so the rain timing is right; the delay is between the inlets and the outfall
   gauge. Its cause is not established (sewer travel time, the connection pipes whose levels
   were assumed, or the response of the outfall measurement). Peak-time errors of the steady
   tests (T1–T3, T7–T9) are not meaningful: the peak is a flat plateau. Part of it is the water
   held in the manholes and inlet boxes: with these as storage nodes of their real plan area
   (sensitivity `storage_nodes`) the T4 peak is 8 s early instead of 26 s, and the outfall NSE
   rises from 0.89 to 0.98 in T2 and from 0.49 to 0.66 in T4.
2. **Short bursts are over-predicted.** In T4 (three 15 s bursts) the model delivers all 59 l of
   rain to the outfall; about 28 l were measured. The roofs in the same test are within 10 % in
   volume, so the missing water is on the street. Candidates, none verified: wetting and
   retention on the real street that the model does not have, valves that deliver less than the
   nominal rain in a 15 s burst, and the outfall sensor's negative zero offset (about 7 l over
   the window, already in the band). Storage nodes bring the T4 peak down from 0.475 to
   0.367 l/s (0.329 measured) but leave the volume at 61 l, so the peak is partly a storage
   question and the volume is not.
3. **Set 2 baseline**: the measured outfall before rain is 2.04–2.12 l/s, the model's is the
   nominal 2.00. Because the rain adds little on top of 2 l/s, this offset drags NSE down
   (T10, T11) while MAE stays equal to Iber-SWMM's. Setting each inflow to half the measured
   pre-rain outfall (sensitivity, `variants.csv`, variant `sd_lps`) lifts the T10 outfall NSE
   from −0.39 to 0.30 and leaves T8 at 0.77; it is not the baseline.

## 4. Elements

Volume error per inlet, 5 cm cells (full scores, 2.5 cm values and roofs in `tables.md`):

| Test | Inlet 1 | Inlet 2 | Inlet 3 | Inlet 4 |
|---|---|---|---|---|
| T1 | +94 % | +62 % | +59 % | −17 % |
| T2 | +11 % | +62 % | +48 % | −20 % |
| T3 | +11 % | +47 % | +35 % | −17 % |
| T4 | +560 % | +71 % | +225 % | +10 % |
| T5 | +56 % | +82 % | +118 % | +18 % |
| T6 | −15 % | +54 % | +48 % | −17 % |
| T7 | +13 % | +15 % | +44 % | −5 % |
| T8 | +20 % | +32 % | +44 % | −1 % |
| T9 | +17 % | +29 % | +37 % | −1 % |
| T10 | +13 % | +16 % | +52 % | −12 % |
| T11 | +10 % | +18 % | +51 % | −13 % |
| T12 | +7 % | +19 % | +42 % | −13 % |

Inlet 1 carries very little water in the rain-only tests (0.02–0.1 l/s), so its percentages are
large on small numbers; its absolute error is 0.004–0.007 l/s, the same as Iber-SWMM's.

Steady grate and manholes, T2 (T1 and T3 are alike):

| Element | Measured (l/s) | Model 5 cm | Model 2.5 cm |
|---|---|---|---|
| Grate | 0.095 | 0.108 (+13 %) | 0.100 (+5 %, in band) |
| Manhole 1 | 0.053 | 0.030 (−44 %) | 0.030 |
| Manhole 2 | 0.049 | 0.013 (−73 %) | 0.015 |
| Manhole 3 | 0.054 | 0.028 (−48 %) | 0.035 |
| Manhole 4 | 0.030 | 0.010 (−67 %) | 0.009 |
| All manholes | 0.187 | 0.081 (−56 %) | 0.089 (−53 %) |

Share of the steady inflow by pathway, T2: this model 43.0 / 8.5 / 6.4 / 42.0 % (inlets / grate
/ manholes / roofs); Iber-SWMM 38.3 / 6.6 / 13.2 / 41.9; measured 36.6 / 7.4 / 14.6 / 41.3.
The water the manholes fail to take is taken by the inlets downstream of them.

**Calibration outcome.** The plan was to choose one number, the open fraction of the manhole
lids, so that the summed manhole flow of T2 matches. With the lids fully open the model reaches
0.081 of 0.187 l/s, and at half open 0.052 l/s. The number cannot exceed 1, so the target is out
of reach. The baseline keeps fully open lids; no other parameter was introduced to close the
gap. The sensitivity runs show which engine options move the manhole capture: the smaller
regularisation head (`H_EPS` 0.0033 m) raises T2 manhole volume from 19 to 28 l, the diffusive
surface solver to 33 l, against about 45 l measured. Neither was chosen as baseline, because
they were tried after seeing the result. For `H_EPS` there is also a reason that does not depend
on the result: the engine manual gives the 0.02 m default for field-scale heads and asks for a
smaller value in a laboratory rig. The facility is full size in plan, but the water is
millimetres deep. At a head of 7.7 mm the default passes 0.81 of the flow of the plain formula.
A future set of runs should fix `H_EPS` from the expected depth before the first run.

Roofs (T1–T5, the part that was recorded): NSE 0.88–0.97 in steady tests, peaks within 6 %
except roof 3 in T1; in the burst tests T4 and T5 NSE drops to 0.1–0.8 with peak errors up to
+26 %. Roof volumes in T1–T3 are 6–22 % high, but the measured series there end early (data
question 1 in `DATA_REQUEST.md`), so this is not a clean comparison.

Surface depth, mean absolute error over the gauges the paper shows (mm, rise above the pre-rain
level, T1–T6): gauge 3 0.4–1.0, gauge 4 0.5–0.7, gauge 5 0.3–0.7, gauge 6 0.5–1.4, gauge 7
0.5–0.7. Iber-SWMM printed: 0.4–0.8, 1.0–1.3, 0.4–0.9, 0.5–0.8, 1.8–2.1. Scored as recorded
(without removing the pre-rain level) this model has 3.0 mm at gauge 4 and 1.9 mm at gauge 7,
and in Set 2 up to 8.8 mm at gauge 6: the model's standing water before rain differs from the
gauges' readings, and which of the two is right cannot be told from the dataset (data question 10).

## 5. Do the element errors cancel at the outfall?

Yes. Every drop of rain in the model reaches the outfall whichever element takes it, so the
outfall volume is right almost by construction while the split between elements is not.

| Test | Mean NSE, inlets 1–4 | NSE, outfall | Mean absolute inlet volume error | Outfall volume error |
|---|---|---|---|---|
| T1 | 0.64 | 0.86 | 58 % | +14 % |
| T2 | 0.73 | 0.89 | 35 % | +7 % |
| T3 | 0.84 | 0.90 | 28 % | +3 % |
| T6 | 0.81 | 0.85 | 34 % | +9 % |
| T8 | −2.00 | 0.78 | 24 % | −1 % |
| T9 | −0.28 | 0.80 | 21 % | +1 % |
| T12 | −0.47 | 0.73 | 20 % | −4 % |

Between the four inlets themselves the errors cancel only partly (signed sum 19–37 l against
25–52 l of absolute errors in T1–T3 and T6): the inlets as a group take too much, and the
manholes too little by about the same amount. In T2 the inlets take 29 l too much and the
manholes roughly 26 l too little over the window. **An outfall score alone would hide this.**
The same holds at 2.5 cm cells (`cancellation.csv`). Figure: `element_vs_outfall.png` (NSE bars
are cut at −3).

## 6. Is the answer settled numerically?

| Check | Result |
|---|---|
| Routing step 1 → 0.5 s, all 12 tests | settled for every outfall and inlet peak and volume |
| Cells 5 → 2.5 cm, outfall | settled in all 12 tests |
| Cells 5 → 2.5 cm, inlets | peaks settled in 37 of 48; **volumes settled in only 11 of 48** (changes of 1–3 l on 10–50 l, outside the tight bands) |
| Capture against cell size, T2 (`capture_mesh_step.png`) | inlets 130 → 131 → 130 l at 10, 5, 2.5 cm; grate 30 → 26 → 24 l; manholes 16 → 19 → 21 l. No halving with refinement, but the grate and manholes still drift. |
| Element coupled to one cell instead of all cells in its outline | not usable: at 2.5 cm the grate takes 74 l instead of 24 l and the manholes 0.3 l instead of 21 l, and the split changes at each cell size |
| Sewer-to-surface spill | none in any run |

So the baseline (every cell in the outline coupled) does not show the "exchange halves when the
cell halves" behaviour, and the one-cell coupling does depend strongly on the mesh.

## 7. Failures and warnings, all of them

| # | What | Evidence |
|---|---|---|
| 1 | 76 of 80 element-tests miss a band | `convergence.csv` |
| 2 | Manhole calibration failed; manholes take about half the measured flow | section 4 |
| 3 | 1D routing continuity error above the 2 % limit in T1 (2.2 %), T4 (2.6 %), T5 (2.3 %); 1.2–1.6 % elsewhere. It does not shrink with the routing step. Whole-facility water unaccounted: −1.5 to −3.2 %. **Mostly explained afterwards:** `MIN_SURFAREA` gives every junction, the small inlet boxes included, a 0.454 m² surface whose water the continuity ledger does not count. With the manholes, inlet boxes and grate box as storage nodes the error falls from 1.62 to 0.37 % in T2 and from 2.60 to 0.64 % in T4, with the same flow into every inlet. The "unaccounted" figure does not shrink (−2.07 to −2.69 % in T2) because it leaves out the water still standing in the sewer at the end. T1 and T5 were not rerun. | `balance.csv`, `variants.csv`, variant `storage_nodes` |
| 4 | Engine default wet/dry thresholds (1 mm, 3 mm) give a wrong answer on this thin sheet flow: T2 outfall peak 2.58 l/s against 1.27 supplied, T4 outfall volume 95 l against 60 l of rain. The 2D solver reports zero continuity error in those runs. **Diagnosed afterwards: not a mass-balance defect.** Below the `H_MOVE` activation depth rain is held on the street and released later as a surge; the volume budget closes. See `../wetdry_diagnosis.md` and HydroCouple/openswmm.engine#351. | `variants.csv`, variant `dry_depth=0.001;h_move=0.003` |
| 5 | Burst tests T4, T5 over-predicted | section 3 |
| 6 | Outfall 20–30 s early | section 3 |
| 7 | Inlet volumes not settled between 5 and 2.5 cm | section 6 |
| 8 | **Corrected 20 December 2026; no longer a failure.** The first `gage_rain` runs placed the street gage at (0, 0), which the engine reads as "not located", so the street got the mean of all five gages (244 l instead of 263 l in T2). With the gage located, rain through gages and rain through the forcing interface agree: T2 outfall peak 1.273 against 1.274 l/s, T4 0.476 against 0.475 l/s, outfall volumes within 0.01 l. | `variants.csv`, variant `gage_rain` |

## 8. What was decided after seeing results

- Routing step 1 s (by the declared halving rule).
- Lid fraction kept at 1 after the calibration failed; one run at 0.5.
- 20 December 2026, from the review of the pull request: the `gage_rain` runs repeated with the
  street gage located, and the `storage_nodes` sensitivity added for T2 and T4. The baseline is
  unchanged.
- Nothing else. No band was widened and no parameter was tuned.

Before any run: the gage-rain sensitivity was switched from `SYSTEM` to `NEAREST_NEIGHBOUR`.

## 9. Not verified

- The full cause of the early outfall and of the burst over-prediction (storage in the sewer nodes
  explains part of both, section 3), and the cause of the manhole shortfall.
- `storage_nodes` in any test but T2 and T4, and what remains of the 1D continuity error with it.
- Assumed geometry: connection-pipe levels and slopes, grate box depth, inlet opening as the full rectangle.
- Hyetograph H6 timing was read from a figure.
- Roofs in T6–T12, grate and manholes in T4–T12: no data, not scored.
- The Iber-SWMM comparison uses the error labels printed on the paper's figures (rounded to 0.01); no curve was digitized, and no NSE per element is available from the paper beyond the outfall mean of 0.93 for T1–T6 (this model: 0.79).
- GPU backend and other machines: not run.

## 10. Files

`scores_flow.csv`, `scores_depth.csv`, `scores_steady.csv` (every run), `convergence.csv`,
`cancellation.csv`, `balance.csv`, `variants.csv`, `runs.csv` (wall time, threads, CPU, engine
commit per run), `tables.md`, five PNG figures, `scoring_rules.md`, `data_inventory.md`,
`DATA_REQUEST.md`. Decks, forcing files and logs of all runs: `results/coupling/y3_coruna/`.
