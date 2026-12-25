# vauclin-1979-recharge

**Transient water-table recharge experiment (Vauclin et al. 1979)**

Suite `analytical/groundwater`, domain: 2D groundwater.

**Status: planned.** Definition and provenance only. There is no reference data in this folder and no number here was read from the source: the comparison needs the data named below.

## Problem

The laboratory experiment of Vauclin, Khanji and Vachaud (1979): a
two-dimensional soil slab with a water table, recharged from the surface over
part of its width, with the water table and the unsaturated zone above it
both measured. It is the standard measured test of coupled unsaturated and
saturated flow, and so of the module's two zones working together, which no
analytic case here exercises.

## Engine model

The target is the engine's 2D groundwater module: an unconfined aquifer on the
2D mesh whose lateral flux is Darcy flow through the saturated thickness, with
a specific yield for storage. No deck has been written; the boundary and source features named
below must be matched to the engine's input sections when one is.

To be written from the paper: slab dimensions, soil hydraulic properties,
recharge rate and width, boundary conditions. None of these is recorded
here, because the catalogue confirmed the bibliographic record only. Whether
a depth-integrated two-zone model can represent the experiment's vertical
section is itself a question the comparison would answer.

## What is measured

Water-table position along the slab at the paper's times.

## Metric and proposed tolerance

Observed fit, reported and not gated: root-mean-square and maximum error of the water-table position at each time.

| Quantity | Proposed limit |
|---|---|
| `gate` | report |

Basis: a measured reference supports validation, with the measurement uncertainty stated; no limit is proposed before the data are in hand.

## Data needed

- **data:** not held here; the paper's figures would have to be digitised, or the data obtained from the authors
- **licence:** unverified (journal article; no open dataset is recorded in the catalogue)
- **needs:** the paper itself, to set up the model and to state the measurement uncertainty

## Sources

- Vauclin, Khanji and Vachaud (1979). Experimental and numerical study of a transient, two-dimensional unsaturated-saturated water table recharge problem. Water Resour. Res. 15(5):1089-1101. doi:10.1029/wr015i005p01089 *Role:* the experiment *Catalogue check:* opened: Crossref record.
