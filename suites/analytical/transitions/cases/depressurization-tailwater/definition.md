# depressurization-tailwater

**Depressurization front under a slowly falling tailwater (quasi-steady position)**

Suite `analytical/transitions`, domain: open-channel to pressurized transitions.

**Status: reference only.** The reference table is generated from the expressions below and the generator is unit-tested. The case has not been run against any engine, and its tolerances are proposals.

## Problem

A pipe on a slope of 0.002 carries a steady 0.6 m3/s, less than its
full-flow capacity, into a tailwater that starts high enough to keep the whole
pipe full and falls at 0.1 m per hour. While the tailwater is high the pipe is full; as it
falls, the point where the grade line meets the crown moves down the pipe and
the reach above it returns to open-channel flow. For steady flow that point is
exact, and the tailwater falls slowly enough for the flow to stay close to
steady. This is the pressurized-to-free-surface direction, which the existing
cases grade only through the `surcharge-cycle` recession.

## Reference solution

**Pressurized length above the outfall**

```
l_p(t) = (stage(t) - z_crown,dn) / (S0 - Sf),   0 <= l_p <= L
Sf = (n Q / (A_full R_full^(2/3)))^2,   x_front = L - l_p
```

Origin: derived here: in the full reach the grade line rises upstream at Sf and the crown at S0.

**How far from steady**

```
eps = (A_full - A_normal) (-d stage/dt) / ((S0 - Sf) Q)
```

Origin: derived here: the front moves at (-d stage/dt) / (S0 - Sf) and the pipe behind it releases at most the difference between the full and normal-depth areas.

## Parameters

| Parameter | Value |
|---|---|
| `diameter_m` | 1 |
| `length_m` | 600 |
| `manning_n` | 0.013 |
| `bed_slope` | 0.002 |
| `discharge_m3_per_s` | 0.6 |
| `initial_stage_m` | 1.9 |
| `stage_fall_m_per_h` | 0.1 |
| `friction_slope_full` | 0.000626262 |
| `normal_depth_m` | 0.534833 |
| `froude_number_at_normal_depth` | 0.685 |
| `front_speed_m_per_s` | 0.0202206 |
| `quasi_steady_parameter` | 0.0121 |

## Assumptions and limits

The reference is the steady solution evaluated at each instant. The water
released as the pipe empties raises the discharge at the outfall by at most
the fraction `quasi_steady_parameter` (0.012), which changes the
friction slope by about twice that and the front position by about
1.1 % of the pressurized length.
Halving the fall rate halves the effect, which is how to confirm it in a run.
The velocity head is constant in the full reach and lost at the outfall.

The flow at normal depth is subcritical (Froude number 0.68), so the
free-surface reach joins the full reach through a backwater curve and the
junction is where the grade line meets the crown. On a steep slope a hydraulic
jump would stand above the full reach and this reference would not apply.

## Engine model

A chain of equal circular conduits (diameter 1 m, Manning 0.013,
length 600 m, downstream invert 0 m), constant inflow at the top, and an
outfall whose stage follows a time series from 1.9 m. Start from the
steady state for the initial stage. The suite's deck generator writes fixed
outfall stages only.

`dw-legacy` is SWMM 5 dynamic wave (EXTRAN surcharge), `dw` the refactored dynamic wave with EXTRAN, `dw-slot` the same with `SURCHARGE_METHOD SLOT`, `fv` and `fv-lts` the finite-volume solver without and with local time stepping. Options are those of `translib/solvers.py`.

Solver columns to compare, as in the existing transitions suite: `fv`, `fv-lts`, `dw`, `dw-slot`, `dw-legacy`.

## What is measured

Chainage where the head equals the crown, at each report time while the front is inside the pipe, and the time each of three stations depressurizes.

## Metric and proposed tolerance

Absolute error of the front chainage as a fraction of the pipe length; continuity error reported.

| Quantity | Proposed limit |
|---|---|
| `front_position_frac_of_length` | 0.05 |
| `mass_pct` | 0.5 |

Basis: a first proposal with no engine evidence; the reference's own quasi-steady error is well inside it (see the assumptions).

## Reference dataset

`reference.csv` columns:

- `t_s`: time
- `outfall_stage_m`: tailwater level
- `pressurized_length_m`: length running full, from the outfall
- `x_front_m`: chainage of the depressurization front from the upstream end

Regenerate with `python -c "from suites.analytical.transitions import suite; suite.gen_literature_refs()"`.

## Related cases

`surcharge-cycle` (existing, engine-run) grades the full grade line at the peak, not the relief.

## Sources

- Rossman (2017). Storm Water Management Model Reference Manual Volume II - Hydraulics. EPA/600/R-17/111, U.S. EPA. https://www.epa.gov/water-research/storm-water-management-model-swmm *Role:* full-flow friction slope by Manning's equation, as the existing surcharge-cycle case cites *Catalogue check:* EPA listing opened; report number from a search snippet.
- Pachaly, Vasconcelos, Allasia, Tassi and Bocchi (2020). Comparing SWMM 5.1 Calculation Alternatives to Represent Unsteady Stormwater Sewer Flows. J. Hydraul. Eng. 146(7):04020046. doi:10.1061/(asce)hy.1943-7900.0001762 *Role:* SWMM 5.1 surcharge options compared on unsteady sewer flows *Catalogue check:* opened: Crossref record.
