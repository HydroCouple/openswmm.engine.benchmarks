# usgs-madison-permeable-pavement-dataset

**Permeable pavement research facility, Madison, Wisconsin: USGS data 2014-16**

Suite `analytical/lid`, domain: LID.

**Status: planned.** Definition and provenance only. There is no reference data in this folder and no number here was read from the source: the comparison needs the data named below.

## Problem

Three permeable pavement plots (porous asphalt, pervious concrete, pavers)
monitored by the U.S. Geological Survey: influent, underdrain and overflow
volumes, with water-quality constituents. It would test the permeable
pavement unit's split between underdrain flow and surface overflow.

## Engine model

The permeable pavement LID unit, one model per plot. To be set up from the dataset's own documentation: geometry, layer
thicknesses and materials are not recorded here, because the catalogue
recorded what the dataset contains, not the design values. Parameters that
were not measured must be listed as calibrated, and calibration and
validation periods kept apart.

## What is measured

Underdrain and overflow volumes per event for each surface type.

## Metric and proposed tolerance

Observed fit, reported and not gated: Nash-Sutcliffe efficiency and volume error per event and over the record, with the split between calibration and validation stated.

| Quantity | Proposed limit |
|---|---|
| `gate` | report |

Basis: a monitoring dataset supports validation, not verification; no limit is proposed before a first comparison.

## Data needed

- **dataset_doi:** 10.5066/F7RX9B09
- **licence:** unverified
- **data:** not downloaded; no file from the dataset is stored in this repository
- **needs:** download under the stated licence, a record of the version used, and the site's design values

## Sources

- [USGS dataset: Permeable Pavement Research Facility, Madison WI (2014-2016)]. U.S. Geological Survey, ScienceBase. doi:10.5066/F7RX9B09 *Role:* the dataset *Catalogue check:* opened: data.gov API and DataCite record.
- Platz, M., Simon, M. and Tryby, M. (2020). Testing of the Storm Water Management Model Low Impact Development Modules. JAWRA 56(2):283-296. doi:10.1111/1752-1688.12832 *Role:* testing of the SWMM LID modules against monitored sites *Catalogue check:* opened: NCBI abstract and Crossref record; full text not read.
