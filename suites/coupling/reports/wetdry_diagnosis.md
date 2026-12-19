# Default wet/dry thresholds on the A Coruña facility: is water being created?

Follow-up to Y3 (`reports/y3_coruna/report.md`, failure 4). Engine `4eb5ff84` (read-only), CPU
backend, 3 threads, Intel i5-1038NG7, one engine at a time under `caffeinate -i nice -n 10`.
State 18 Dec 2026. Nothing committed, pushed or posted.

## Verdict

**Not water creation. Documented behaviour of the `H_MOVE` threshold, made visible by Y3's
comparison of a peak against a supply rate.**

- The water balance closes in every run. At no 1 s step has more water entered the sewer than
  has fallen on the street. The 2D solver's zero continuity error is correct.
- With the default `H_MOVE` of 3 mm, the street holds the rain as a still film until it is about
  4 mm deep. On this street, steady sheet flow is shallower than that (about 0.6 mm on average).
  So most of the first burst's rain (about 68 l) stays parked on the street. During the second
  burst the film crosses 4 mm and the parked water drains in a surge. Stored water plus current
  rain gives the 2.58 l/s outfall peak. In T4 the same parked water drains inside Y3's scoring
  window, giving 95 l against 59 l supplied in that window.
- `DRY_DEPTH` is not the switch: at 1 mm with `H_MOVE` 0.1 mm, the result matches the scored run.
- The engine manual describes this behaviour. A cell below `H_MOVE` is "source-only" (rain
  collects, nothing flows), and "a rainfall rate as such never activates a cell".
- Y3's scored runs (0.1 mm for both thresholds, chosen before any run) are **much less affected,
  not completely free**. About 3 l (1 % of street rain) is still parked on the street at the end
  of T2, and there is no surge.

### Why the outfall peak can exceed the rain rate when no water is created

A flow rate can only exceed the supply rate for a while if water is being drawn from storage.
Here the storage is the film parked on the street. In T2 with defaults:

| | litres |
|---|---:|
| Rain still on the street when burst 2 starts (540 s) | 67.8 |
| Rain added between 580 and 600 s | 14.6 |
| Water on the street at 580 s / 600 s | 90.7 / 60.5 |
| So, drained into the sewer in those 20 s | 44.8 (2.2 l/s; rain alone would give 0.73 l/s) |

The extra 1.5 l/s is water that fell during the first burst, eight minutes earlier. Add roof
runoff (0.53 l/s) and the pipes' own delay, and the outfall reaches 1.97 l/s at 620 s. It reaches
2.58 l/s at 741 s after a second release (the film falls from 85 l at 700 s to 57 l at 740 s).
Counted over the whole run, the outfall gets **less** than was supplied: 386 l against 453 l,
with 59 l still on the street. A higher peak with a lower total is the signature of delayed
storage, not of created water. A bathtub that fills while the plug is in and then empties at once
gives the same pattern.

There is still something for the engine team. A default that silently parks most of the rain on
a thin-sheet-flow surface, without a warning, is a usability problem. Whether it is a defect in
the default value or a misuse of the default is for them to decide. It is not a mass-balance
defect.

## 1. Reproduction

Y3's two T2 decks (`sens/T02_h0.05_dt1_lid1_wetdry`, `scored/T02_h0.05_dt1_lid1`) were rerun
unchanged. The probe is a copy of Y3's with two added columns: water stored on the surface and
cumulative rain, each recorded every second. The rerun series is **bit-identical** to Y3's for
every column Y3 recorded (largest difference 0.0). Outfall peak: 2.577 l/s with defaults, 1.274 l/s with
Y3's thresholds.

## 2. Volume budget, T2 (litres, whole 1020 s run)

| | default (1 mm / 3 mm) | Y3 scored (0.1 / 0.1 mm) |
|---|---:|---:|
| Rain on the street (engine ledger) | 263.2 | 263.2 |
| Roof runoff into the sewer | 190.0 | 190.0 |
| **Supplied in total** | **453.1** | **453.1** |
| Street → sewer through inlets, grate and manholes | 203.7 | 260.2 |
| Left on the street at the end | 59.4 | 2.9 |
| 2D gap: rain − to sewer − left on street | 0.00002 | −0.00001 |
| Through the last pipe into the outfall | 385.6 | 440.8 |
| Sewer gap: to sewer + roofs − outfall | 8.0 | 9.4 |
| Most the sewer ever got ahead of the rain (cumulative) | −0.73 | −0.73 |
| Largest 2D gap at any 1 s step | 0.0005 | 0.0006 |
| Supply rate while raining (l/s) | 1.26 | 1.26 |
| Outfall peak (l/s) / time | 2.58 / 741 s | 1.27 / 765 s |
| Inflow to the sewer from the street, peak (l/s) / time | 3.14 / 590 s | 0.73 / 766 s |
| Water on the street when burst 2 starts (540 s) | 67.8 | 2.6 |
| Most water on the street at once | 90.9 | 28.4 |
| 2D continuity error (engine) | −9e−13 % | 4e−13 % |
| 1D routing continuity error (engine) | 1.62 % | 1.62 % |

How to read it:

- **The surface closes to a hundredth of a millilitre**, at the end and at every 1 s step. The
  "most the sewer ever got ahead of the rain" row is negative in both runs. At no moment had the
  sewer received more than had fallen; the −0.73 l is the first second, when rain has fallen and
  nothing has drained yet.
- **The default run delivers *less* to the outfall (386 l against 441 l), not more.** The
  difference is the 59 l still parked on the street at the end.
- The sewer gap (8–9 l, about 2 %) is the same in both runs. It is the 1D routing error Y3
  already reported separately (failure 3), plus water still in the pipes at the end. It does not
  depend on the 2D thresholds. Not chased here.
- **Where the surplus "appears"**: nowhere; there is no surplus. The peak first shows on the
  surface side, as street → sewer inflow jumping to 3.1 l/s at 590 s, while the parked water
  falls from 91 l to 56 l in 40 s.

Timeline of the default run (litres on the street = cumulative rain − cumulative inflow to the
sewer):

| time (s) | raining? | on the street | street→sewer (l/s) | outfall (l/s) |
|---:|:---:|---:|---:|---:|
| 120 | end of burst 1 | 72.1 | 0.19 | 0.69 |
| 540 | burst 2 starts | 67.8 | 0.00 | 0.01 |
| 580 | yes | 90.7 | 0.90 | 0.10 |
| 600 | yes | 60.5 | 1.59 | 1.09 |
| 620 | yes | 56.3 | 0.63 | 1.97 |
| 700 | yes | 84.9 | 0.47 | 0.87 |
| 740 | yes | 56.9 | 0.98 | 2.55 |
| 1020 | no | 59.4 | 0.00 | 0.03 |

Two surges (around 590–620 s and 730–745 s). Each time the parked film falls by about 30 l, and
that water plus the current rain reaches the outfall about 20–30 s later.

### T4 (Y3's "95 l against 60 l"), from Y3's existing outputs

| | default | Y3 baseline |
|---|---:|---:|
| Rain on the street, whole run | 122.0 | 122.0 |
| Roofs, whole run | 87.9 | 87.9 |
| Outfall, whole run | 171.1 | 200.7 |
| Left on the street at the end | 32.5 | 2.7 |
| Parked on the street when the scoring window opens (420 s) | 67.9 | 2.7 |
| Supplied inside the window (street + roofs) | 59.4 | 59.4 |
| Outfall inside the window | 94.7 | 60.4 |
| Most the sewer ever got ahead of the rain | −0.73 | −0.73 |

The extra 35 l in the window is water from the 0–120 s burst. It was parked on the street and
released by the short bursts. Over the whole run the default outfall is 30 l *lower*.

## 3. Which setting switches it (T2, A Coruña)

| DRY_DEPTH | H_MOVE | outfall peak (l/s) | street→sewer peak (l/s) | on the street at 540 s (l) | left at end (l) | outfall total (l) |
|---:|---:|---:|---:|---:|---:|---:|
| 1 mm | 3 mm (defaults) | 2.58 | 3.14 | 67.8 | 59.4 | 385.6 |
| 0.1 mm | 3 mm | 2.41 | 2.93 | 67.7 | 73.9 | 371.3 |
| 1 mm | 0.1 mm | 1.27 | 0.73 | 2.7 | 3.2 | 440.4 |
| 0.1 mm | 0.1 mm (Y3 scored) | 1.27 | 0.73 | 2.6 | 2.9 | 440.8 |

**`H_MOVE` alone switches it.** `DRY_DEPTH` at 1 mm changes almost nothing when `H_MOVE` is
small. In every row the 2D balance closes to within 0.00002 l.

## 4. Minimal synthetic reproducer (no A Coruña geometry)

A 2 m × 1 m plane, 5 cm square cells (800 cells), bed falling 1 % toward one end, Manning 0.016,
closed on all sides except one grate: the last column of cells, coupled to a junction, then a 1 m
pipe, then a free outfall. Uniform rain at 50 mm/h (0.0278 l/s on the plane) through the same
rain API as Y3, on T2's schedule: 0–120 s and 540–780 s. `FULL_SWE`, 1 s routing step, end
1020 s. Deck: `results/coupling/wetdry_diagnosis/runs/plane_dd1mm_hm3mm/model.inp` (builder
`scripts/make_plane.py`). Each run takes under 1 s.

The plane is judged on the **street→sewer inflow**, which is purely 2D. Its sewer side has a
large 1D continuity error of its own (see the note below the table).

| case | street→sewer peak (l/s) | × rain rate | peak time (s) | parked when burst 2 starts (l) | left on plane at end (l) | 2D gap, worst 1 s (l) |
|---|---:|---:|---:|---:|---:|---:|
| defaults (1 mm / 3 mm) | 0.573 | 20.6 | 714 | 2.84 | 2.97 | 0.00001 |
| Y3 scored (0.1 / 0.1 mm) | 0.029 | 1.0 | 46 | 0.03 | 0.03 | 0.00001 |
| DRY 0.1 mm, H_MOVE 3 mm | 0.572 | 20.6 | 714 | 2.83 | 2.92 | 0.00001 |
| DRY 1 mm, H_MOVE 0.1 mm | 0.046 | 1.7 | 76 | 0.01 | 0.02 | 0.00001 |
| DRY 1 mm, H_MOVE 1 mm | 0.134 | 4.8 | 118 | 0.06 | 0.06 | 0.00001 |
| DRY 1 mm, H_MOVE 2 mm | 0.373 | 13.4 | 643 | 2.84 | 4.39 | 0.00001 |
| defaults, 10 cm cells | 0.457 | 16.5 | 715 | 2.34 | 2.13 | 0.00001 |
| defaults, 2.5 cm cells | 0.618 | 22.3 | 716 | 3.08 | 3.45 | 0.00001 |
| defaults, 0.5 s routing step | 0.578 | 20.8 | 714 | 2.84 | 2.98 | 0.00001 |
| defaults, 20 mm/h rain | 0.002 | 0.15 | 102 | 1.14 | 3.40 of 4.0 | 0.00001 |
| defaults, 80 mm/h rain | 0.588 | 13.2 | 606 | 4.54 | 2.67 | 0.00005 |
| defaults, 5 % slope | 1.141 | 41.1 | 711 | 2.84 | 3.15 | 0.00001 |
| Y3 scored thresholds, 5 % slope | 0.029 | 1.0 | 43 | 0.03 | 0.03 | 0.00001 |

In no case has more water entered the sewer than has fallen ("most the sewer got ahead"
is negative in every run; `runs/budget.csv`). The engine's 2D continuity error is below 1e−11 %
in every run.

What it shows:

- **It reproduces without the A Coruña geometry**: a uniform plane with one outlet, default
  thresholds, surges at 20× the rain rate.
- **`H_MOVE` is the switch; `DRY_DEPTH` is not.** The effect shrinks as `H_MOVE` shrinks and is
  gone at 0.1 mm.
- **The surge time can be predicted from the threshold alone.** A cell starts flowing at
  `H_MOVE + min(1 mm, H_MOVE/2)`. Burst 1 lays down 1.67 mm (50 mm/h × 120 s). With defaults the
  rest of the 4 mm comes 168 s into burst 2: predicted 708 s, observed 714 s. With `H_MOVE` 2 mm
  (start at 3 mm): predicted 636 s, observed 643 s. At 80 mm/h (2.67 mm after burst 1): predicted
  600 s, observed 606 s. With `H_MOVE` 1 mm the start depth (1.5 mm) is reached inside burst 1
  (108 s), so the film never parks for long.
- **Rain intensity**: at 20 mm/h the whole storm lays down 2 mm, never reaching 4 mm. 85 % of the
  rain stays on the plane for good, and nothing surges.
- **Cell size**: present at 10, 5 and 2.5 cm with similar size (does not go away with refinement).
  **Routing step**: no effect. **Slope**: present at 5 %, with a sharper surge.

Note on the plane's sewer side: the 1D routing continuity error is 10–18 % (99 % at 20 mm/h). A
trickle of 0.01–0.04 l/s into a 0.38 m junction box and a 90 mm pipe is reported as lost
(`sewer_gap_l` 1.1–1.6 l of 10 l). This *loses* water and does not depend on the 2D thresholds
(13 % with Y3's thresholds). I take it to be a property of my synthetic set-up, not chased. It may
be related to Y3's separate observation of a 1D routing error (1.2–2.6 %). That observation is
out of scope here.

## 5. Where it is in the code

Engine `4eb5ff84`, `src/engine/2d/solver/ExplicitInertialSolver.cpp`:

- **Lines 1465–1468**: the activation thresholds. `band = min(1 mm, H_MOVE/2)`;
  `h_on = H_MOVE + band`, `h_off = H_MOVE − band`. At the default, a dry cell needs **4 mm** to
  start flowing and a flowing cell stops below **2 mm**.
- **Lines 1477–1481**: the test. A cell becomes active only if its depth ≥ the threshold, or a
  coupling flux on it is already non-zero, or it is a pinned boundary cell. The comment at 1458
  says "Rain alone does NOT activate — that is the point of the lazy tier."
- **Lines 1424–1442** (`lazySourcesOnly`): inactive cells receive their rain as pure storage
  (`applyCellSources`). No water leaves them.
- **Lines 1507–1510** (comment, and the halo after it): a face carries flow only when both cells
  on it are active.
- **Line 3090**: the inlet/grate/manhole exchange skips inactive cells (`if (... !cell_active_[ci])
  continue;`). A grate under a film thinner than the activation depth does not drain at all.
- `DRY_DEPTH` (for comparison): under `FULL_SWE` it only zeroes the velocity used on a cell at or
  below 1 mm (`SweKernels.hpp:262–271`; called from `ExplicitInertialSolver.cpp:2284–2288`). The
  face is not closed, which is why it is not the switch here. (Under `LOCAL_INERTIAL` and
  `DIFFUSIVE_WAVE`, a face whose flow depth is ≤ `DRY_DEPTH` is a wall: lines 2033 and 2372.)

In plain language: the solver saves time by not computing flow on cells that are "too dry to
matter". Rain on those cells is added to their storage and nothing else happens. On most
flooding problems "too dry" (under 3–4 mm) really is negligible. On this street, all the flow is
thinner than that, so almost the whole street is treated as too dry to flow. Rain piles up as a
still film. When enough piles up (4 mm) the cells switch on together and the film drains at once.
No water is clipped, floored or reset: it is held and released later. That is why the
continuity figure stays at zero. Every litre is accounted for. It is just late.

Positivity clipping (the other place water could be created) was also checked. The manual
(Ch. 9 §9.5.4) and the code cap each face's export at a share of the exporting cell's volume, so
a cell cannot go negative. The "zero floor at the cell update" is documented as a backstop that
does not engage. The independent per-second budget above (largest gap 0.0006 l) agrees.

## 6. What the manual says

`docs/manuals/engine/sections/Chapter2-InputFileReference.md:2583`:
`H_MOVE`, default 0.003 m, "Flux-activation depth: a cell below it is source-only (rain
accumulates, no face flux)".
`docs/manuals/reference/hydraulics/sections/Chapter9-TwoDimensional.md` §9.5.7 "The active set"
(lines 1201–1222): the hysteresis band, inactive cells integrated lazily, and that rain alone never
activates a cell. It says the scaling of the band with `H_MOVE` "matters on shallow benchmarks"
(an earlier fixed band froze wetting fronts).
§9.7.2 (lines 2380–2383): a draining cell "comes to rest at a film at or just below `DRY_DEPTH`,
which the solver treats as immovable".
§9.9: every term of the 2D balance is booked from the volume actually applied, so the balance
cannot see timing, only totals.

Nothing in the manuals found here warns that the default `H_MOVE` makes rain-on-grid with sheet
flow thinner than ~4 mm hold the rain, or recommends a smaller `H_MOVE` for such surfaces.
(Searched: both input-reference and hydraulics-reference chapters, application chapters 6 and 7,
hydrology chapter 8.)

## 7. Are the scored Y3 runs free of it?

Much less affected, not completely free. With 0.1 mm thresholds a cell starts flowing at
0.15 mm and stops below 0.05 mm, so at most roughly 0.05–0.15 mm can stay parked. That is about
2.5–7.5 l on the 49.5 m² street. Measured in the scored T2: 2.6 l on the street between bursts
and 2.9 l at the end (1.1 % of street rain). Scored T4: 2.7 l. No surge: street→sewer inflow
rises smoothly to the rain rate (0.731 l/s) and stays there. A smaller threshold was not tried;
the effect on scores of the remaining ~1 % is below Y3's volume bands only for larger elements
(not checked element by element).

## 8. What could not be established

- Whether the engine team regards the default `H_MOVE` as wrong for rain-on-grid, or as
  documented and the user's responsibility. Not asked; nothing was posted.
- Element-by-element effect of the ~1 % residual parking in the scored runs on Y3's scores.
- GPU backend: not run (the Kokkos code has the same thresholds,
  `src/engine/2d/gpu/ExplicitKokkosSurfaceSolver.cpp:1382–1385`, but its behaviour was not tested).
- `LOCAL_INERTIAL` and `DIFFUSIVE_WAVE` with default thresholds on the synthetic plane: not run.
  Y3's `_li` and `_dw` variants used 0.1 mm thresholds.
- The cause of the large 1D continuity error on the synthetic plane's own sewer (section 4 note).
- Whether a grate cell under a film thinner than the activation depth ever drains at all.
  Line 3090 suggests not, unless the halo activates it. It was not traced cell by cell.
- No engine change was made or tested. The likely remedy (a smaller `H_MOVE` for thin sheet flow,
  or a warning) is named only.

## 9. Incidents during this diagnosis

- The first two synthetic-plane runs failed in the probe: the subcatchment read returns error 9
  when a deck has none. The probe copy now skips that read.
- The next plane run used the wrong rain units (mm/h written where the API takes m/s, so 50 m/s
  of rain). It ran 568 s without finishing and I stopped it by hand. Those case folders are kept
  in `runs/_invalid_rain_units/` with a note, and their rows stay in `runs/runs.csv` (status
  `error`). None is used above.
- Other sessions ran engine jobs and builds during this work (load up to 92). The runner waited
  for them each time; no run of mine overlapped another engine run.

## 10. Files

All under `results/coupling/wetdry_diagnosis/` in this worktree (git-ignored, reviewable):

- `scripts/diag_probe.py`: copy of Y3's `coruna/probe.py` plus storage and cumulative-rain
  columns, a progress line, and the zero-subcatchment guard.
- `scripts/run_case.py`: one run at a time, niced, waits for an idle machine, logs to `runs/runs.csv`
  (wall time, threads, CPU, engine commit, load before).
- `scripts/make_plane.py`: the synthetic tilted-plane reproducer builder.
- `scripts/budget.py`: the independent budget. Writes `runs/budget.csv`.
- `runs/<case>/`: deck (`model.inp`), `forcing.json`, `info.json`, `result.json`,
  `result.series.csv`, `model.rpt`, `run.log` for each case. **Minimal reproducer:
  `runs/plane_dd1mm_hm3mm/model.inp`** (with its `forcing.json`; rain is applied through the API,
  `RAINFALL_MODE NONE`). No `surface.h5` was written (`REPORT_2D NO`).
