# A Coruña BLOCK facility (Sañudo et al. 2024): rainfall to sewer on a street with roofs

Twelve laboratory tests on a 1:1 street section with four roofs, four kerb inlets, a long grate,
four manholes and a pipe network (Zenodo 7941067, CC BY 4.0). Rain falls on the 2D street mesh,
enters the 1D sewer through `[2D_NODE_COUPLING]` elements, and is measured at each inlet and at
the outfall. The rules for scoring were written before any run:
`../reports/y3_coruna/scoring_rules.md`. Results: `../reports/y3_coruna/report.md`.

| File | Purpose |
|---|---|
| `fetch_data.py` | download the dataset from Zenodo and check SHA-256 |
| `reduce.py` | 5 Hz database to 1 s reference files in `reference/` |
| `model.py` | build the deck (mesh from the elevation model, network, coupling) and the rain schedule |
| `probe.py` | run one deck through the engine library and sample exchanges, pipe flows and depths |
| `run.py` | staged runs, one at a time, with wall time, threads, CPU and engine commit logged |
| `score.py`, `report.py` | metrics, bands, convergence rule, CSVs, tables and figures |
| `iber_swmm_reported.csv` | Iber-SWMM numbers printed in the paper (not digitized) |
| `provenance.yaml` | source, licence, what is redistributed |

```sh
python suites/coupling/coruna/fetch_data.py
python suites/coupling/coruna/reduce.py
python suites/coupling/coruna/run.py --stage coarse --wait-for-idle
python suites/coupling/coruna/run.py --stage step --wait-for-idle
python suites/coupling/coruna/run.py --stage scored --step S --lid F --wait-for-idle
python suites/coupling/coruna/report.py --step S --lid F
```

The engine library is found through `OPENSWMM_BUILD_DIR` (see `harness/engines.py`). Run output
goes to `results/coupling/y3_coruna/<stage>/<run>/` (git-ignored); every deck, forcing file and
log stays there for review.
