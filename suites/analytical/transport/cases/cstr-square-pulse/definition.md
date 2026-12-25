# cstr-square-pulse

**Completely mixed reactor, square concentration pulse (exact ODE solution)**

Suite `analytical/transport`, domain: pollutant transport, Eulerian.

**Status: reference only.** The reference table is generated from the expressions below and the generator is unit-tested. The case has not been run against any engine, and its tolerances are proposals.

## Problem

A tank of constant volume and constant through-flow receives inflow at
100 mg/L for three hours, then clean water. The concentration rises
towards the inflow value and then washes out exponentially. A second column
adds first-order decay. This is the balance SWMM applies to storage nodes and
conduits, so it tests the mixing step itself and how the time discretisation
treats a discontinuous input.

The three-hour pulse at 100 mg/L follows Figure 5-3 of the SWMM Reference
Manual Volume III as the catalogue describes it; the figure's volume and flow
are not recorded there, so the residence time here (1 h) is
this case's own.

## Reference solution

**Reactor concentration**

```
dC/dt = (C_in - C) / tau - k C,   tau = V / Q,   r = 1 / tau + k
rise:  C = C_ss (1 - exp(-r t)),   C_ss = C_in / (1 + k tau)
fall:  C = C(t_p) exp(-r (t - t_p))
```

Origin: exact solution of the reactor balance for constant volume and flow, derived here. The balance is Eq. 5-4 of Rossman and Huber (2016), who credit the analytical treatment to Medina et al. (1981).

## Parameters

| Parameter | Value |
|---|---|
| `inflow_concentration_mg_per_l` | 100 |
| `pulse_duration_h` | 3 |
| `residence_time_h` | 1 |
| `decay_per_h` | 0.5 |

## Assumptions and limits

Constant volume and flow, instant complete mixing, clean at t = 0.

## Engine model

One storage node of constant volume V with steady inflow and outflow Q,
V / Q = 1 h (for example 360 m3 and 0.1 m3/s), initially clean; the inflow
concentration follows the pulse. For the decay column give the pollutant a
first-order decay coefficient of 0.5 per hour. No deck has been written.

## What is measured

Concentration in the node every 15 minutes for 8 hours.

## Metric and proposed tolerance

Maximum absolute error as a fraction of the inflow concentration; the peak must not exceed the inflow concentration.

| Quantity | Proposed limit |
|---|---|
| `c_frac_of_inflow` | 0.01 |
| `overshoot` | none |

Basis: a first proposal with no engine evidence.

## Reference dataset

`reference.csv` columns:

- `t_h`: time
- `c_no_reaction_mg_per_l`: concentration, conservative
- `c_decay_mg_per_l`: concentration with first-order decay

Regenerate with `python -m suites.analytical.transport.suite --gen-refs`.

## Related cases

`quality-cstr-first-order-decay` in the manufactured suite covers decay in a closed reactor (no through-flow).

## Sources

- Rossman, L.A. and Huber, W.C. (2016). Storm Water Management Model Reference Manual Volume III - Water Quality. EPA/600/R-16/093, U.S. EPA. https://nepis.epa.gov/Exe/ZyPURL.cgi?Dockey=P100P2NY.TXT *Role:* SWMM's mixing equations: the reactor balance (Eq. 5-4) and conduits as completely mixed reactors in series *Catalogue check:* opened: EPA NEPIS text copy (chapter 5 read).
- Medina, M.A., Huber, W.C. and Heaney, J.P. (1981). Modeling stormwater storage/treatment transients: theory. J. Environ. Eng. Div. 107(4):781-797. doi:10.1061/JEEGAV.0001199 *Role:* analytical solution of storage and treatment transients *Catalogue check:* opened: Crossref record.
