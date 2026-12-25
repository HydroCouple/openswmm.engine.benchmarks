# storage-event-layer-balance

**Fill-and-drain event of a storage layer with seepage and underdrain: level and mass balance**

Suite `analytical/lid`, domain: LID.

**Status: reference only.** The reference table is generated from the expressions below and the generator is unit-tested. The case has not been run against any engine, and its tolerances are proposals.

## Problem

An empty storage layer receives 30 mm/h for 3 hours and then
nothing. It seeps to the native soil at 2 mm/h whenever it holds water
and drains through an orifice-type underdrain once the level passes the drain
offset. Each of the four phases (filling below the drain, filling above it,
draining above it, seeping out below it) has a closed form, so the level and
the running totals of inflow, seepage, drain flow and storage are known
throughout. The case tests the layer's mass balance over a whole event,
including the two changes of regime at the drain offset.

## Reference solution

**Level, with u = sqrt(h - Hd) and a = i - f**

```
filling, h < Hd:   phi dh/dt = a
filling, h > Hd:   t - t1 = (2 phi / C) [-u - (a / C) ln(1 - C u / a)]
draining, h > Hd:  t - t_r = (2 phi / C) [(u_r - u) - (f / C) ln((f + C u_r) / (f + C u))]
draining, h < Hd:  phi dh/dt = -f
```

Origin: derived here by separating variables in the layer balance phi dh/dt = inflow - f - C sqrt(h - Hd); the implicit forms are inverted by bisection. The tests compare the level and the drained volume with a Runge-Kutta integration.

**Mass balance**

```
cum_inflow = cum_seepage + cum_drain + stored
```

Origin: continuity; the drained volume in the table is obtained from it and checked independently in the tests.

## Parameters

| Parameter | Value |
|---|---|
| `inflow_mm_per_h` | 30 |
| `inflow_duration_h` | 3 |
| `seepage_mm_per_h` | 2 |
| `drain_coefficient` | 4 |
| `drain_exponent` | 0.5 |
| `drain_offset_mm` | 50 |
| `void_fraction` | 0.4 |
| `time_level_reaches_drain_h` | 0.714286 |
| `time_level_returns_to_drain_h` | 4.02795 |
| `time_empty_h` | 14.0279 |

## Assumptions and limits

Constant seepage while the layer holds water, no evaporation, inflow reaching storage without delay.

## Engine model

The underdrain law assumed is q = C (h - Hd)^n, with h the water level in the
storage layer above its bottom, Hd the drain offset and q a depth rate over
the unit's area: the orifice-type equation that Niazi et al. (2017) describe
for the SWMM LID module, in the form of the SWMM user's manual. C has units
that depend on n; here lengths are millimetres and times hours. How the engine
defines h for each unit type (and whether saturated soil above the storage
layer adds to it) must be checked when the deck is written.

An infiltration-trench-type unit whose surface passes inflow straight to
storage: void fraction 0.4, seepage 2 mm/h, drain coefficient
4, exponent 0.5, offset 50 mm, thick enough not to fill (the
level peaks near 92 mm). Recent SWMM builds satisfy
native-soil seepage before underdrain flow, which is what the balance here
does. No deck has been written.

## What is measured

Storage level, drain flow and the cumulative inflow, seepage and drain volumes every 15 minutes until the layer is empty.

## Metric and proposed tolerance

Maximum level error; relative error of the total drained and seeped volumes; closure of the balance at every report time.

| Quantity | Proposed limit |
|---|---|
| `level_mm` | 3 |
| `total_volume_frac` | 0.02 |
| `balance_frac` | 0.001 |

Basis: a first proposal with no engine evidence.

## Reference dataset

`reference.csv` columns:

- `t_h`: time
- `level_mm`: storage level
- `drain_mm_per_h`: underdrain flow
- `cum_inflow_mm`: cumulative inflow
- `cum_seepage_mm`: cumulative seepage to native soil
- `cum_drain_mm`: cumulative underdrain flow
- `stored_mm`: water held in the layer (void fraction times level)

Regenerate with `python -m suites.analytical.lid.suite --gen-refs`.

## Sources

- Niazi, M., Nietch, C., Maghrebi, M., Jackson, N., Bennett, B.R., Tryby, M. and Massoudieh, A. (2017). Storm Water Management Model: Performance Review and Gap Analysis. J. Sustain. Water Built Environ. 3(2):04017002. doi:10.1061/JSWBAY.0000817 *Role:* description of the SWMM LID module: layers, exponential percolation, constant seepage, orifice-type underdrain *Catalogue check:* opened: NCBI full text.
- Rossman, L.A. and Simon, M.A. (2022). Storm Water Management Model User's Manual Version 5.2. EPA/600/R-22/030, U.S. EPA Office of Research and Development. https://www.epa.gov/system/files/documents/2022-04/swmm-users-manual-version-5.2.pdf *Role:* LID control parameters, including the drain coefficient, exponent and offset *Catalogue check:* opened: PDF.
- Rossman, L.A. (2010). Modeling Low Impact Development Alternatives with SWMM. J. Water Management Modeling R236-11. doi:10.14796/jwmm.r236-11 *Role:* the SWMM LID representation *Catalogue check:* opened: Crossref record and OpenAlex abstract.
