# stream-temperature-dataset

**Stream or channel temperature against an open monitoring dataset (none selected yet)**

Suite `analytical/heat`, domain: heat transport.

**Status: planned.** Definition and provenance only. There is no reference data in this folder and no number here was read from the source: the comparison needs the data named below.

## Problem

A measured record of water temperature along a stream, channel or sewer
reach, with the meteorology and flow needed to drive the heat model, would
test the surface energy balance, the bed zone and transport together under
real, varying weather, which no analytic case here does.

**No open dataset has been selected.** A search on 22 December 2026 found two
candidates; neither was downloaded, and nothing in this folder was read from
one.

1. The Urban Water Observatory dataset of Fehraltorf, Switzerland (Blumensaat
   et al., 2026). As its abstract describes it (the article was not read in
   full): 40 temperature sensors in wastewater and in the sewer
   atmosphere, with rainfall, other meteorology, flow and level, at 1 to 5
   minutes over 2019 to 2021, and a SWMM model of the network in the same
   package. It is the closer fit, because it is a drainage network with a
   model. It records wastewater in sewers, so the surface energy balance
   would be exercised only through the in-sewer air; whether shortwave
   radiation and humidity are among its meteorological variables was not
   checked.
2. Data releases of the U.S. Geological Survey for streams in the developed
   Piedmont of Maryland, Virginia and Washington, DC: stage, water temperature
   and air temperature at 15 minutes. These are streams, not drainage
   networks; no discharge, humidity, wind or radiation was seen in the
   description, and the record was not confirmed.

No open dataset made for the heating of stormwater runoff was found.

## Engine model

The target is the engine's heat transport (`HEAT_TRANSPORT`, the reserved
species `__TEMPERATURE__`) with the flux modules of the OpenSWMM Engine Water
Quality Reference Manual, Chapter 9. Every equation here was taken from that
manual, and the section is named with each formula. The manual lags the code
in places, so the engine's source must be checked against these equations
when the deck is written. No deck has been written.

To be set up from the dataset's own documentation once one is chosen: reach
geometry, flow, shading, bed properties and the meteorological record.
Parameters that were not measured must be listed as calibrated, and
calibration and validation periods kept apart.

Solver columns to compare, the engine's `QUALITY_SOLVER` options, all of which carry temperature (engine manual, section 9.4): `LEGACY`, `EULERIAN_ARD`, `LAGRANGIAN`.

## What is measured

Water temperature at the monitored stations through the record: daily mean, daily range and timing of the daily maximum.

## Metric and proposed tolerance

Observed fit, reported and not gated: root-mean-square error and bias of temperature, and the error of the daily range and of the time of the daily maximum, with the split between calibration and validation stated.

| Quantity | Proposed limit |
|---|---|
| `gate` | report |

Basis: a monitoring dataset supports validation, not verification; no limit is proposed before a dataset is chosen and a first comparison made.

## Data needed

- **dataset:** none selected yet; two candidates are named in the problem statement (the Fehraltorf Urban Water Observatory dataset and U.S. Geological Survey stream-temperature releases)
- **dataset_doi:** none: no dataset has been selected
- **licence:** not applicable until a dataset is selected
- **data:** none; no file from any dataset is stored in this repository
- **needs:** an open dataset with water temperature at two or more stations, flow, air temperature, humidity, wind and shortwave radiation, under a licence that allows redistribution of derived comparisons

## Sources

- Blumensaat, Bloem, Ebi, Disch, Förster, Maurer, Rodriguez and Rieckermann (2026). The UWO dataset - long-term observations from a full-scale field laboratory to better understand urban hydrology at small spatio-temporal scales. Earth Syst. Sci. Data 18(7):5187-5208. doi:10.5194/essd-18-5187-2026 *Role:* candidate dataset 1: its description; not yet selected, no data read *Catalogue check:* opened: web page and Crossref record.
- [The UWO dataset of Blumensaat et al. (2026), main record]. Eawag ERIC. doi:10.25678/000C5K *Role:* candidate dataset 1: the data record; not downloaded *Catalogue check:* opened: web page.
- Martin, J.L., McCutcheon, S.C. and Schottman, R.W. (2018). Hydrodynamics and Transport for Water Quality Modeling. CRC Press. doi:10.1201/9780203751510 *Role:* the engine manual's source for the surface heat-exchange formulation the comparison would exercise; not a data source *Catalogue check:* opened: Crossref record.
- Bencala, K.E. and Walters, R.A. (1983). Simulation of solute transport in a mountain pool-and-riffle stream: A transient storage model. Water Resour. Res. 19(3):718-724. doi:10.1029/wr019i003p00718 *Role:* lineage of the bed zone the comparison would exercise; not a data source *Catalogue check:* opened: Crossref record.
