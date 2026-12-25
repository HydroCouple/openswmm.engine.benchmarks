# aureli-2015-lab

**Laboratory transient mixed flow test case (Aureli et al. 2015)**

Suite `analytical/transitions`, domain: open-channel to pressurized transitions.

**Status: planned.** Definition and provenance only. There is no reference data in this folder and no number here was read from the source: the comparison needs the data named below.

## Problem

The laboratory test case of Aureli et al. (2015), published to validate
single-equation (slot) and two-equation models of transient mixed flow. Its
title names exactly the comparison this suite makes between a slot method and
other closures.

## Engine model

To be written from the paper: geometry, initial and boundary conditions and
measuring stations. None of these is recorded here, because the catalogue
confirmed the bibliographic record only.

`dw-legacy` is SWMM 5 dynamic wave (EXTRAN surcharge), `dw` the refactored dynamic wave with EXTRAN, `dw-slot` the same with `SURCHARGE_METHOD SLOT`, `fv` and `fv-lts` the finite-volume solver without and with local time stepping. Options are those of `translib/solvers.py`.

Solver columns to compare, as in the existing transitions suite: `fv`, `fv-lts`, `dw`, `dw-slot`, `dw-legacy`.

## What is measured

Pressure or depth histories at the paper's stations.

## Metric and proposed tolerance

Observed fit, reported and not gated: root-mean-square and peak error of each history.

| Quantity | Proposed limit |
|---|---|
| `gate` | report |

Basis: a measured reference supports validation, with the measurement uncertainty stated; no limit is proposed before the data are in hand.

## Data needed

- **data:** not held here; the paper's figures would have to be digitised, or the data obtained from the authors
- **licence:** unverified (journal article; no open dataset is recorded in the catalogue)
- **needs:** the paper itself, to set up the model and to state the measurement uncertainty

## Sources

- Aureli, Dazzi, Maranzoni and Mignosa (2015). Validation of single- and two-equation models for transient mixed flows: a laboratory test case. J. Hydraul. Res. 53(4):440-451. doi:10.1080/00221686.2015.1038324 *Role:* the experiment *Catalogue check:* opened: Crossref record.
- Kerger, Archambeau, Erpicum, Dewals and Pirotton (2011). An exact Riemann solver and a Godunov scheme for simulating highly transient mixed flows. J. Comput. Appl. Math. 235(8):2030-2040. doi:10.1016/j.cam.2010.09.026 *Role:* exact Riemann solver for slot-type mixed flow *Catalogue check:* opened: Crossref record.
