# hydrology — closed-form references for runoff and infiltration

The kinematic-wave hydrograph of a plane, SWMM's nonlinear-reservoir
subcatchment under constant rain, and Green-Ampt infiltration under steady
rain with the Mein-Larson ponding time.

| case | checks | reference | status |
|---|---|---|---|
| `kinematic-plane-hydrograph` | Kinematic-wave hydrograph of a plane: rising limb, equilibrium and recession | Henderson and Wooding (1964); Woolhiser and Liggett (1967) | reference + tests, no engine run |
| `nonlinear-reservoir-constant-rain` | Nonlinear reservoir (SWMM subcatchment) under constant rainfall | Rossman and Huber (2016) | reference + tests, no engine run |
| `green-ampt-ponding` | Green-Ampt infiltration under steady rain with Mein-Larson ponding time | Mein and Larson (1973); Green and Ampt (1911) | reference + tests, no engine run |

## Status

No case here has been run against an engine. `python run_regression.py --suite
analytical/hydrology` reports every case as `SKIP`, which the verification badge
counts as unchecked, and `ERROR` if a committed case file no longer matches
what the formulas produce. The tolerances in each `definition.md` are
proposals to be settled when the first engine runs are graded.

## Layout

| path | holds |
|---|---|
| `references.py` | the closed forms, numpy and the standard library only |
| `cases.py` | the case registry: statement, formulas and their origin, parameters, metric, sources |
| `cases/<id>/definition.md` | what is modelled, what is measured, metric and proposed tolerance |
| `cases/<id>/provenance.yaml` | parameters, column meanings, sources with DOI |
| `cases/<id>/reference.csv` | the reference table (absent for a planned case) |

The three case files are written from the registry:

```
python -m suites.analytical.hydrology.suite --gen-refs
```

`tests/test_ref_hydrology.py` checks the closed forms against limiting cases,
identities, conservation and independent numerical integration, and that the
committed files are current. Citations and DOIs come from
`suites/analytical/literature.py`; the map of literature to cases is in the
manual (`docs/manual/reference/literature.rst`).

## Notes on the references

- Horton infiltration is not repeated here: `analytical/manufactured` has
  `infil-horton-constant-rainfall`. The saturated Green-Ampt trajectory is
  there too (`grnampt-saturated-trajectory`); the case here adds the
  pre-ponding period.
- The nonlinear reservoir has no elementary closed form for the 5/3
  exponent; the reference gives the time to reach a depth as an exact
  infinite series, checked against numerical integration.
- The solution of Srivastava and Yeh (1991) for transient infiltration to a
  water table is not included: it was not implemented.
