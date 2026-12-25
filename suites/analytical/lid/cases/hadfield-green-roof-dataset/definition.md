# hadfield-green-roof-dataset

**Green roof test beds, Sheffield: the Hadfield 5-year dataset**

Suite `analytical/lid`, domain: LID.

**Status: planned.** Definition and provenance only. There is no reference data in this folder and no number here was read from the source: the comparison needs the data named below.

## Problem

Nine green roof test-bed configurations monitored for five years at the
University of Sheffield: rainfall and runoff at one minute, soil moisture at
three depths for four beds, hourly climate, and a file flagging valid events.
It would test the green roof unit on retention over long periods and
detention within events.

## Engine model

The green roof LID unit, one model per test bed. To be set up from the dataset's own documentation: geometry, layer
thicknesses and materials are not recorded here, because the catalogue
recorded what the dataset contains, not the design values. Parameters that
were not measured must be listed as calibrated, and calibration and
validation periods kept apart.

## What is measured

Runoff from a bed, per flagged event and over the record: event retention, peak and timing, and the annual retention; soil moisture where measured.

## Metric and proposed tolerance

Observed fit, reported and not gated: Nash-Sutcliffe efficiency and volume error per event and over the record, with the split between calibration and validation stated.

| Quantity | Proposed limit |
|---|---|
| `gate` | report |

Basis: a monitoring dataset supports validation, not verification; no limit is proposed before a first comparison.

## Data needed

- **dataset_doi:** 10.15131/shef.data.11876736
- **licence:** CC BY 4.0 (per DataCite)
- **data:** not downloaded; no file from the dataset is stored in this repository
- **needs:** download under the stated licence, a record of the version used, and the site's design values

## Sources

- De-Ville, Stovin, Berretta, Werdin and Poë (2020). Hadfield Green Roof 5-year Dataset. University of Sheffield. doi:10.15131/shef.data.11876736 *Role:* the dataset *Catalogue check:* opened: DataCite record.
- Peng, Z. and Stovin, V. (2017). Independent Validation of the SWMM Green Roof Module. J. Hydrologic Eng. 22(9). doi:10.1061/(ASCE)HE.1943-5584.0001558 *Role:* independent validation of the SWMM green roof module on a Sheffield test bed *Catalogue check:* opened: White Rose repository page.
- Broekhuizen, I. and et al. (2021). Performance comparison of green roof hydrological models for full-scale field sites. J. Hydrol. X. doi:10.1016/j.hydroa.2021.100093 *Role:* green roof model comparison on full-scale field sites *Catalogue check:* opened: OpenAlex abstract.
