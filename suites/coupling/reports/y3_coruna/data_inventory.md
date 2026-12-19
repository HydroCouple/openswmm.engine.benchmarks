# A Coruña BLOCK facility: what the dataset holds

Source: Zenodo record 7941067 (doi 10.5281/zenodo.7941067), CC BY 4.0. Paper: Sañudo et al. (2024),
Hydrological Processes 38(1), e15068 (doi 10.1002/hyp.15068), CC BY 4.0. Files are fetched and
checksummed by `suites/coupling/coruna/fetch_data.py`.

## Tests

All twelve tests are in the database, one table each, 3001 rows at 0.2 s (0 to 600 s). Rain starts
at 120 s on that clock. "Runoff" tests add a steady surface inflow at two runoff generators
(SD1 on the west edge, SD2 on the south edge), nominally 1 l/s each.

| Test | Hyetograph | Rain (nominal mm/h, seconds after rain onset) | Surface inflow |
|---|---|---|---|
| T01 / T07 | H1 | 30 for 0–240 | none / 2 × 1 l/s |
| T02 / T08 | H2 | 50 for 0–240 | none / 2 × 1 l/s |
| T03 / T09 | H3 | 80 for 0–240 | none / 2 × 1 l/s |
| T04 / T10 | H4 | 30 for 0–15, 50 for 60–75, 80 for 120–135 | none / 2 × 1 l/s |
| T05 / T11 | H5 | 50 for 0–15, 60–90 and 135–180 | none / 2 × 1 l/s |
| T06 / T12 | H6 | 30, 50, 80, 80, 50, 30 in 30 s blocks over 0–180 | none / 2 × 1 l/s |

The paper treats T1–T3 (steady) as the calibration tests for the manhole capacity and the rest as
validation. This suite follows the same split.

## Measured quantities

| Quantity | Columns | Tests | Notes |
|---|---|---|---|
| Flow into inlets 1–4 | `Inlet_1..4` | all | time series |
| Flow at the outfall | `Outfall` | all | time series |
| Flow into the long grate (inlet 5) | `Inlet_5` | T01–T03 | one steady value per test, stored as a constant column |
| Flow through each manhole lid | `In_Manhole_1..4` | T01–T03 | one steady value per test; column absent in T04–T12 |
| Roof runoff, roofs 1–4 | `Roof_1..4_mh` | T01–T05 | series; empty from about 480–540 s; all empty in T06–T12 |
| Surface water depth | `d_gauge_01..09` | all | nine ultrasonic gauges, 0.13 mm resolution |

Not in the dataset: pipe flows or depths inside the sewer, velocities, the second repeat of each
test, and the Iber-SWMM model output.

## Things found in the data that a user must know

| # | Finding | Evidence | What this suite does |
|---|---|---|---|
| 1 | Flow columns are labelled m³/s but hold l/s | T1 outfall plateau 0.72–0.74; paper Figure 7 shows 0.7 l/s | treated as l/s |
| 2 | Roof series of T01–T03 fall from about 240 s although the rain lasts to 360 s | roof hydrographs against the hyetograph | roofs scored only up to 240 s in T01–T03; asked in `DATA_REQUEST.md` |
| 3 | Set 1 outfall reads −0.01 to −0.03 l/s before rain | `reference/zero_offset.csv` | added to the uncertainty band, not subtracted |
| 4 | Set 2 outfall before rain is 2.04–2.12 l/s, not 2.00 | same file | baseline uses the nominal 1 l/s per generator; measured value explored as a sensitivity |
| 5 | Timing of H6 is not tabulated | procedure document Figure 2 only | read from the figure, 30 s blocks |
| 6 | Elevation files `ROOF_1.asc` and `ROOF_2.asc` are swapped against the scheme's roof numbers | extents against paper Table 1 | mapped by position |
| 7 | Sewer geometry file gives pipe roughness 0.005; the paper says 0.008 | geopackage attribute against paper text | 0.008 baseline, 0.005 sensitivity |
| 8 | Rain maps contain small negative cells; means over the street are 29.5 / 53.2 / 83.8 mm/h, the paper quotes 30.3 / 54.2 / 85.0 | map statistics | negatives set to zero; maps used as given |
| 9 | Depth gauges start with standing water in places (gauge 4 about 5 mm) | first 100 s of each test | depth scored both as recorded and as rise above the pre-rain level |
| 10 | Weir and orifice coefficients of the inlets and manholes in Iber-SWMM are not published | paper text | engine defaults; manhole lid opening calibrated as the paper did |

## Model inputs taken from the paper

Manning's n 0.016 (street), 0.025 (roofs), 0.008 (pipes); no initial loss; roofs as SWMM
subcatchments draining to their manhole; warm-up rain followed by a dry period before each test;
sewer solved with dynamic wave routing.
