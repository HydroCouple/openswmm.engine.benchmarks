# slot-pressure-wave

**Pressure-wave speed and head rise in a Preissmann slot of given width**

Suite `analytical/transitions`, domain: open-channel to pressurized transitions.

**Status: reference only.** The reference table is generated from the expressions below and the generator is unit-tested. The case has not been run against any engine, and its tolerances are proposals.

## Problem

A pipe of diameter 1 m and length 2000 m is full and at rest under
1 m of head above its crown. At t = 0 a discharge of 0.2 m3/s
enters the upstream end. In a slot model the disturbance travels as a gravity
wave on the narrow free surface in the slot: its speed and the head behind it
follow from the slot width alone. The table gives both for six slot widths, so
whatever width a solver uses can be looked up.

## Reference solution

**Wave speed**

```
c = sqrt(g A1 / T_slot),   A1 = A_full + T_slot h1
```

Origin: the gravity-wave celerity of the Saint-Venant equations with the surface width set to the slot width. Standard.

**Head rise, small amplitude**

```
dH = c dV / g,   dV = Q / A1
```

Origin: the water-hammer relation for a sudden velocity change (Ghidaoui et al. 2005 review it; Tijsseling and Anderson 2007 discuss its attribution). The original by Joukowsky is known to the catalogue from a snippet only.

**Head rise and front speed, finite amplitude**

```
dh^2 = 2 Q^2 A1 / (g T_slot A2 (A1 + A2)),   A2 = A1 + T_slot dh
s = Q / (T_slot dh)
```

Origin: derived here from mass and momentum across the front in a prismatic slot. It tends to the two expressions above as Q -> 0, which the tests check.

## Parameters

| Parameter | Value |
|---|---|
| `pipe_diameter_m` | 1 |
| `pipe_length_m` | 2000 |
| `initial_head_above_crown_m` | 1 |
| `step_inflow_m3_per_s` | 0.2 |
| `arrival_station_m` | 1000 |
| `gravity_m_per_s2` | 9.81 |

## Assumptions and limits

A slot of constant width above the crown; the slot's own area is counted.
Frictionless and horizontal over the travel time. The upstream junction's own
storage (SWMM's minimum node surface area) delays the front slightly and
should be made small.

## Engine model

A chain of equal circular conduits, flat, between an upstream junction that
receives the step inflow and a downstream outfall held at
2 m (crown plus 1 m). Initial depth 2 m
at every node and zero flow. Stop before the wave returns from the outfall
(`reflection_return_s`). Wall friction changes the head by less than the
tolerance in that time and is not in the reference.

By design the columns differ, and the case is there to show it:

- `dw-legacy` and `dw` (EXTRAN surcharge) store no water above the crown, so
  the head rise appears along the whole pipe at once. They have no celerity to
  compare; report the rise time and mark the cell not applicable.
- `dw-slot`: SWMM's slot width varies with depth. The width at this surcharge
  must be read from the engine source before a row of the table is chosen;
  that value is not in the confirmed catalogue.
- `fv`, `fv-lts`: use the row for the slot width (or the wave speed) the
  solver is configured with.

`dw-legacy` is SWMM 5 dynamic wave (EXTRAN surcharge), `dw` the refactored dynamic wave with EXTRAN, `dw-slot` the same with `SURCHARGE_METHOD SLOT`, `fv` and `fv-lts` the finite-volume solver without and with local time stepping. Options are those of `translib/solvers.py`.

Solver columns to compare, as in the existing transitions suite: `fv`, `fv-lts`, `dw`, `dw-slot`, `dw-legacy`.

## What is measured

Arrival time of half the head rise at x = 1000 m and at two other stations (wave speed from their spacing), and the head rise on the plateau behind the front.

## Metric and proposed tolerance

Relative error of the wave speed and of the head rise against the finite-amplitude row for the solver's slot width.

| Quantity | Proposed limit |
|---|---|
| `speed_frac` | 0.05 |
| `rise_frac` | 0.1 |

Basis: a first proposal with no engine evidence; the finite-amplitude and small-amplitude values differ by about 1 % here, so either can be used.

## Reference dataset

`reference.csv` columns:

- `slot_width_m`: slot width
- `area_m2`: flow area ahead of the front, slot included
- `celerity_m_per_s`: small-amplitude wave speed
- `joukowsky_rise_m`: small-amplitude head rise
- `bore_rise_m`: finite-amplitude head rise
- `bore_speed_m_per_s`: finite-amplitude front speed
- `arrival_x1000_s`: front arrival at x = 1000 m
- `reflection_return_s`: time for the wave to reach the outfall and return

Regenerate with `python -c "from suites.analytical.transitions import suite; suite.gen_literature_refs()"`.

## Sources

- Cunge and Wegner (1964). Intégration numérique des équations d'écoulement de Barré de Saint-Venant par un schéma implicite de différences finies. La Houille Blanche 50(1):33-39. doi:10.1051/lhb/1964002 *Role:* origin of the slot representation of a pressurized pipe, as the catalogue records it; the paper was not read for the celerity expression *Catalogue check:* opened: Crossref record.
- Ghidaoui, Zhao, McInnis and Axworthy (2005). A Review of Water Hammer Theory and Practice. Appl. Mech. Rev. 58(1):49-76. doi:10.1115/1.1828050 *Role:* review of water-hammer theory, for the head rise on a sudden velocity change *Catalogue check:* opened: Crossref record.
- Tijsseling and Anderson (2007). Johannes von Kries and the History of Water Hammer. J. Hydraul. Eng. 133(1):1-8. doi:10.1061/(asce)0733-9429(2007)133:1(1) *Role:* history and attribution of that relation *Catalogue check:* opened: Crossref record.
- Sharior, Hodges and Vasconcelos (2023). Generalized, Dynamic, and Transient-Storage Form of the Preissmann Slot. J. Hydraul. Eng. 149(11):04023046. doi:10.1061/jhend8.hyeng-13609 *Role:* a recent treatment of the slot, for comparison of slot forms *Catalogue check:* opened: Crossref record.
- Pachaly, Vasconcelos, Allasia and Bocchi (2022). Evaluating SWMM capabilities to simulate closed pipe transients. J. Hydraul. Res. 60(1):74-81. doi:10.1080/00221686.2020.1866695 *Role:* SWMM tested on closed-pipe transients: the published comparison nearest to this case *Catalogue check:* opened: Crossref record.
