# lid — closed-form references for LID layers, and planned datasets

Balances of a single LID unit that have exact solutions: drawdown of the
storage layer through an underdrain, the steady flux balance under constant
inflow, and a fill-and-drain event with seepage. Four open monitoring
datasets are listed as planned cases.

| case | checks | reference | status |
|---|---|---|---|
| `storage-drawdown-underdrain` | Storage-layer drawdown through an underdrain (orifice-type drain law) | Niazi et al. (2017); Rossman and Simon (2022) | reference + tests, no engine run |
| `steady-ponding-percolation-balance` | Steady flux balance of a soil-over-storage unit under constant inflow | Niazi et al. (2017); Rossman (2010) | reference + tests, no engine run |
| `storage-event-layer-balance` | Fill-and-drain event of a storage layer with seepage and underdrain: level and mass balance | Niazi et al. (2017); Rossman and Simon (2022) | reference + tests, no engine run |
| `hadfield-green-roof-dataset` | Green roof test beds, Sheffield: the Hadfield 5-year dataset | De-Ville et al. (2020); Peng and Stovin (2017) | planned (no data) |
| `usgs-omaha-bioretention-dataset` | Two bioretention gardens, Omaha, Nebraska: USGS water-balance data 2011-17 | Water Balance Monitoring Data for Two Bioretention Gardens in Omaha, Nebraska 2011-17; Platz et al. (2020) | planned (no data) |
| `usgs-madison-permeable-pavement-dataset` | Permeable pavement research facility, Madison, Wisconsin: USGS data 2014-16 | [USGS dataset: Permeable Pavement Research Facility, Madison WI (2014-2016)]; Platz et al. (2020) | planned (no data) |
| `breuil-rain-gardens-dataset` | Breuil rain gardens, Paris: two lined cells, June 2024 to June 2025 | Berthier et al. (2025) | planned (no data) |

## Status

No case here has been run against an engine. `python run_regression.py --suite
analytical/lid` reports every case as `SKIP`, which the verification badge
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
python -m suites.analytical.lid.suite --gen-refs
```

`tests/test_ref_lid.py` checks the closed forms against limiting cases,
identities, conservation and independent numerical integration, and that the
committed files are current. Citations and DOIs come from
`suites/analytical/literature.py`; the map of literature to cases is in the
manual (`docs/manual/reference/literature.rst`).

## Notes on the references

- The catalogues found no paper that verifies the SWMM LID module against a
  closed form. The expressions are derived in the cases from the layer
  balances as Niazi et al. (2017) describe the module. Two points are
  assumptions and are marked as such in the definitions: the exponential
  form of the soil percolation law, and the head the underdrain law uses
  (depth of water above the drain offset).
- Drawdown is exact for the exponents stated: `n = 0.5` (orifice) and
  `n = 1` (linear).
- The planned dataset cases carry the DOI and licence as the catalogues
  record them and what would be compared. No data file was downloaded and
  the folders hold no measurements. The licence of the USGS Madison dataset
  is `unverified`.
