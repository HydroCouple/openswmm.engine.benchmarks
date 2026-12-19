# Data request: A Coruña BLOCK facility dataset (Zenodo 7941067)

Draft questions for the dataset authors. Nothing has been sent. Each item names what is missing,
why it matters for the benchmark, and what the suite does in the meantime.

| # | Missing or unclear | Why it matters | Stop-gap used here |
|---|---|---|---|
| 1 | Roof runoff series: in T01–T03 they fall from about 240 s while the rain lasts to 360 s; they stop at about 480–540 s in T01–T05 and are empty in T06–T12. Were the roofs measured in separate, shorter runs? | Roofs carry about 42 % of the water; they cannot be scored in most tests | roofs scored up to 240 s in T01–T03, over the recorded part in T04–T05, not at all in T06–T12 |
| 2 | Second repeat of every test | the only way to put an uncertainty on the transient hydrographs; the paper quotes agreement below 0.004 l/s for steady T1–T3 only | band of 0.004 l/s + 1 % + pre-rain offset used for all tests |
| 3 | Weir and orifice coefficients, widths and areas given to the inlets, the grate and the manholes in Iber-SWMM, and the calibrated manhole capacity | needed for a like-for-like comparison with the reference model | engine default coefficients; lid opening calibrated on T2 |
| 4 | Measured inflow at each runoff generator in T07–T12 (the pre-rain outfall reads 2.04–2.12 l/s, not 2.00), and how it splits between SD1 and SD2 | sets the baseline of every Set 2 hydrograph | nominal 1 l/s each; half the measured pre-rain outfall each as a sensitivity |
| 5 | Exact timing of hyetograph H6 and the true valve opening and closing times of all hyetographs | peak timing is scored to 2 s | read from the procedure figure; T4 and T5 checked against the roof peaks |
| 6 | Flow columns are labelled m³/s but hold l/s | a user taking the label literally is wrong by 1000 | treated as l/s |
| 7 | Pipe roughness: 0.005 in the SWMM geometry file, 0.008 in the paper | changes travel time in the sewer | 0.008, with 0.005 as a sensitivity |
| 8 | Elevation files `ROOF_1.asc` and `ROOF_2.asc` appear swapped against the roof numbering of the paper | roof slopes differ (16 % and 26 %) | mapped by position |
| 9 | Grate (inlet 5) and manhole inflows as time series, and for T04–T12 | only three steady values exist per element; the manhole and grate pathways cannot be scored in transient tests | steady comparison in T01–T03 only |
| 10 | Zero offsets of the flow sensors (Set 1 outfall reads −0.01 to −0.03 l/s before rain) and the level of the depth gauges' zero (gauge 4 reads about 5 mm before rain) | affects volumes and absolute depths | offset added to the band; depth also scored as rise |
| 11 | The Iber-SWMM result series behind paper Figures 7–11 | would allow NSE, peak and volume comparison instead of the printed mean absolute errors only | printed labels used |
| 12 | Connection pipes from inlets to manholes: invert levels and slopes; depth of the grate's drain box | sets the travel time from inlet to outfall | 2 % fall assumed; boxes 0.38 m and 0.10 m |
