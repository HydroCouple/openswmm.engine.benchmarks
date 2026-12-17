# Y2: Sheffield surcharging-manhole rig — results

Run on 17 December 2026. Engine `HydroCouple/openswmm.engine` commit `4eb5ff84` (branch
`swmm6_rel`), Release build, CPU surface solver, 3 threads, Intel Core i5-1038NG7 laptop,
one run at a time. 534 engine runs, all completed, 4.04 hours of run time in total.
Every run's wall time, thread count, CPU and engine commit are in `runs.csv`.

Nothing here was tuned. The scoring rules (`scoring_rules.md`) were written before the first
run; four later additions are listed there with times and reasons. The two made after seeing
results are marked "added after" (the 0.1 s reruns) and "amendment 4" (measured roughness as
the baseline, two references for the Rubinato surface depth, and a convergence requirement,
agreed with the project owner) wherever they appear below. Earlier scores are kept beside
the new ones.

## In one paragraph

The engine does not reproduce the measured manhole exchange on this rig, and the reason is
now clearer than "0 of 36". At the corpus settings the exchange is controlled by the routing
time step, not by the exchange law: halving and halving again changes the surcharge by up to
a factor of 2.7 before it settles. Once it has settled (0.1 s), surcharge to the surface is
over-predicted by 45 to 111 %, by a nearly constant 1.1 to 2.2 l/s. In the draining
direction the exchange falls in proportion to the cell size and does not converge. The same
picture appears in two independent data sets (58 newer steady tests and nine measured
transients). With the surcharge imposed instead of predicted, the surface solver gets the
surface depths within 1.3 mm at 2.5 cm cells when the paper's roughness (0.011) is used, at
the edge of what the paper's own models achieved (0.8 to 1.3 mm). With the roughness
measured for the flume (0.009, the baseline since amendment 4) the error at 2.5 cm is
2.6 mm, because the fast shallow ring round the manhole grows too large. Under the
convergence requirement of amendment 4 no result in this study passes: the few exchange
results that are numerically settled are all outside the measured band, and no depth result
could be shown to be settled.

## What was measured and what was estimated

| Item | Status |
|---|---|
| Exchange discharge, heads, depths, flows in all references | **Measured** (published tables or raw series; sources and licences in `data_inventory.md`, all CC BY 4.0) |
| Uncertainty of Rubinato exchange (ξ_f) | **Measured** by the authors, Table 2 |
| Uncertainty of Martins depths | Quartiles of the measured series (the paper's own band) plus the stated ±0.109 mm calibration |
| Uncertainty of Co-UDlabs exchange | **Estimated** by me from the 2.5 % flow-meter figure of a sister paper |
| Uncertainty of the transient exchange | **None stated.** No pass band is used |
| Manning n 0.009 | **Measured** by the authors (stage/discharge), no uncertainty given; the baseline since amendment 4 |
| Manning n 0.011 | Handbook value used by Martins et al.; the baseline as first declared, kept beside the new one |
| Manhole position along the flume, 1.5 m | **Digitized** from Martins Figure 1, ±0.4 m; a second drawing suggests about 1.8 m |
| Co-UDlabs pipe-head datum | **Unknown.** Run both as given and lowered by one pipe radius (my hypothesis) |
| 3.7 mm offset between raw surface depth and Table 2 | **Observed** in the Rubinato data, unexplained. No tolerance added: Rubinato depths are compared with both values (amendment 4); applied to Martins only as a labelled what-if |

## 1. Surface depths round a surcharging manhole (Martins et al. 2017)

Ten steady tests; the measured surcharge is fed in, so only the surface depth field is a
prediction. Configuration: full shallow-water solver, first order, uniform inflow, manhole
1.5 m from the inlet. Two roughness values are shown: 0.011 (the paper's, the baseline as
first declared) and 0.009 (measured for the flume, the baseline since amendment 4). Files:
`martins_summary.csv`, `martins_depths.csv`, `martins_paper_metrics.csv`, `convergence.csv`,
`martins_depths_baseline.png` (the plot shows n 0.011).

### 1a. With n 0.011 (as first declared)

| Cells | Gauges inside the measured band (of 60) | Near gauges P0, P2, P3, P4 (of 40) | Far gauges P1, P5 (of 20) | Mean absolute difference | Longest run |
|---|---|---|---|---|---|
| 10 cm | 12 | 2 | 10 | 4.60 mm | 5 s |
| 5 cm | 14 | 3 | 11 | 3.06 mm | 46 s |
| 2.5 cm | 37 | 28 | 9 | 1.34 mm | 272 s |

For scale: the measured depths are 5.5 to 16 mm, and the paper's four models have mean
absolute differences of 0.8 to 1.3 mm on cells down to 1.25 cm.

- **Far field: right at every mesh** (about 0.9 to 1.0 mm mean difference, below the 1.3 mm
  scatter of the gauges themselves). P5 is consistently 1.3 to 1.4 mm too deep.
- **Near field: not mesh-converged.** On 10 and 5 cm cells the model shows about 15 mm where
  6 to 8 mm was measured: the shallow fast ring round the manhole and the jump that ends it
  are not resolved. At 2.5 cm they are (mean difference 1.5 mm). The result is still moving
  with the mesh, so 2.5 cm is not a converged answer. A 1.25 cm mesh was not run: it would
  take roughly 35 minutes per case, over the 30-minute budget.
- Low surcharges are worst at the finest mesh (tests 1 to 3: 2.3 to 2.5 mm) and high
  surcharges best (tests 6 to 10: 0.7 to 0.8 mm).
- The surcharge entering the surface equals the imposed value to 0.011 % in every run, and
  the continuity error is 0.000 %.

Sensitivities (5 cm cells, tests 1, 5 and 10; baseline there: 5 of 18 inside, 2.84 mm):

| Change | Inside (of 18) | Mean abs. difference |
|---|---|---|
| n = 0.009 (the measured value) | 7 | 1.95 mm |
| Local-inertial solver (the engine default, used by the existing decks) | 7 | 4.60 mm |
| Second-order reconstruction | 3 | 3.52 mm |
| Skewed inflow | 4 | 3.26 mm |
| Manhole at 1.0 / 2.0 / 4.1 m | 5 / 5 / 5 | 3.01 / 2.74 / 2.70 mm |
| Routing step 0.1 or 0.05 s | 4 | 2.60 mm |
| `ORIFICE` coupling law | 4 | 2.60 mm |
| 600 s instead of 300 s | 5 | 2.83 mm |

Reading: roughness matters most (the measured 0.009 is better than 0.011 at this mesh, but
worse at 2.5 cm: see 1b). The engine's default local-inertial solver cannot form
the jump and is the worst option near the manhole. The manhole's uncertain position matters
little. Second order being worse than first order is unexpected and worth a maintainer's look.

What-if on the datum: if the Martins depths carried the same 3.7 mm offset seen in the
Rubinato raw data, only 8 of 60 gauges would be inside at 2.5 cm (0 at 10 cm). So the
published depths, taken as published, fit the model much better than the shifted ones.

### 1b. With n 0.009, the measured roughness (amendment 4, made after seeing results)

When this change was agreed, the only evidence was three tests at 5 cm, where 0.009 fitted
better. The full set does not bear that out at the finest mesh.

| Cells | Inside the band (of 60), n 0.009 | Near (of 40) | Far (of 20) | Mean abs. difference, n 0.009 | For comparison, n 0.011 |
|---|---|---|---|---|---|
| 10 cm | 23 | 8 | 15 | 3.67 mm | 12 inside, 4.60 mm |
| 5 cm | 25 | 9 | 16 | 1.88 mm | 14 inside, 3.06 mm |
| 2.5 cm | 30 | 25 | 5 | 2.58 mm | 37 inside, 1.34 mm |

- **The measured roughness is better on the coarse meshes and worse on the finest.** At
  2.5 cm the smoother bed lets the fast shallow ring round the manhole spread further than
  it did in the flume. At low surcharge (tests 1 to 3) the model shows 4 to 8 mm at the near
  gauges where 9 to 13 mm was measured. At high surcharge (tests 8 to 10) the ring reaches
  the far gauge P1: 7 to 10 mm modelled, 16 mm measured.
- The middle tests (4 to 7) are within 0.8 to 1.9 mm.
- The apparent improvement at 5 cm was therefore an accident of that mesh: there the ring is
  under-resolved and too small, and less friction happened to compensate.
- All 30 runs are steady, with continuity error 0.000 %. Longest run 282 s.
- With 3.7 mm subtracted from the measurements (hypothesis): 10 of 60 at 2.5 cm.

I have not changed the baseline back. 0.009 is the measured value, and picking whichever
roughness fits better at a given mesh would be tuning. Both rows stand.

### 1c. Convergence check (amendment 4)

The rule: a depth counts as numerically settled only if halving the cell size and halving
the routing step each move it by less than half the width of the gauge's measured band.

| Configuration | Cells | Gauge-tests that stay put when the cells are halved (of 60) | Near (of 40) | Far (of 20) | Largest change |
|---|---|---|---|---|---|
| n 0.011 | 10 cm to 5 cm | 33 | 13 | 20 | 6.1 mm |
| n 0.011 | 5 cm to 2.5 cm | 21 | 3 | 18 | 8.4 mm |
| n 0.009 | 10 cm to 5 cm | 29 | 9 | 20 | 6.4 mm |
| n 0.009 | 5 cm to 2.5 cm | 9 | 1 | 8 | 8.3 mm |

- The depths move more between 5 and 2.5 cm than between 10 and 5 cm, so the solution is
  not yet converging at these meshes. The 2.5 cm results cannot be checked at all (no finer
  mesh was run), so under the rule they are "inside the band, not settled" at best.
- Routing step: halving it from 0.1 to 0.05 s moves no gauge by more than 0.04 mm (tests 1,
  5, 10 at 5 cm, n 0.011). The step is not the problem here; the mesh is.
- **No Martins depth result passes under amendment 4.** The counts in 1a and 1b are counts
  of agreement at one mesh, not validated results.

## 2. Exchange discharge, 36 steady rows (Rubinato et al. 2017, Table 2)

The previous finding was "0 of 36 within the band", produced with continuity errors of
21 to 33 %. Upstream has since fixed the continuity problem; this is a fresh measurement.
Files: `exchange.csv`, `rubinato_exchange.png`, `rubinato_exchange_dt01.png`,
`rubinato_mesh_law.png`.

| Scenario | Rows | Corpus settings (0.2 m, 0.5 s): inside band, bias | 0.1 s step (added after): inside band, bias |
|---|---|---|---|
| S1 surface drains to sewer, free weir | 15 | 0, −5 to −19 % | 7, −7 to 0 % |
| S2 drains, submerged | 5 | 0, −38 to −41 % | 0, −38 to −41 % |
| S3 surcharge with surface flow | 8 | 0, −26 to −53 % | 0, +45 to +111 % |
| S4 surcharge onto a dry surface | 8 | 0, −24 to −67 % | 0, +51 to +92 % |
| **All** | **36** | **0 of 36** | **7 of 36** |

All 72 runs are steady, flow in the measured direction, and have continuity errors of at
most 0.81 % (one S2 row at 0.1 s: 1.56 %), inside the 2 % limit. So the old excuse
(the model was losing water) no longer applies: **0 of 36 stands at the corpus settings,
now with a clean water balance.**

Three separate problems are visible.

**(a) The answer depends on the routing step.** Row S3-4 (measured 3.13 l/s) gives 1.99 l/s
at 0.5 s and 5.15 l/s at both 0.1 s and 0.05 s. Row S4-4: 1.90 against 5.39 l/s. At 0.5 s
the two coupling laws give the same number to four digits, which says the law is not what
sets the flow at that step. A 0.25 s run (amendment 4) gives 3.98 l/s for S3-4 and 3.81 l/s
for S4-4: exactly twice the 0.5 s values. So at these steps the model passes a fixed volume
per routing step (about 1.0 litre for S3-4, 0.95 litre for S4-4) whatever the step length,
until the exchange law becomes the limit.

*Cause, traced afterwards at the owner's request.* The limit itself is documented behaviour
(engine manual, hydraulics reference section 9.7, equation 9-30b: "the same water cannot
spill twice within a routing step"). What is added here is that it fully explains the
0.5 s results. The surface solver lets a manhole spill,
in one routing step, no more than the pond of water the node holds above its rim when the
step starts (`ExplicitInertialSolver.cpp`, the `node_spill_volume` budget, reset once per
step). Water arriving from the pipes during the step is not counted. In a steady surcharge
the node refills every step, so the exchange becomes "one pond per step": pond volume
divided by the step length. For these decks the pond is the shaft area times the head above
the rim less 25 mm (half the engine's default 50 mm rim band). That formula reproduces the
model's exchange in all 16 surcharge rows at 0.5 s to within 0.05 % (`spill_cap_check.csv`).
It explains why the coupling law and the mesh made no difference at 0.5 s: neither enters
the formula. At 0.1 s the limit is five times higher, above what the law asks for, and the
law governs in 15 of the 16 rows. The row with the lowest head (S4-1) is still held at the
limit at 0.1 s, so its +64 % over-prediction is an underestimate of what the law would give. One other suspect was tested and ruled out: switching off the documented
head-equalization cap (`COUPLING_EQUALIZE NO`, six runs, stage `trace-equalize`) leaves the
0.5 s and 0.25 s values unchanged.

**(b) With the step small enough, surcharge is over-predicted by a nearly constant amount**:
+1.9 to +2.0 l/s in every S3 row and +1.1 to +2.2 l/s in S4. This is what one would expect
from the way the coefficient was taken from the paper: the authors' fit has a large negative
intercept (−2.46 and −3.80 l/s) and the engine applies the slope without it.

**(c) Draining flow does not converge with the mesh.** Row S1-8 (measured 1.06 l/s):

| Cells | 0.2 m | 0.1 m | 0.05 m | 0.025 m |
|---|---|---|---|---|
| Exchange at 0.5 s (l/s) | 0.871 | 0.462 | 0.235 | 0.119 |

The flow halves each time the cells halve. The exchange is taken from the few cells touching
one mesh point, so smaller cells offer less water; the real opening is 0.045 m². The decent
S1 agreement at 0.2 m (7 of 15 at 0.1 s) is therefore a coincidence of that cell size, not a
validated result. In the surcharge direction the mesh matters little (S3-4 at 0.1 s:
5.15 l/s at 0.2 m, 5.43 l/s at 0.05 m).

**Coupling law.** `ORIFICE` with its default exchange area (1 m²) gives 28 l/s for S3-4,
nine times the measurement and more than three times the sewer inflow (the model pulls the
rest in through the fixed-level boundary). Given the real opening area it gives the same
1.99 l/s as `WEIR_ORIFICE` at 0.5 s.

**Convergence check (amendment 4)** on the four sensitivity rows, `convergence.csv`. A
setting is settled when halving the cells and halving the step each move the exchange by
less than the row's measured band.

| Row (measured) | Settled at | Value there | Verdict |
|---|---|---|---|
| S1-8 draining, free (1.06 l/s) | nowhere: 0.99, 0.53, 0.25 l/s at 0.2, 0.1, 0.05 m with a 0.1 s step | n/a | not settled |
| S2-3 draining, submerged (0.28 l/s) | 0.2 m at 0.5 and 0.1 s; 0.1 m at 0.1 s | 0.17 to 0.18 l/s | settled, outside the band (−37 to −39 %) |
| S3-4 surcharge with surface flow (3.13 l/s) | 0.1 m at 0.1 s | 5.35 l/s | settled, outside the band (+71 %) |
| S4-4 surcharge, dry surface (3.18 l/s) | 0.1 m at 0.1 s | 5.48 l/s | settled, outside the band (+72 %) |

The corpus setting (0.2 m, 0.5 s) is settled only for S2-3. For the surcharge rows 0.2 m at
0.1 s misses the mesh half of the check narrowly (5.15 against 5.35 l/s; band 0.17). **No
exchange result passes.** The seven S1 rows inside the band at 0.1 s are "inside the band,
not settled", and S1-8 shows why: the same row gives half the flow on the next mesh.

**Surface depth, two references (amendment 4).** No tolerance was added for the 3.7 mm
difference; the model depth is compared with the published value and with the raw mean,
each with a band of the raw series' standard deviation plus calibration (0.5 to 1.5 mm).

| Scenario | Step | Inside band, published value | Inside band, raw value | Settled verdicts |
|---|---|---|---|---|
| S1 (15 rows) | 0.5 s | 9 | 0 | 6 outside both; 9 unsettled |
| S2 (5) | 0.5 s | 0 | 0 | 5 outside both |
| S3 (8) | 0.5 s | 0 | 0 | 8 outside both |
| S1 (15) | 0.1 s (added after) | 10 | 0 | 5 outside both; 10 unsettled |
| S2 (5) | 0.1 s | 0 | 0 | 5 outside both |
| S3 (8) | 0.1 s | 6 | 0 | 2 outside both; 6 unsettled |

The model never matches the raw value. Where it matches the published value the comparison
is unsettled until the authors explain the 3.7 mm. In S3 the depth depends on the exchange,
which is itself wrong, so those six are not evidence of anything.

## 3. Independent steady data (Co-UDlabs UOS_001, 58 no-grate tests)

Same rig, different campaign, all surcharging. Files: `exchange.csv`,
`coudlabs_exchange.png`, `coudlabs_exchange_dt01.png`.

| Pipe-head reading | Step | Dry surface (46): inside 2σ | With surface flow (12): inside 2σ | Typical error |
|---|---|---|---|---|
| As given | 0.5 s | 10 | 0 | −0.7 to +3.4 l/s |
| As given | 0.1 s (added after) | 0 | 0 | +1.9 to +6.5 l/s |
| Lowered 37.5 mm (hypothesis) | 0.5 s | 13 | 6 | −4.1 to +0.3 l/s |
| Lowered 37.5 mm (hypothesis) | 0.1 s (added after) | 13 | 2 | median +49 % dry, +189 % with flow |

No combination agrees with the data. The band here is my estimate and is wide (±0.5 to 0.7 l/s),
so these counts are generous. The 0.5 s rows look better only because the time-step effect
of section 2(a) happens to pull in the opposite direction to the law's over-prediction.

## 4. Measured transients (Rubinato et al. 2017, tests T1 to T9)

The measured sewer inflow and sewer head drive the model; the exchange hydrograph is the
prediction. The reference is Q3 − Q4, which the authors call "an illustrative indication"
because storage changes during a test; no uncertainty is stated, so no pass band is used.
Files: `unsteady.csv`, `unsteady_series_T*.csv`, `rubinato_unsteady.png`.

| | Corpus step 0.5 s (9 tests) | 0.1 s (T9 pre-declared; T1 to T8 added after) |
|---|---|---|
| Peak surcharge | 22 to 72 % too low | 35 to 74 % too high |
| Surcharge volume | 37 to 76 % too low | 24 to 85 % too high |
| Start of surcharge (half-peak) | 6 tests never reach half the measured peak; others 5 to 34 s late | 2 to 17 s early |
| End of surcharge (half-peak) | 16 to 35 s early where defined | within −5 to +8 s |
| Drainage before and after the event | 0.87 l/s modelled, about 1.15 l/s measured | same |
| Continuity error | at most 1.08 % | at most 0.32 % |

- The transients tell the same story as the steady rows: too little at 0.5 s, too much at
  0.1 s, by similar proportions. For scale, the flow-meter guide at the peaks is about
  ±0.2 to 0.3 l/s; the differences are 1 to 2 l/s.
- The measured hydrographs show a dip to about −2.6 l/s just after each event. Part of that
  is the shaft emptying (up to 0.5 to 1.5 l/s by my estimate, plotted in grey), not exchange.
  The model shows no dip.
- T9 on a 0.1 m mesh gives the same peak as on 0.2 m.
- The modelled surface depth is 2.8 to 4.5 mm below the raw transducer throughout, close to
  the 3.7 mm offset noted in the inventory. That hints the offset is a sensor zero, but it is
  only a hint.

## 4a. What the engine's own manual already says

Found during the final review, after the sections above were written. The engine's manual
(`docs/manuals/reference/hydraulics/sections/Rubinato2017-Comparison.md` and Chapter 9, at
commit `4eb5ff84`) already records several of the points above, and credit is due:

- The per-step spill limit is documented (equation 9-30b).
- Routing-step sensitivity on these cases is documented. Four rows were rerun at 0.05 s
  (for example S3-1: 1.45 l/s at 0.5 s, 3.80 l/s at 0.05 s), with the warning that
  "apparent agreement at the coarser step must not be used to claim validation". A
  separate study runs all 36 rows at steps of 0.0125 s and below.
- The paper's own orifice equation, at the measured heads, is reported as +58 to +145 %
  high for S3. So the surcharge over-prediction in section 2(b) belongs to the published
  equation and coefficients, not to an implementation slip.
- "Exchange is delivered to one cell even when the opening covers several cells", and the
  cases "have no demonstrated mesh convergence".
- The default exchange area of 1.0 for the `ORIFICE` law is in the input reference.

What this study adds to that record:

- An independent re-measurement through the benchmark harness, with pre-registered rules.
- The closed-form check that the 0.5 s surcharge results are exactly one pond per step
  (16 of 16 rows), which ties the documented limit to the documented step sensitivity. The
  manual attributes one such row (S4-6) to the head-equalization cap; in the benchmark
  decks at this commit, switching that cap off changes nothing at 0.5 s.
- That the benchmark corpus decks still run at 0.5 s, so their scores measure the limit.
- The explicit mesh series for the draining exchange (it halves with the cell size).
- Three data sets the manual does not use: the measured transients, the Co-UDlabs steady
  tests and the Martins surface depths.

For this reason no engine defect reports were filed from sections 2 and 3.

## 4b. Does the spill limit matter at field scale? (synthetic, no measurement)

Added at the owner's request after section 4a. This is a made-up case, not a benchmark
against data: a 40 m by 20 m street patch, a 0.6 m sewer bringing 400 l/s to a manhole with
a 0.6 m opening (default coefficients, `WEIR_ORIFICE`), rim 2 m above the pipe. Two
situations: "free", where a 0.3 m pipe downstream throttles the flow and the manhole head
can rise; and "pinned", where a fixed level 0.3 m above the rim holds the head, as on the
rig. Two pond settings: the engine default (`FOOTPRINT`: the pond is the surface area round
the coupling point) and `CHAMBER` (the pond is the shaft, which the benchmark Rubinato decks
use). 34 runs, 600 s each. Files: `field_step.csv`; stage `field-step`.

Spill to the surface (l/s) by routing step, 2 m cells:

| Situation, pond setting | 10 s | 5 s | 2 s | 1 s | 0.5 s | 0.25 s |
|---|---|---|---|---|---|---|
| Free, default | 153 | 166 | 171 | 170 | 171 | 171 |
| Free, `CHAMBER` | 66 | 108 | 159 | 171 | 173 | 172 |
| Pinned, default | (unstable) | 103 | 103 | 101 | 102 | 102 |
| Pinned, `CHAMBER` | (unstable) | 16 | 39 | 77 | 102 | 102 |

Manhole head above the rim (m), free situation: default 0.78 at every step; `CHAMBER` 2.64,
2.02, 1.14, 0.79, 0.78, 0.78 from 10 s down to 0.25 s. Flood volume over the 10 minutes,
free `CHAMBER`: 25 m³ at 10 s against 76 m³ at 1 s and below.

Default pond setting, pinned, on finer cells:

| Cells | 5 s | 2 s | 1 s | 0.5 s | 0.25 s |
|---|---|---|---|---|---|
| 2 m | 103 | 103 | 101 | 102 | 102 |
| 1 m | 62 | 99 | 98 | 98 | 98 |
| 0.5 m | 15 | 38 | 75 | 93 | 92 |

Reading:

- **With the `CHAMBER` pond setting the limit binds at ordinary routing steps.** A step of
  0.5 s or less was needed here. At 5 s a pinned manhole spills one sixth of the converged
  rate. Where the head is free to rise, the manhole shows 2.0 m of head above ground
  instead of 0.8 m and the flood volume is roughly halved, because the extra head pushes
  more water down the outgoing pipe.
- The pinned `CHAMBER` values follow the same formula as on the rig: shaft area (0.283 m²)
  times the head above the rim less 25 mm gives 78 litres per step, so 78, 39 and 15.6 l/s
  at 1, 2 and 5 s; the model gives 77, 39 and 16.
- **With the default pond setting the result is stable on 2 m cells but not on fine ones.**
  The default pond is the surface footprint of the coupling point, which shrinks with the
  cells. On 0.5 m cells at a 5 s step the spill is one sixth of the converged value.
- So this is not confined to laboratory scale. It appears whenever the pond area times the
  head above the rim, divided by the routing step, is less than the flow trying to leave.
- The two 10 s pinned runs are numerically unstable (continuity errors of −88 % and
  −534 %); 10 s is too coarse for a 5 m pipe and they are shown only for completeness.
- Separate observation, not explained: every other run in this set has a routing
  continuity error of 3 to 9 %, above this suite's 2 % limit, even at the smallest step.

Limits of this test: one invented layout, one inflow, steady conditions, no measurement.
It shows that the dependence exists at field scale and how large it can be; it does not
say how often real models are in that regime.

## 5. Failures, all of them

0. Under the convergence requirement (amendment 4), nothing passes: every numerically
   settled exchange result is outside its band, and no depth result could be shown settled.
1. Rubinato steady exchange: 0 of 36 inside the measured band at corpus settings; 7 of 36
   at 0.1 s (added after).
2. Exchange depends on the routing step by up to a factor of 2.7 between 0.5 s and 0.1 s,
   and exactly doubles from 0.5 s to 0.25 s.
3. Draining exchange does not converge with the mesh (halves with the cell size).
4. Surcharge over-predicted by 45 to 111 % once the step is small enough.
5. `ORIFICE` with default area: 28 l/s against 3.1 l/s measured.
6. Co-UDlabs: at best 19 of 58 inside a generous band, under an unconfirmed datum.
7. Transients: peak and volume off by tens of percent in either direction depending on step.
8. Martins depths: with n 0.011, 23 of 60 gauges outside the band at the finest mesh (46
   and 48 at the coarser ones); with the measured n 0.009, 30 of 60 outside at the finest
   mesh (35 and 37 at the coarser ones). Not mesh-converged with either.
8a. Rubinato surface depth: inside the band of the raw value in 0 of 28 rows; of the
   published value in 9 of 28 at 0.5 s.
9. Martins test 3 at 2.5 cm missed the steadiness rule (a gauge drifted 0.26 mm between the
   last two minutes; limit 0.2 mm). Its scores are included as they are.
10. Second-order reconstruction is worse than first order on the Martins tests.
11. No run crashed, and no run broke the 2 % continuity limit.

## 6. Acceptance criteria of the brief

| Criterion | Met? |
|---|---|
| Every scored quantity has a measured reference with stated uncertainty | Partly. Yes for Rubinato steady and Martins. Co-UDlabs uncertainty is my estimate; the transient has none and is reported without a pass band |
| Mesh convergence of the exchange rate shown | Shown (`convergence.csv`). It fails for free draining flow; surcharge settles at 0.1 m cells and a 0.1 s step, about 4 % above the 0.2 m value |
| Failures listed | Section 5 |
| Under 30 minutes per steady case at the finest mesh | Yes: 272 s (Martins, 2.5 cm); the slowest run of all took 750 s |
| Whole matrix overnight | Yes: 4.0 hours |
| Velocity scored if measured | Not possible: no public velocity data for a surcharging manhole |

## 7. What could not be verified

- Whether the per-step spill limit is intended. The mechanism is traced (section 2a) and
  matches the numbers, but I changed no engine code, so the fix is untested.
- The manhole's true position, the Co-UDlabs head datum and the 3.7 mm surface-depth offset
  (`DATA_REQUEST.md`).
- Whether 2.5 cm is fine enough for the Martins near field (1.25 cm not run).
- Why the measured roughness fits worse at 2.5 cm. It may be the solver, the mesh, the
  uncertain manhole position, or the roughness figure itself (given without uncertainty).
- The convergence check for exchange rests on four of the 36 rows, one per scenario.
- Anything on another machine, compiler or engine commit: one build, one laptop.
- The engine's own Rubinato test programs were not built in the build used, so this is the
  benchmark harness's measurement through the C API, not a re-run of the engine's tests.
- The 2023 street-layout tests were not modelled (layout known only from a drawing).
- The new corpus seeds are tagged `weekly`, not `nightly`: they are known failures, and the
  nightly parity suite also runs the legacy engine on such decks, which ignores the 2D
  sections (benchmarks issue 14).

## 8. Files

- `data_inventory.md`, `DATA_REQUEST.md` (open questions for the data owners; not sent),
  `scoring_rules.md`
- `runs.csv`, `martins_*.csv`, `exchange.csv`, `convergence.csv`, `spill_cap_check.csv`, `field_step.csv`, `unsteady*.csv`, and the PNG plots
- Runner and scoring: `suites/coupling/sheffield.py`, `steady_probe.py`,
  `sheffield_report.py`, `sheffield_corpus.py`
- Corpus: `corpus/martins-2017/`, `corpus/coudlabs-uos-001/`,
  `corpus/rubinato-2017/rubinato-2017-flume-unsteady-measured/` (reduced reference tables,
  seed decks, fetch scripts with checksums; the source workbooks are not committed)
