# breuil-rain-gardens-dataset

**Breuil rain gardens, Paris: two lined cells, June 2024 to June 2025**

Suite `analytical/lid`, domain: LID.

**Status: planned.** Definition and provenance only. There is no reference data in this folder and no number here was read from the source: the comparison needs the data named below.

## Problem

Two lined 25 m2 rain-garden cells, each fed by a 75 m2 roof: rainfall,
inflow, drainage, soil water content and gravel storage at two minutes for a
year. Lined cells have no seepage, so the drainage hydrograph tests soil
percolation and the underdrain with one unknown fewer.

## Engine model

The bioretention cell LID unit with zero seepage, one model per cell. To be set up from the dataset's own documentation: geometry, layer
thicknesses and materials are not recorded here, because the catalogue
recorded what the dataset contains, not the design values. Parameters that
were not measured must be listed as calibrated, and calibration and
validation periods kept apart.

## What is measured

Drainage flow, soil water content and gravel storage level through events, and event volumes.

## Metric and proposed tolerance

Observed fit, reported and not gated: Nash-Sutcliffe efficiency and volume error per event and over the record, with the split between calibration and validation stated.

| Quantity | Proposed limit |
|---|---|
| `gate` | report |

Basis: a monitoring dataset supports validation, not verification; no limit is proposed before a first comparison.

## Data needed

- **dataset_doi:** 10.5281/zenodo.17207332
- **licence:** CC BY 4.0
- **data:** not downloaded; no file from the dataset is stored in this repository
- **needs:** download under the stated licence, a record of the version used, and the site's design values

## Sources

- Berthier, Chin and Doizelet (2025). [Dataset: Breuil rain gardens, Paris]. Zenodo. doi:10.5281/zenodo.17207332 *Role:* the dataset *Catalogue check:* opened: DataCite record.
