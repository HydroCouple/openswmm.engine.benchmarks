# utube-manning-damping

**Rigid-column oscillation between two shafts with Manning friction (successive extremes)**

Suite `analytical/transitions`, domain: open-channel to pressurized transitions.

**Status: reference only.** The reference table is generated from the expressions below and the generator is unit-tested. The case has not been run against any engine, and its tolerances are proposals.

## Problem

The same two shafts and pipe as `utube-frictionless`, with Manning roughness
0.013. Friction proportional to Q|Q| has no closed-form trajectory in time,
but the flow as a function of the head difference does: over each swing Q^2
solves a linear equation in z. That gives the head difference at every
turning point and the peak flow of every swing exactly, so the decay of the
oscillation can be graded.

## Reference solution

**Flow during a swing that starts from rest at z_start**

```
Q^2 = [ (z + 1/m) - (z_start + 1/m) exp(m (z - z_start)) ] / k
k = n^2 L / (A^2 R^(4/3)),   m = 2 g A_e n^2 / (A R^(4/3))
```

Origin: derived here: with (L / (g A)) dQ/dt = z - k Q|Q| and dz/dt = -Q / A_e, E = Q^2 obeys dE/dz = -(2 g A A_e / L) z + m E. The tests compare it with a Runge-Kutta integration of the two equations.

**Next turning point**

```
(1 - m y) exp(m y) = (1 + m z_start) exp(-m z_start),   z_end = -y
```

Origin: the same solution at Q = 0; solved by bisection.

**Peak flow of the swing**

```
z* = z_start - ln(1 + m z_start) / m,   Q_max = sqrt(z* / k)
```

Origin: the same solution at dE/dz = 0.

## Parameters

| Parameter | Value |
|---|---|
| `pipe_diameter_m` | 1 |
| `pipe_length_m` | 400 |
| `manning_n` | 0.013 |
| `shaft_area_1_m2` | 4 |
| `shaft_area_2_m2` | 4 |
| `initial_head_difference_m` | 2 |
| `equilibrium_head_m` | 5 |
| `k_s2_per_m5` | 0.695847 |
| `m_per_m` | 0.0536133 |

## Assumptions and limits

As `utube-frictionless`, with wall friction by Manning's equation for the full
section and no other loss. The times of the turning points are not given:
they have no closed form.

## Engine model

Two storage nodes of constant plan area (4 and 4 m2, invert 0 m)
joined by one circular pipe of diameter 1 m and length 400 m laid
flat at invert 0 m, with no entrance or exit loss. Initial depths
6 m and
4 m, zero initial flow, no inflow.
The pipe stays full: the lower shaft never falls within 3 m of the crown.
SWMM 5 requires an outfall, so the deck carries an unconnected dummy one, as
the closed-basin SWASHES decks do. The suite's deck generator does not write
storage nodes yet.

`dw-legacy` is SWMM 5 dynamic wave (EXTRAN surcharge), `dw` the refactored dynamic wave with EXTRAN, `dw-slot` the same with `SURCHARGE_METHOD SLOT`, `fv` and `fv-lts` the finite-volume solver without and with local time stepping. Options are those of `translib/solvers.py`.

Solver columns to compare, as in the existing transitions suite: `fv`, `fv-lts`, `dw`, `dw-slot`, `dw-legacy`.

## What is measured

The head difference at each of the first ten turning points and the peak flow of each swing.

## Metric and proposed tolerance

Relative error of each turning-point magnitude and of each peak flow; the amplitude ratio per swing is the summary figure.

| Quantity | Proposed limit |
|---|---|
| `extreme_frac` | 0.05 |
| `peak_flow_frac` | 0.05 |

Basis: a first proposal with no engine evidence. A scheme with numerical damping shows as amplitude ratios below the reference; one that gains energy, above.

## Reference dataset

`reference.csv` columns:

- `swing`: index of the half cycle, from 0
- `z_start_m`: head difference h1 - h2 at the start of the swing
- `z_end_m`: head difference at its end (opposite sign)
- `z_at_peak_flow_m`: head difference when |Q| peaks
- `q_peak_m3_per_s`: peak flow, signed (positive from shaft 1)
- `amplitude_ratio`: |z_end| / |z_start|

Regenerate with `python -c "from suites.analytical.transitions import suite; suite.gen_literature_refs()"`.

## Sources

- Ghidaoui, Zhao, McInnis and Axworthy (2005). A Review of Water Hammer Theory and Practice. Appl. Mech. Rev. 58(1):49-76. doi:10.1115/1.1828050 *Role:* review of rigid-column and water-hammer theory; background, not the source of the formula *Catalogue check:* opened: Crossref record.
- Pachaly, Vasconcelos, Allasia and Bocchi (2022). Evaluating SWMM capabilities to simulate closed pipe transients. J. Hydraul. Res. 60(1):74-81. doi:10.1080/00221686.2020.1866695 *Role:* SWMM tested on closed-pipe transients *Catalogue check:* opened: Crossref record.
