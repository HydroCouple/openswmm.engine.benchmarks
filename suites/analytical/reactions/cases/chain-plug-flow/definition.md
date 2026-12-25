# chain-plug-flow

**First-order reaction chain A -> B -> C in a conduit: plug flow against mixed tanks in series**

Suite `analytical/reactions`, domain: multi-species reactions.

**Status: reference, first run on an engine.** The reference table is generated from the expressions below and the generator is unit-tested. The case was first run on an engine on 2026-12-22 (openswmm.engine 6.0.0-alpha.4, the build of 2026-12-21). `ENGINE_RUN_REPORT.md` in the suite folder gives what was run, the measured errors, how the run departs from the setup below and what could not be graded. Its tolerances are still proposals.

## Problem

Species A enters a conduit in steady flow and decays to B at rate k1; B
decays to C at rate k2; C is inert. With a travel time of 2000 s the
outlet holds a mixture of the three that depends on how the transport scheme
represents the conduit. In ideal plug flow every parcel reacts for exactly
the travel time. In one completely mixed tank, or a few in series, parcels
leave after a spread of residence times and the outlet differs, most of all
for the intermediate B. All of these outlets are known exactly, so the case
shows what each transport solver should give and separates a formulation
difference from an error. The three concentrations must add up to the inlet
concentration of A in every model.

## Reference solution

**Plug flow (travel time tau)**

```
A = A0 exp(-k1 tau)
B = A0 k1 (exp(-k1 tau) - exp(-k2 tau)) / (k2 - k1)      (k1 = k2 = k:  B = A0 k tau exp(-k tau))
C = A0 - A - B
```

Origin: the solution of a linear decay chain, usually credited to Bateman (1910); record not confirmed. Derived here by integrating dA/dt = -k1 A, dB/dt = k1 A - k2 B, dC/dt = k2 B over the travel time, which is what a parcel in steady plug flow experiences.

**N completely mixed tanks in series, a = k1 tau / N, b = k2 tau / N**

```
A_N = A0 (1 + a)^-N
B_N = A0 a ((1 + a)^-N - (1 + b)^-N) / (b - a)      (a = b:  B_N = A0 N a (1 + a)^-(N + 1))
C_N = A0 - A_N - B_N
```

Origin: derived here from the steady balance of each tank, 0 = (c_in - c) N / tau + reaction, by induction over the tanks. N = 1 is one completely mixed tank. The reactor balance is that of Rossman and Huber (2016); the chain result is not taken from it.

**Peak of the intermediate in plug flow**

```
tau* = ln(k2 / k1) / (k2 - k1)      (k1 = k2 = k:  tau* = 1 / k)
```

Origin: derived here from dB/dt = 0.

## Parameters

| Parameter | Value |
|---|---|
| `length_m` | 1000 |
| `velocity_m_per_s` | 0.5 |
| `travel_time_s` | 2000 |
| `k1_tau_values` | 0.5, 1, 2, 5 |
| `k2_over_k1_values` | 0.2, 1, 5 |
| `tank_counts` | 1, 5, 20 |

## Assumptions and limits

Steady flow, no dispersion, rates independent of temperature and
concentration, equal mass units and unit yields (so the sum is conserved),
steady state reached (several travel times, or several residence times for
the tank models).

## Engine model

The target is the engine's multi-species reaction system (process component
`org.hydrocouple.openswmm.reactions`), described in the OpenSWMM Engine Water
Quality Reference Manual, Chapter 8. What is said here about expression
forms and integrators was taken from that manual, not from the engine's
source; the manual lags the code in places, so the source and the input
reference must be checked when the deck is written. No deck has been written.

A uniform channel 1000 m long in steady uniform flow at 0.5 m/s,
dispersion off, inlet held at a constant concentration of A and none of B or
C. Three `BULK` species in the same mass units with `RATE` expressions in
`[REACTION_PIPES]`: `-k1*A`, `k1*A - k2*B`, `k2*B`. Run to steady state and
read the outlet. Which column applies:

- `LEGACY` treats each conduit as a completely mixed tank (manual Chapters 5
  and 7): one conduit gives the 1-tank columns, the channel split into 5 or
  20 equal conduits the 5- and 20-tank columns.
- `EULERIAN_ARD` with dispersion off and `LAGRANGIAN` resolve position along
  the conduit and should approach the plug-flow columns: the Eulerian scheme
  as its cells shorten, the Lagrangian one directly.

The tank columns are steady balances with reaction and through-flow acting
together. The manual says `LEGACY` evaluates reactions after mixing, which
is a split step: its steady outlet approaches these columns as the routing
step shortens against 1 / k and against the conduit's residence time.

Solver columns to compare, the engine's `QUALITY_SOLVER` options, to which the reaction system is bound (engine manual, section 8.5): `LEGACY`, `EULERIAN_ARD`, `LAGRANGIAN`.

## What is measured

Steady outlet concentrations of A, B and C.

## Metric and proposed tolerance

Absolute error of each species as a fraction of the inlet concentration of A, against the columns that match the solver's representation; the other columns show the formulation difference. A + B + C against the inlet concentration.

| Quantity | Proposed limit |
|---|---|
| `c_frac_of_inlet` | 0.01 |
| `c_frac_of_inlet_eulerian` | 0.02 |
| `mass_sum_frac` | 1e-06 |

Basis: a first proposal with no engine evidence. The Eulerian limit is wider because numerical diffusion moves its outlet from the plug-flow values towards the tank values; the mass sum is a conservation requirement.

## Reference dataset

`reference.csv` columns:

- `k1_tau`: first rate times travel time
- `k2_tau`: second rate times travel time
- `a_plug`: A, plug flow
- `b_plug`: B, plug flow
- `c_plug`: C, plug flow
- `a_1_tank`: A, one mixed tank
- `b_1_tank`: B, one mixed tank
- `c_1_tank`: C, one mixed tank
- `a_5_tanks`: A, 5 tanks in series
- `b_5_tanks`: B, 5 tanks in series
- `c_5_tanks`: C, 5 tanks in series
- `a_20_tanks`: A, 20 tanks in series
- `b_20_tanks`: B, 20 tanks in series
- `c_20_tanks`: C, 20 tanks in series

Regenerate with `python -m suites.analytical.reactions.suite --gen-refs`.

## Related cases

`quality/reactions` runs the engine on a single step A -> B in a closed reactor against exp(-k t), for all three solvers. This case adds a second step and through-flow.

## Sources

- Rossman, L.A. and Huber, W.C. (2016). Storm Water Management Model Reference Manual Volume III - Water Quality. EPA/600/R-16/093, U.S. EPA. https://nepis.epa.gov/Exe/ZyPURL.cgi?Dockey=P100P2NY.TXT *Role:* SWMM's mixing equations: the reactor balance and conduits as completely mixed reactors in series *Catalogue check:* opened: EPA NEPIS text copy (chapter 5 read).
- Chapra (1997). Surface Water-Quality Modeling. McGraw-Hill. *Role:* textbook treatment of plug-flow and mixed-flow reactors; background *Catalogue check:* opened: Crossref, review record only.
