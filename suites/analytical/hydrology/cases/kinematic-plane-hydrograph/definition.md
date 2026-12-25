# kinematic-plane-hydrograph

**Kinematic-wave hydrograph of a plane: rising limb, equilibrium and recession**

Suite `analytical/hydrology`, domain: hydrology.

**Status: reference only.** The reference table is generated from the expressions below and the generator is unit-tested. The case has not been run against any engine, and its tolerances are proposals.

## Problem

Rain of constant excess 50 mm/h falls on an initially dry plane
100 m long. Under the kinematic-wave approximation the outflow rises as
a power of time until the wave from the top of the plane reaches the bottom
(the time to equilibrium), stays at rainfall times length, and after the rain
stops recedes along a curve given implicitly. The case tests rain-on-mesh
overland flow: timing, peak and volume.

## Reference solution

**Time to equilibrium and rising limb**

```
q = alpha h^m,   alpha = sqrt(S) / n,   m = 5/3
t_e = (L / (alpha i^(m-1)))^(1/m)
q_L(t) = alpha (i t)^m   for t <= t_e,   q_L = i L after
```

Origin: derived here by the method of characteristics. It is the kinematic-wave solution for steady rainfall of Henderson and Wooding (1964), whose paper was not read for the form.

**Recession after rain stops at equilibrium**

```
q / i + m alpha^(1/m) q^((m-1)/m) (t - t_r) = L
```

Origin: derived here: each depth of the steady profile travels unchanged at m alpha h^(m-1). Solved for q by bisection.

## Parameters

| Parameter | Value |
|---|---|
| `length_m` | 100 |
| `slope` | 0.01 |
| `manning_n` | 0.02 |
| `rain_mm_per_h` | 50 |
| `rain_duration_s` | 900 |
| `alpha` | 5 |
| `time_to_equilibrium_s` | 529.116 |
| `equilibrium_outflow_m2_per_s` | 0.00138889 |

## Assumptions and limits

Kinematic wave: friction slope equals bed slope. Wide plane (hydraulic radius
equals depth), uniform rain, dry start, no infiltration, rain lasting longer
than the time to equilibrium.

## Engine model

A plane 100 m long (any width, walls on the long sides, free outflow at
the bottom), slope 0.01, Manning 0.02, no infiltration, rain for
900 s. The target is 2D overland flow on a mesh, or 1D kinematic
routing; SWMM's subcatchment is a nonlinear reservoir and is tested by
`nonlinear-reservoir-constant-rain` instead. A full shallow-water solver
differs from the kinematic wave near the outlet and early in the rise; the
difference shrinks as the plane gets steeper or longer. No deck has been
written.

## What is measured

Outflow per unit width at the bottom of the plane every 30 s for 30 minutes.

## Metric and proposed tolerance

Time to reach 95 % of equilibrium outflow; root-mean-square error of outflow over equilibrium outflow; runoff volume against rainfall volume.

| Quantity | Proposed limit |
|---|---|
| `outflow_rms_frac` | 0.05 |
| `time_to_95pct_frac` | 0.05 |
| `volume_frac` | 0.001 |

Basis: a first proposal with no engine evidence; a shallow-water solver is expected to differ from the kinematic reference within these limits on this slope, which a run must confirm.

## Reference dataset

`reference.csv` columns:

- `t_s`: time since rain began
- `rain_mm_per_h`: rainfall excess
- `outflow_m2_per_s`: outflow per unit width
- `outflow_over_equilibrium`: outflow divided by i L

Regenerate with `python -m suites.analytical.hydrology.suite --gen-refs`.

## Related cases

`kinwave-step-inflow-rectangular-conduit` in the manufactured suite covers kinematic routing in a conduit.

## Sources

- Henderson and Wooding (1964). Overland flow and groundwater flow from a steady rainfall of finite duration. J. Geophys. Res. 69(8):1531-1540. doi:10.1029/jz069i008p01531 *Role:* kinematic-wave overland flow under steady rainfall of finite duration *Catalogue check:* opened: Crossref record.
- Woolhiser and Liggett (1967). Unsteady, one-dimensional flow over a plane - The rising hydrograph. Water Resour. Res. 3(3):753-771. doi:10.1029/wr003i003p00753 *Role:* the rising hydrograph from the full equations, and when the kinematic wave applies *Catalogue check:* opened: Crossref record.
- Morris and Woolhiser (1980). Unsteady one-dimensional flow over a plane: Partial equilibrium and recession hydrographs. Water Resour. Res. 16(2):355-360. doi:10.1029/wr016i002p00355 *Role:* partial equilibrium and recession hydrographs *Catalogue check:* opened: Crossref record.
