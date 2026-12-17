# Data inventory: Sheffield surcharging-manhole rig (brief Y2)

Checked 16 and 17 December 2026. "Measured" below means a value a file or table gives as a number.
Nothing in this inventory was read off a plot, with one exception that is marked (the manhole's
position along the flume). The two papers that refused automated access were supplied as PDFs by
the project owner on 17 December and are now read.

## Summary

| Source | What is measured | Steady / transient | Numbers available | Licence | Used in Y2 |
|---|---|---|---|---|---|
| Rubinato et al. 2017, *J. Hydrol.* 552 | Exchange discharge, one surface depth, one pipe head; 36 steady rows. Nine unsteady tests. | Both | Steady: Table 2 (already in the corpus) and the raw 20 Hz series of all 36 tests. Unsteady: raw 20 Hz series of tests T1 to T9 (Zenodo 1434156). | CC BY 4.0 (paper and data) | Steady rows re-measured. Unsteady tests replayed from the measured series. |
| Martins et al. 2017, *Urban Water J.* 14(9) | Surface depth at six gauges round the manhole, flows Q1, Q3, Q4; ten steady tests. | Steady only | Full 2 Hz series, about 300 s per test, in the supplementary spreadsheet. | CC BY 4.0 (paper and data) | Yes: the surface-depth validation. |
| Co-UDlabs UOS_001, Zenodo 10683906 (2024) | Flows Q1 to Q4, pipe pressure head each side of the manhole, one surface depth; 475 steady tests over eight lid geometries. | Steady only | Time averages (one spreadsheet) and raw series (16 workbooks). | CC BY 4.0 | The 58 no-grate tests. The 417 grate tests are not modelled. |
| Addison-Atkinson et al. 2023, *J. Hydrol.* 620, 129511 | Flows and six surface depths for 18 steady tests on two street layouts (Table 1); surface velocity fields by particle imaging. | Steady only | Table 1 time averages. Velocities: figures only; "data will be made available on request". | CC BY 4.0 (paper) | No: the surface carries street blocks whose layout is given only on a drawing. Read for rig facts. |

**Measured transients exist and are public**: the nine unsteady tests of Rubinato et al. (2017),
in Zenodo record 1434156 (section 3). The earlier version of this inventory said none could be
found; that was wrong, the record is not linked from the paper text that could be read then.

**No usable velocity measurements for a surcharging manhole.** The rig's Zenodo collection
(`zenodo.org/communities/floodinteract`, eight records, all CC BY 4.0) has surface velocity data
only for a closed manhole on the parking layout (record 4596731) and for flow draining into
grates (record 2605134). The 2023 paper measured velocities round a surcharging manhole but
gives them as figures and "on request". Velocity is therefore not scored.

## 1. Martins et al. (2017)

- Citation: Martins, R., Kesserwani, G., Rubinato, M., Lee, S., Leandro, J., Djordjević, S.,
  Shucksmith, J. D. (2017). Validation of 2D shock capturing flood models around a surcharging
  manhole. *Urban Water Journal* 14(9), 892-899. doi:10.1080/1573062X.2017.1279193.
- Paper: version of record, open access, CC BY 4.0 (stated on the article and on the White Rose
  record 110320). SHA-256 of the PDF read: `4d27bac1...5424a9bc7` (full value in
  `corpus/martins-2017/_tools/fetch_data.py` is for the data file, not the PDF).
- Data: `nurw_a_1279193_sm9406.xlsx`, figshare 10.6084/m9.figshare.4738003.v1, CC BY 4.0,
  430 360 bytes, MD5 `eb139cace7513b2071f9a4cc31ce00c3`. The link printed in the paper
  (a sheffield.ac.uk address) is dead (404); the figshare copy is the publisher's supplementary file.

What the spreadsheet holds:

- One note sheet: the values are "raw post calibration values", not filtered or processed.
- Ten sheets, `Test 1` to `Test 10`. Columns: `Time [s]`, `Q1 [l/s]`, `Q3 [l/s]`, `Q4 [l/s]`,
  `P0 [mm]` to `P5 [mm]`. Sampling every 0.5 s; 586 to 637 rows per test (292 to 318 s).
- No exchange column: the paper defines Qe = Q3 - Q4 and Q2 = Qe + Q1. No model results.

What the paper adds (measured or stated):

| Item | Value | Where |
|---|---|---|
| Floodplain | 8.2 m long, 4 m wide, slope 0.001, side walls 0.1 m | "Physical model" |
| Manhole | 0.240 m diameter, no lid | "Physical model" |
| Sewer pipe | 75 mm inner diameter, horizontal | "Physical model" |
| Surface inflow Q1 | about 5.69 l/s in every test | "Experimental tests" |
| Surcharge Qe | 0.37 to 0.91 of Q1 (2.11 to 5.20 l/s from the data) | "Experimental tests" |
| Flow meters | electromagnetic; error "within 2.5 %" against volumetric checks | "Physical model" |
| Depth transducers | GEMS series 5000; mean calibration deviation ±0.109 mm | "Physical model" |
| Averaging | 300 s per test after the flow settled | "Experimental tests" |
| Gauge positions from the manhole centre | P2 0.210 m upstream, P3 0.210 m downstream; P0 0.195 m and P1 0.395 m to one side; P4 0.195 m and P5 0.395 m to the other | text and Figure 4 |
| Which side P0 and P1 are on | the side of the lateral inlet pipe, where the "skewed" inflow is highest | discussion of P1 |
| Manning n | 0.011, the mean of two handbook ranges for the bed material. **Not measured.** | "Boundary and initial conditions" |
| Downstream | uniform flow imposed in their models; the rig's outlet is unrestricted | same |
| Their models | Roe (triangles, 11 186 cells) and HLLC (quadrilaterals, 11 416 cells), cells from 0.2 m down to 0.0125 m; Qe added as a source over the manhole area | "Numerical models" |
| Their errors | relative L2 per gauge 0.014 to 0.518; mean absolute difference 0.8 to 1.3 mm | Table 1 |

Gaps and ambiguities:

1. **The manhole's position along the flume is not given as a number.** The existing Rubinato
   decks assume the flume centre. Figure 1 of this paper (a perspective drawing) shows it near
   the inlet end. Read off that drawing with a perspective correction it is about 1.5 m below
   the inlet weir, and I would not trust that to better than ±0.4 m. A second drawing (Figure 1
   of the 2023 paper, of the later street layout, with some dimensions in mm) puts it roughly
   1.8 m below the inlet, read the same way and no more trustworthy. Rubinato et al. (2017)
   Figure 1 also draws it near the inlet. All three agree it is not at the centre (4.1 m).
   This is the only digitized value in Y2 (`digitized: true`, Martins Figure 1, ±0.4 m); the
   baseline uses 1.5 m and 1.0, 2.0 and 4.1 m are run as sensitivities.
2. The text gives gauge coordinates as [streamwise, lateral] pairs while Figure 4's axes are
   drawn the other way round. The distances and the upstream/downstream sense are unambiguous;
   the labels are not.
3. The datum of the P columns is not stated in the file. The paper compares them directly with
   model depths, so they are taken as depth above the local bed.
4. The spread of each gauge (standard deviation about 0.8 to 1.2 mm at 2 Hz) is ten times the
   stated calibration deviation. The paper uses the quartiles of the series as its error band;
   Y2 does the same and also reports the calibration figure.
5. Flume length: this paper, the Co-UDlabs report and the 2023 paper say 8.2 m; Rubinato et al.
   (2017) say "4 (m) wide and 8 (m) long", which the corpus file `rig_geometry.yaml` follows.
   Probably rounding. Y2's Martins decks use 8.2 m; the Rubinato decks are left at 8.0 m.
6. Manning n: 0.011 here (a handbook average). Rubinato et al. (2017) say 0.009 was "quantified"
   from "experimental stage/discharge measurements" on the flume, so **0.009 is the measured
   value** (no uncertainty given) and the 2023 paper uses it too. The Y2 baseline was fixed at
   0.011 before this was read. Since amendment 4 of the scoring rules (made after results
   were seen) 0.009 is the baseline; all ten tests are run at all three meshes with each
   value and the report gives both.
7. A possible datum offset. In the Rubinato raw data the surface transducer reads 3.7 mm more
   than the depth printed in that paper's Table 2 (section 3). Whether the Martins gauge values
   carry the same offset is unknown; they are published as depths and used as published.

Reduced reference: `corpus/martins-2017/martins-2017-flume-t01/reference/steady_tests.csv`
(per test: mean and standard deviation of Q1, Q3, Q4, Qe; mean, standard deviation and
quartiles of each gauge). Built by `corpus/martins-2017/_tools/reduce_reference.py`; nothing
is dropped.

## 2. Co-UDlabs UOS_001 (Zenodo 10683906)

- Citation: Brazier, K., Shucksmith, J., Nichols, A. (2024). CoUDlabs_WP8_T811_UOS_001.
  Investigating geometrical effects on hydraulic energy losses during sewer to surface flow
  interactions during urban floods. Zenodo. doi:10.5281/zenodo.10683906.
- Licence: CC BY 4.0 (record metadata and the data report).
- Files: `CoUDlabs_WP8_T811_UOS_001_Data_Report.pdf` (898 975 bytes, MD5 `542dab95...`),
  `combination.xlsx` (69 608 bytes, MD5 `9204d83b...`), `raw_data.zip` (5 708 942 bytes,
  MD5 `f3ebc942...`). Full checksums are in `corpus/coudlabs-uos-001/_tools/fetch_data.py`.

What it holds:

- Same rig (1:6 scale; floodplain 4 m by 8.2 m, slope 1/1000; shaft 0.478 m high, 0.24 m
  inside diameter; 75 mm pipes). Surface outlet: free outfall.
- Eight lid geometries: no grate (NG), a small-diameter opening (SD) and six grates (G1 to G6),
  with the open area and edge length of each (report Table 1).
- All tests steady, each recorded for about 180 s. Every test is net sewer-to-surface.
- `combination.xlsx`: 16 sheets (geometry by with/without surface inflow), 475 tests with
  values: time-averaged Q3, Q4, Q1, Q2 (l/s), surface depth and pipe pressure head upstream
  and downstream of the manhole (mm).
- `raw_data.zip`: 16 workbooks, one sheet per test, samples about every 1.1 s (irregular).
- Sensors: pipe pressure 350 mm from the manhole centre; surface pressure (P07) 460 mm from it.

Gaps and ambiguities:

1. **The datum of the pipe pressure heads is not stated.** Read as heights above the pipe
   invert (the Rubinato 2017 convention) they sit about 37 mm higher than Rubinato's Table 2
   heads at the same exchange discharge. That is one pipe radius (37.5 mm), which suggests a
   different datum, but nothing in the report confirms it. Y2 therefore reports every
   comparison twice: heads as given, and heads lowered by 37.5 mm, the second labelled a
   hypothesis.
2. In the no-surface-flow sheets the surface inflow and surface depth read 0.1 in every row:
   placeholders, not measurements. They are left empty in the reduced table.
3. The report says the surface-flow tests used Q1 of 10 l/s and 5 l/s. The no-grate
   surface-flow data have Q1 of 2.18 l/s in all 12 tests.
4. Surface depth is negative in 16 grate tests (sensor zero or sign unclear). None is a
   no-grate test.
5. 16 tests are listed with no values, and one sheet (`G2_12_SF`) has two stray unlabelled columns.
6. No uncertainty is stated in this dataset. Y2 uses the 2.5 % flow-meter figure from Martins
   et al. (same rig) to estimate the uncertainty of Qe = Q3 - Q4; because Q3 is about 10 l/s,
   that comes to ±0.27 to ±0.36 l/s, which is large beside the smallest exchanges (0.16 l/s).
   This is an estimate from another paper's statement, not a property of this dataset.
7. The six grates and the small opening have no counterpart with documented coefficients in
   the engine (its presets are for the lidless manhole). They are not modelled.

Reduced reference: `corpus/coudlabs-uos-001/coudlabs-uos-001-ng-nsf-14/reference/all_tests.csv`
and `no_grate_tests.csv`, built by `corpus/coudlabs-uos-001/_tools/reduce_reference.py`.

## 3. Rubinato et al. (2017)

Tables 1 to 3 were already in the corpus (`corpus/rubinato-2017/`, CC BY 4.0). New in Y2:

- Paper read (PDF supplied by the project owner; open access, CC BY 4.0;
  SHA-256 `d349ac05...a5ca23cd`).
- **Raw data: Zenodo record 1434156**, "Experimental datasets", CC BY 4.0, five workbooks
  (checksums in `corpus/rubinato-2017/_tools/fetch_measured.py`). A note sheet in each says the
  values are raw post-calibration values, unfiltered.
  - Steady: `Weir S1` (15 tests), `Sub S2` (5), `Orifice S3` (8), `Orifice S4` (8). Columns:
    time, Q1, Q3 (absent in S1), Q4 in l/s, `PM UP` (sewer pressure head) and `P7 = Hs`
    (surface depth; absent in S4) in mm. 20 Hz, about 180 to 270 s each.
  - Unsteady: tests 1 to 9, same columns, 20 Hz, 370 to 467 s. Q1 is steady at 8.1 to 8.3 l/s;
    Q3 rises from 1.7 l/s to a peak of 5.4, 7.9 or 10.3 l/s and returns; the sewer head runs
    from about 0.23 m to 0.50-0.58 m (the manhole rim is at 0.478 m).

What the paper states: flume 8 m by 4 m, slope 1/1000; bed 0.478 m above the pipe invert;
surface transducer 460 mm upstream of the manhole centre and sewer transducer 350 mm from it
(their Figure 2); calibration error ±0.109 mm (surface, 0-100 mm range) and ±0.72 mm (sewer,
0-600 mm); Manning n 0.009 from stage/discharge measurements; Qe = Q3 - Q4.

Checks made on the raw data (`steady_measured_means.csv`):

1. Mean Q3 - Q4 (or -Q4 in S1) reproduces Table 2's exchange in all 36 rows to the table's
   two decimals.
2. Mean sewer head reproduces Table 2's h_p to the millimetre in S2 to S4. Table 2 has no h_p
   for S1; the raw files do (46 to 75 mm).
3. The inflows the corpus decks reconstruct from Table 2 (Q1 from the Froude number, Q3 from
   the surcharge percentage) agree with the measured means within 1.3 %.
4. **The mean of the surface transducer is 3.7 mm larger than Table 2's h_s in every one of the
   28 rows that have one** (3.68 to 3.75 mm). The paper does not mention a correction. Possible
   readings: a sensor zero offset removed for the table, or the table's depth refers to another
   point. Not resolved; on the list in `DATA_REQUEST.md`.

Gaps and ambiguities:

1. The authors themselves say the instantaneous exchange in the unsteady tests "was not
   feasible" to quantify "due to the unsteady variation of mass", and that the measured balance
   gives "an illustrative indication". Q3 - Q4 during a transient includes water going into or
   out of storage (chiefly the manhole shaft while the head is below the rim). It is the only
   measured quantity there is, and is used with that caveat.
2. No uncertainty is stated for the transient series.
3. The sewer head transducer is 350 mm from the manhole centre in the pipe; the decks impose
   it as the outfall stage behind a short stub, as the steady decks do.

Reduced reference: `corpus/rubinato-2017/rubinato-2017-flume-unsteady-measured/reference/`
(`steady_measured_means.csv`; `unsteady_T1.csv` to `unsteady_T9.csv`, 1 s block means), built by
`corpus/rubinato-2017/_tools/reduce_measured.py`.

## 4. Addison-Atkinson et al. (2023)

- Citation: Addison-Atkinson, W., Chen, A. S., Rubinato, M., Memon, F. A., Shucksmith, J. D.
  (2023). Quantifying flood model accuracy under varying surface complexities. *Journal of
  Hydrology* 620, 129511. Open access, CC BY 4.0. PDF supplied by the project owner
  (SHA-256 `33799900...a7485ecb`).
- Same rig, later arrangement: the floodplain carries blocks that leave a street 1.18 m wide,
  with or without parking bays. 18 steady tests: lid on, lid off draining, lid off surcharging,
  three flows each, on both layouts.
- Numbers given: Table 1, time averages (3 minutes) of Q1 to Q4 and of six depths P0 to P5.
  Velocity fields from surface particle imaging are shown as figures. Data statement: "Data
  will be made available on request".
- Not modelled in Y2: the block layout is known only from a perspective drawing with a few
  dimensions, and building it from that would mean guessing geometry. A candidate for later,
  with the layout confirmed by the authors.
- Rig facts taken from it: 8.2 m by 4 m; Manning 0.009 assigned "like the water facility";
  gauge spacing round the manhole (its Figure 3) consistent with Martins et al.

## 5. Other records in the rig's Zenodo collection

Listed from the collection page on 17 December 2026; all CC BY 4.0. Only 1434156 was downloaded.

| Record | Content | Use for Y2 |
|---|---|---|
| 1434120 | Martins et al. (2017) data and paper | Same series as the figshare file used here (not byte-identical; not compared cell by cell) |
| 1434156 | Rubinato et al. (2017) data and paper | Used (section 3) |
| 1434158 | Energy losses at a surcharging manhole (2018) | Pipe-side losses; not used |
| 1464864 | Surface-to-sewer exchange through circular inlets (2018) | Paper only, grates, draining; not used |
| 1465524 | Stereo particle imaging inside the manhole (2018) | Inside the shaft; not used |
| 2605134 | Velocity fields near inlet grates (2018) | Draining into grates; not a surcharging manhole |
| 4021873 | CFD of pollutant transport (2020) | Not hydraulics measurements |
| 4596731 | Surface particle imaging, parking layout, closed manhole (2021) | No exchange; not used |

## What could be scored, and against what

| Quantity | Reference | Uncertainty used | Status |
|---|---|---|---|
| Surface depth at six gauges, ten tests | Martins series, time mean | quartiles of the 2 Hz series (the paper's band); calibration ±0.109 mm | scored |
| Exchange discharge, 36 steady rows | Rubinato Table 2 (confirmed against the raw series) | the table's own ξ_f | scored (re-measurement) |
| Exchange discharge, 58 no-grate tests | Co-UDlabs averages | estimated from 2.5 % meter error; datum caveat | scored, both datum readings |
| Surface depth, Rubinato S1 to S3 rows | Table 2 h_s and the raw transducer mean (3.7 mm apart) | calibration ±0.109 mm; the two references disagree by far more | scored against both (band: raw series SD plus calibration); settled only if both agree |
| Transient exchange: peak, timing, volumes, nine tests | Rubinato raw series, Q3 - Q4 | none stated; 2.5 % meter figure quoted as a guide; storage caveat | reported, no pass band |
| Velocity | none public for a surcharging manhole | | not possible |
