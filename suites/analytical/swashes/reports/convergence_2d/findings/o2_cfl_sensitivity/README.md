> **Note (revision):** the table below was measured with the default decks (FLOAT32 output, `.6g` initial depth). The
> corrected-deck follow-ups (17-digit INIT_DEPTH, FLOAT64 output; MUSCL off; immersed CFL 0.4/0.25/0.1; flat CFL 0.1 to 1000 s)
> are in `results_followups.csv` (script `o2_followups.py`) and are summarised in `../../report.md` (Finding 2), which supersedes
> the immersed-bed rows here: with the exact rest start the immersed CFL 0.1 case grows later (2.7e-7 m at 100 s, 0.21 m at 200 s).

# o2 lake-at-rest: CFL and strip-width sensitivity

Question: is the order-2 (RECONSTRUCTION_ORDER 2, FULL_SWE, LTS_TIERS 1) lake-at-rest growth a CFL- or mesh-dependent
linear instability? Engine fdef8d32, THREADS 3, cpu backend, `caffeinate -i nice -n 10`, one run at a time, t = 200 s,
output every 1 s. Script: `o2_cfl_sensitivity.py` (and `... extra 0.1`); data: `results.csv`, `results_extra.csv`;
decks and `.rpt` in the run folders. Numbers are max |eta - 0.5| (m) / max speed (m/s) over wet cells.

| bed | nx | CFL | strip W2d (m) | steps | t = 10 s | t = 100 s | t = 200 s |
|---|---|---|---|---|---|---|---|
| flat | 25 | 0.5 (existing run, `../lake_flat_o2_nx25`) | 2 | - | 0 / 7e-17 | 0.147 / 0.729 | 0.192 / 1.3 |
| flat | 25 | 0.4 | 2 | 10102 | 0 / 2e-14 | 0.134 / 1.13 | 0.219 / 1.24 |
| flat | 25 | 0.25 | 2 | 12514 | 0 / 9e-17 | 0 / 4e-15 | 0.165 / 0.902 |
| flat | 25 | 0.1 | 2 | 30400 | 0 / 3e-15 | 0 / 3e-15 | 0 / 3e-15 |
| flat | 25 | 0.5 | 10 | 6398 | 0 / 7e-17 | 0 / 6e-13 | 1.5e-7 / 8e-7 |
| immersed | 25 | 0.1 | 2 | 40340 | 1.2e-8 / 1.3e-7 | 0.093 / 1.41 | 0.188 / 1.15 |
| immersed | 100 | 0.1 | 2 | 138720 | 1.4e-8 / 1.6e-7 | 0.0123 / 0.502 | 0.0588 / 0.323 |

## What it shows

- The flat-bed growth is **not a fixed threshold; it is CFL-dependent**: lowering CFL delays the onset (0.5 and 0.4: grown by
  100 s; 0.25: grown by 200 s but not at 100 s) and at CFL 0.1 nothing grows in 200 s (3e-15 m throughout). Consistent with
  a growing numerical mode whose onset time or rate depends on dt. Whether CFL 0.1 is truly stable or only slower
  than 200 s is **not established** (no longer run was made).
- A **wider strip (10 m, 10 cells across) at CFL 0.5 delays the growth** a lot: 6e-13 at 100 s and 1.5e-7 m at 200 s (vs 0.19 m
  with 2 cells across). So the 2-cell-wide strip makes it worse but is not the only trigger (the value at 200 s is rising
  from rounding level, so growth is probably still under way).
- **The bump bed is unstable even at CFL 0.1** (immersed nx 25 and nx 100: 0.19 m and 0.059 m at 200 s). So lowering CFL
  to 0.1 cures the flat-bed case in this window but not the lake-at-rest-immersed case; a bed-dependent mechanism
  (varying bed and/or wet-dry cells) adds to whatever the flat case shows.
- No stable CFL for the convergence matrix was found for the bump cases (only CFL 0.1 was tried there; 0.4 and 0.25 were not
  run on the bump). The matrix was not rerun.

## Diagnostics and documentation

- The `.rpt` of the o2 runs (existing `runs/lake-at-rest-immersed/o2_nx25/model.rpt`, and these) contains no message about CFL or
  reconstruction order being adjusted (the only matches are the dummy 1D network warnings; no "reduced to 0.5").
- Docs: `docs/manuals/engine/sections/Chapter7-TwoDimensionalCpu.md` line 32 shows `CFL_NUMBER 0.4` in the order-2 example
  fragment, and line 48 says FULL_SWE with CFL above 0.5 is reduced to 0.5 with a diagnostic (so 0.5 is accepted as is; consistent
  with no diagnostic here). Source of that rule: `src/engine/2d/solver/ExplicitInertialSolver.cpp:293` ("reduced to 0.5 (positivity
  bound of the Godunov update)"). `SolverOptions2D.hpp:503-508` describes CFL 1.0 as the linear stability limit and the default as 0.7.
  I found no CFL limit stated specifically for order 2.
