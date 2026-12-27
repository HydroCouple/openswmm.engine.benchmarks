# RD-52: long-wave run-up and the Malpasset dam break

Two 2D cases of the HEC-RAS verification report (Brunner et al., RD-52, September 2020 edition).

    python run_regression.py --suite rd52_2d --exe /path/to/openswmm

## Data

The suite downloads about 1 MB on first use into `results/rd52_2d/data` and checks each file against a
SHA-256 in `cases.py`. Nothing downloaded is stored in this repository. To run offline, put the
files in a folder and pass `--data-dir`. Without them the cells read `UNAVAILABLE`.

| Files | From | Terms |
|---|---|---|
| `initial_condition.txt`, `Shoreline.csv`, `t160.csv`, `t175.csv`, `t220.csv` | `anuga-community/anuga_core`, benchmark 1 of the 2004 long-wave run-up workshop | None stated for the data |
| `geo_malpasset-small.slf` | `ogoe/OpenTelemac`, TELEMAC-2D example | GPL |

`malpasset_measured.csv` holds the station coordinates, levels and arrival times printed in Tables 2 to
4 of Biscarini et al. (2016), Water 8(11):545, CC BY 4.0.

## Run-up (4.2.7)

A wave with a leading depression on a frictionless 1:10 slope (Carrier, Wu and Yeh, 2003). Cells are 3 m near the
shore, growing to 10 m, as RD-52's text describes (its Table 4-14 says 5 m).

- **Graded:** water level at 160, 175 and 220 s for x < 800 m. The RMSE must be under 5 % of the
  reference's range. The limit was set after the first runs, which gave 0.4 to 0.7 % at second order and 1.9 to 3.2 % at first.
- **Reported:** shoreline position. It depends on the depth taken as the shore (0.05 m here), because a thin film stays on the slope.
- The strip is three cells wide. With one row the second-order slope fit has no neighbours across
  and gives the first-order result.

## Malpasset (4.4.1)

The dam failed on 2 December 1959. The mesh (26,000 triangles), bed and initial state are TELEMAC's: reservoir at 100 m, sea at 0 m, dry
valley. The dam disappears at the start (RD-52 opened a breach in 7 s) and the run lasts 4,000 s.

| Case | Manning's n | Compared with |
|---|---|---|
| `malpasset-field` | 0.035 | 17 levels surveyed by the police; times at three transformers |
| `malpasset-model` | 0.025 | Levels and arrival times at nine gauges of a 1:400 physical model |

The report prints all three sets for both runs. `PASS` means that the run finished and conserved mass; the
fit is never graded. Arrival is the first 5 s report with more than 0.05 m of water. A mark on ground that stays dry is
compared with the nearest flooded cell, and `scores.json` gives the distance.
