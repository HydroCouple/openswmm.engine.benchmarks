# steady-ponding-percolation-balance

**Steady flux balance of a soil-over-storage unit under constant inflow**

Suite `analytical/lid`, domain: LID.

**Status: reference only.** The reference table is generated from the expressions below and the generator is unit-tested. The case has not been run against any engine, and its tolerances are proposals.

## Problem

A bioretention-type unit (surface, soil, storage with underdrain) receives a
constant inflow long enough to reach a steady state. Continuity then fixes
every flux: the soil passes the inflow up to its saturated conductivity
(50 mm/h), the surface spills the rest, the native soil takes its
seepage rate and the underdrain the remainder, at the storage level the drain
law needs for that flow. The table gives the fluxes for eight inflow rates,
below and above the soil's capacity.

## Reference solution

**Fluxes at steady state**

```
infiltration = min(i, Ksat)
overflow     = i - infiltration
seepage      = min(infiltration, f_seep)
drain        = infiltration - seepage
level        = Hd + (drain / C)^(1/n)
```

Origin: derived here from continuity of each layer at steady state, and the long-time limit of Green-Ampt infiltration (rate tends to Ksat). No paper that checks the SWMM LID module against a steady balance was found by the catalogue.

**Soil moisture, conditional**

```
theta = porosity - ln(Ksat / infiltration) / slope
```

Origin: inverts percolation = Ksat exp(-slope (porosity - theta)). Niazi et al. (2017) describe the relation as exponential with a user conductivity slope; this exact form is an assumption of the case, to be confirmed against the engine before the column is used.

## Parameters

| Parameter | Value |
|---|---|
| `ksat_mm_per_h` | 50 |
| `seepage_mm_per_h` | 2 |
| `drain_coefficient` | 4 |
| `drain_exponent` | 0.5 |
| `drain_offset_mm` | 50 |
| `storage_thickness_mm` | 400 |
| `soil_porosity` | 0.45 |
| `conductivity_slope` | 40 |

## Assumptions and limits

Steady state, no evaporation, storage able to carry the percolation without
filling (true for every row). The fluxes do not depend on layer thicknesses,
porosities or the suction head, which only set how long the steady state
takes to reach. The soil moisture column also needs moisture above field
capacity, where the engine may cut percolation off.

## Engine model

The underdrain law assumed is q = C (h - Hd)^n, with h the water level in the
storage layer above its bottom, Hd the drain offset and q a depth rate over
the unit's area: the orifice-type equation that Niazi et al. (2017) describe
for the SWMM LID module, in the form of the SWMM user's manual. C has units
that depend on n; here lengths are millimetres and times hours. How the engine
defines h for each unit type (and whether saturated soil above the storage
layer adds to it) must be checked when the deck is written.

One LID unit occupying its whole subcatchment, with soil conductivity
50 mm/h, seepage 2 mm/h, drain coefficient 4,
exponent 0.5, offset 50 mm, storage thickness 400 mm, no
evaporation. Constant rain at each tabulated rate until the fluxes stop
changing; a berm high enough that the surface reaches a steady ponded depth
and then spills. No deck has been written.

## What is measured

Infiltration, surface overflow, seepage, drain flow and storage level once steady, at each inflow rate.

## Metric and proposed tolerance

Each flux as a fraction of the inflow; the fluxes must sum to the inflow.

| Quantity | Proposed limit |
|---|---|
| `flux_frac_of_inflow` | 0.01 |
| `balance_frac` | 0.001 |
| `storage_level_mm` | 2 |

Basis: a first proposal with no engine evidence.

## Reference dataset

`reference.csv` columns:

- `inflow_mm_per_h`: constant inflow over the unit's area
- `infiltration_mm_per_h`: surface to soil
- `overflow_mm_per_h`: surface overflow
- `seepage_mm_per_h`: storage to native soil
- `drain_mm_per_h`: underdrain flow
- `storage_level_mm`: steady water level in the storage layer
- `soil_moisture_if_exponential`: steady soil moisture under the assumed percolation law

Regenerate with `python -m suites.analytical.lid.suite --gen-refs`.

## Sources

- Niazi, M., Nietch, C., Maghrebi, M., Jackson, N., Bennett, B.R., Tryby, M. and Massoudieh, A. (2017). Storm Water Management Model: Performance Review and Gap Analysis. J. Sustain. Water Built Environ. 3(2):04017002. doi:10.1061/JSWBAY.0000817 *Role:* description of the SWMM LID module: layers, exponential percolation, constant seepage, orifice-type underdrain *Catalogue check:* opened: NCBI full text.
- Rossman, L.A. (2010). Modeling Low Impact Development Alternatives with SWMM. J. Water Management Modeling R236-11. doi:10.14796/jwmm.r236-11 *Role:* the SWMM LID representation *Catalogue check:* opened: Crossref record and OpenAlex abstract.
- Rossman, L.A. and Simon, M.A. (2022). Storm Water Management Model User's Manual Version 5.2. EPA/600/R-22/030, U.S. EPA Office of Research and Development. https://www.epa.gov/system/files/documents/2022-04/swmm-users-manual-version-5.2.pdf *Role:* LID control parameters, including the drain coefficient, exponent and offset *Catalogue check:* opened: PDF.
