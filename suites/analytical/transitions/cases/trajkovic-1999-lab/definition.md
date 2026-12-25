# trajkovic-1999-lab

**Laboratory transition from free-surface to pressurized flow in a circular pipe (Trajkovic et al. 1999)**

Suite `analytical/transitions`, domain: open-channel to pressurized transitions.

**Status: planned.** Definition and provenance only. There is no reference data in this folder and no number here was read from the source: the comparison needs the data named below.

## Problem

The laboratory experiment of Trajkovic et al. (1999) on the transition from
free-surface to pressurized flow in a circular pipe. It would be the suite's
first measured reference: the analytic cases test parts of the transition,
the experiment tests the whole.

## Engine model

To be written from the paper: pipe geometry, slope, roughness, boundary
operation and measuring stations. None of these is recorded here, because the
catalogue confirmed the bibliographic record only.

`dw-legacy` is SWMM 5 dynamic wave (EXTRAN surcharge), `dw` the refactored dynamic wave with EXTRAN, `dw-slot` the same with `SURCHARGE_METHOD SLOT`, `fv` and `fv-lts` the finite-volume solver without and with local time stepping. Options are those of `translib/solvers.py`.

Solver columns to compare, as in the existing transitions suite: `fv`, `fv-lts`, `dw`, `dw-slot`, `dw-legacy`.

## What is measured

Depth or pressure histories at the paper's stations, and the arrival of the pressurization front.

## Metric and proposed tolerance

Observed fit, reported and not gated: root-mean-square and peak error of each history, and front arrival error.

| Quantity | Proposed limit |
|---|---|
| `gate` | report |

Basis: a measured reference supports validation, with the measurement uncertainty stated; no limit is proposed before the data are in hand.

## Data needed

- **data:** not held here; the paper's figures would have to be digitised, or the data obtained from the authors
- **licence:** unverified (journal article; no open dataset is recorded in the catalogue)
- **needs:** the paper itself, to set up the model and to state the measurement uncertainty

## Sources

- Trajkovic, Ivetic, Calomino and D'Ippolito (1999). Investigation of transition from free surface to pressurized flow in a circular pipe. Water Sci. Technol. 39(9):105-112. doi:10.2166/wst.1999.0453 *Role:* the experiment *Catalogue check:* opened: Crossref record.
- Vasconcelos, Wright and Roe (2006). Improved Simulation of Flow Regime Transition in Sewers: Two-Component Pressure Approach. J. Hydraul. Eng. 132(6):553-562. doi:10.1061/(asce)0733-9429(2006)132:6(553) *Role:* a model paper on the same regime transition *Catalogue check:* opened: Crossref record.
- León, Ghidaoui, Schmidt and García (2009). Application of Godunov-type schemes to transient mixed flows. J. Hydraul. Res. 47(2):147-156. doi:10.3826/jhr.2009.3157 *Role:* Godunov-type schemes applied to transient mixed flows *Catalogue check:* opened: Crossref record.
