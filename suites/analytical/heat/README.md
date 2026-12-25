# heat — references for heat transport: surface exchange, bed zone, ground conduction

Heat balances with known answers for the engine's heat transport: a still
water body settling to its equilibrium temperature under constant weather,
a water body and its bed zone relaxing to the deep-ground temperature, the
bed zone under a daily water-temperature cycle, and a daily temperature wave
conducted into deep ground. One comparison against a monitoring dataset is
listed as planned; no dataset has been selected for it.

| case | checks | reference | status |
|---|---|---|---|
| `pond-equilibrium-temperature` | Still water body under constant weather: equilibrium temperature and the approach to it | Martin et al. (2018) | reference + tests; first engine run, see ENGINE_RUN_REPORT.md |
| `bed-two-body-relaxation` | Water body and bed zone relaxing to the deep-ground temperature (exact two-body solution) | Bencala and Walters (1983); Runkel (1998) | reference + tests; first engine run, see ENGINE_RUN_REPORT.md |
| `bed-daily-signal` | Bed zone under a daily water-temperature cycle: amplitude ratio and phase lag | Bencala and Walters (1983); Runkel (1998) | reference + tests; first engine run, see ENGINE_RUN_REPORT.md |
| `ground-column-daily-signal` | Daily surface-temperature wave conducted into deep ground (damped travelling wave) | Stallman (1965) | reference + tests; first engine run, see ENGINE_RUN_REPORT.md |
| `stream-temperature-dataset` | Stream or channel temperature against an open monitoring dataset (none selected yet) | Blumensaat et al. (2026); [The UWO dataset of Blumensaat et al. (2026), main record] | planned (no data) |

## Status

Four cases have been run against an engine: OpenSWMM Engine 6.0.0-alpha.4 on
2026-12-22. `ENGINE_RUN_REPORT.md` holds the measured errors, the verdicts,
the departures from each case's stated setup and what could not be graded.
The status column of the table above and the status line of each
`definition.md` are written by the shared generator and still describe the
cases as they stood before that run.

`python run_regression.py --suite analytical/heat` builds a deck for each
variant, runs it and grades the output against the committed reference
table. The engine is the registry's `openswmm-v6`, the `OPENSWMM_EXE`
environment variable, or `--exe`. With no engine every engine cell is
`UNAVAILABLE`, which the verification badge counts as unchecked. A variant
that no input file can express and the planned dataset case are `SKIP`. A
committed case file that no longer matches what the formulas produce is
`ERROR`. The tolerances in each `definition.md` are still proposals: the
first run is evidence for settling them, and none was changed by it.

The engine does not write the bed-zone temperature to any output. The bed
columns and the energy closure of `bed-two-body-relaxation` are therefore
not graded, and `bed-daily-signal` is graded on a bed response inferred from
the heat balance of the water, not on a reported bed temperature.

## Layout

| path | holds |
|---|---|
| `references.py` | the reference expressions, numpy and the standard library only |
| `cases.py` | the case registry: statement, formulas and their origin, parameters, metric, sources |
| `cases/<id>/definition.md` | what is modelled, what is measured, metric and proposed tolerance |
| `cases/<id>/provenance.yaml` | parameters, column meanings, sources with DOI |
| `cases/<id>/reference.csv` | the reference table (absent for a planned case) |
| `decks.py` | the engine input of every variant, written from the case parameters |
| `grade.py` | the graders: engine series against the reference table, with the registry's tolerances |
| `enginerun.py` | the list of variants, their runs and the result tables |
| `suite.py` | the suite entry: `run`, `report`, `--gen-refs` |
| `ENGINE_RUN_REPORT.md` | the graded run of 2026-12-22 |

The three case files are written from the registry:

```
python -m suites.analytical.heat.suite --gen-refs
```

`tests/test_ref_heat.py` checks the expressions against limiting cases,
identities, conservation and independent numerical integration, and that the
committed files are current. `tests/test_run_heat.py` checks, with no engine,
that the decks are deterministic and state the cases, that each grader passes
on output built from the reference and fails on wrong output, and that a
missing executable gives no `PASS`. Citations and DOIs come from
`suites/analytical/literature.py`; the map of literature to cases is in the
manual (`docs/manual/reference/literature.rst`).

## Notes on the references

- The equations are the engine's own, from the OpenSWMM Engine Water Quality
  Reference Manual, Chapter 9; each formula in a definition names its
  section. A case here therefore checks that the engine solves the
  documented equations, not that those equations describe a real stream.
  The planned dataset case is where that second question belongs.
- The manual does not state the Bowen coefficient, the Stefan-Boltzmann
  constant or the absolute-temperature offset. The values used
  (0.061 kPa/degC, 5.67e-08 W/m2/K4, 273.15) were read from the engine's
  headers on 2026-12-22. The manual lags the code in places: the engine's
  source must be checked against every formula when the decks are written.
- `pond-equilibrium-temperature` has an exact part (the equilibrium, a root
  found by bisection) and a numerical part (the approach in time, a
  fourth-order Runge-Kutta integration of the documented equation). The
  numerical part is not a closed form; its convergence under step halving is
  in the table header and it is checked against an independent quadrature.
- `bed-two-body-relaxation` and `bed-daily-signal` are exact solutions,
  derived in the cases, of the linear bed-zone equations of manual section
  9.3.11. The manual says a heat source cannot be a time series, so how the
  daily water-temperature cycle is imposed on the engine is open.
- `ground-column-daily-signal` targets the porous ground heat of the 2D mesh
  aquifer, which the engine's design note labels experimental. The damped
  wave is the classical solution usually cited from Carslaw and Jaeger; that
  record was not confirmed, so it is named in words and not in the
  bibliography.
- Solver columns: the cases on the conveyance network name the engine's
  three transport solvers (`LEGACY`, `EULERIAN_ARD`, `LAGRANGIAN`), since all
  three carry temperature. The ground column is on the mesh aquifer, which
  that option does not govern, and names none.
- Martin et al. (2018), Bencala and Walters (1983), Runkel (1998) and
  Stallman (1965) were confirmed as records by DOI; none was read. They are
  cited for the lineage the engine manual gives, not as the source of any
  formula here.
