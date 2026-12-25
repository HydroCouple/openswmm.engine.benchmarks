# groundwater — closed-form references for the 2D groundwater module

Classical solutions of saturated flow that a 2D groundwater model can be set
up to reproduce: radial flow to a well, a steady recharge mound between two
fixed heads, drainage of an aquifer to a stream, and the response to a step
in boundary head; and one of solute transport, the front of a sorbing
solute in uniform flow. One laboratory experiment is listed as planned.

| case | checks | reference | status |
|---|---|---|---|
| `theis-radial-drawdown` | Transient radial drawdown to a well of constant discharge (Theis) | Theis (1935) | reference + tests, no engine run |
| `dupuit-recharge-mound` | Steady water table between two fixed heads with uniform recharge (Dupuit) | Troch et al. (2013); Kirkham (1958) | reference + tests, no engine run |
| `boussinesq-recession-profile` | Boussinesq drainage recession: water-table shape (nonlinear similarity form) | Brutsaert and Nieber (1977); Troch et al. (2013) | reference + tests, no engine run |
| `boussinesq-recession-outflow` | Boussinesq drainage recession: outflow, head and storage in time | Brutsaert and Nieber (1977); Troch et al. (2013) | reference + tests, no engine run |
| `step-head-erfc` | Response to a step change in boundary head (linearised, erfc) | Troch et al. (2013) | reference + tests, no engine run |
| `sorbing-front-retarded` | Advancing front of a linearly sorbing solute in uniform groundwater flow (retarded front behind a flux inlet) | Ogata and Banks (1961); Lindstrom et al. (1967) | reference + tests; first engine run, see ENGINE_RUN_REPORT.md |
| `vauclin-1979-recharge` | Transient water-table recharge experiment (Vauclin et al. 1979) | Vauclin et al. (1979) | planned (no data) |

## Status

No case here has been run against an engine. `python run_regression.py --suite
analytical/groundwater` reports every case as `SKIP`, which the verification badge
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
python -m suites.analytical.groundwater.suite --gen-refs
```

`tests/test_ref_groundwater.py` checks the closed forms against limiting cases,
identities, conservation and independent numerical integration, and that the
committed files are current. Citations and DOIs come from
`suites/analytical/literature.py`; the map of literature to cases is in the
manual (`docs/manual/reference/literature.rst`).

## Notes on the references

- Theis: the well function is evaluated by series below `u = 1` and a
  continued fraction above; the tests compare both with quadrature.
- Dupuit mound: the parabolic profile follows from the Dupuit assumptions
  and is derived in the case; the catalogues did not search the originals.
- Boussinesq recession: the nonlinear equation's late-time solution for an
  aquifer on a flat base draining to a channel at the base level, which
  keeps its shape while it decays. Derived in the case by separating
  variables; no linearisation.
- Step response: the linearised equation with constant transmissivity; the
  case states the head change for which the linearisation holds.
- Sorbing front: the solution behind an inlet of fixed solute flux, with
  velocity and dispersion divided by the retardation factor. This is the
  inlet the engine has, and since 2026-12-22 it is the reference an engine
  run is graded against. The Ogata-Banks solution for a fixed concentration
  at the inlet, evaluated with the transport suite's `ogata_banks`, is
  tabulated beside it for comparison. The retardation factor is derived in
  the case from the sorption relation in the engine's design note;
  groundwater transport is listed as experimental in the engine manual.
  The engine's cells are expected failures (XFAIL) on the concentration and
  front limits, because first-order upwind transport adds numerical
  dispersion; the mass balance and the retardation clock are met. See
  `ENGINE_RUN_REPORT.md`.

What an engine model needs (a well or sink term, fixed-head boundaries,
uniform recharge, sorption and dispersion) is stated per case and has not
been checked against the engine's groundwater module.
