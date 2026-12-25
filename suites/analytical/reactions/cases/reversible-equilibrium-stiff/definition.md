# reversible-equilibrium-stiff

**Reversible reaction A <-> B in a batch: relaxation to equilibrium over a ladder of stiffness**

Suite `analytical/reactions`, domain: multi-species reactions.

**Status: reference, first run on an engine.** The reference table is generated from the expressions below and the generator is unit-tested. The case was first run on an engine on 2026-12-22 (openswmm.engine 6.0.0-alpha.4, the build of 2026-12-21). `ENGINE_RUN_REPORT.md` in the suite folder gives what was run, the measured errors, how the run departs from the setup below and what could not be graded. Its tolerances are still proposals.

## Problem

A and B convert into each other in a closed, mixed volume, forward at kf and
back at kr. The mixture relaxes exponentially to the equilibrium where the
two rates balance, at the combined rate kf + kr. The table steps the
combined rate so that its product with a 60 s step runs from 0.01
(slow against the step) to a million (equilibrium reached within a
millionth of a step). The exact answer is known at every rung, so each
error-controlled integrator the engine offers can be graded on accuracy at
the slow end and on stability at the stiff end, and the equilibrium
(`EQUIL`) form can be checked against the algebraic limit. The integrators
are EUL, RK5, ROS2, BDF2.

`EUL` is graded differently (regraded on 2026-12-22, after the first engine
run). It takes one explicit Euler step per quality step and has no error
control, so its distance from the exact answer is a property of the method
at the chosen step, not of the engine. It is graded on whether it is the
method it says it is: against the explicit Euler columns, at the slow
rungs. Its distance from the exact answer is reported beside that.

## Reference solution

**Relaxation**

```
dA/dt = -kf A + kr B,   dB/dt = kf A - kr B,   A + B = A0 + B0
A(t) = A_eq + (A0 - A_eq) exp(-(kf + kr) t)
```

Origin: derived here: eliminating B gives dA/dt = -(kf + kr) (A - A_eq), a linear equation with constant coefficients.

**Equilibrium**

```
kf A_eq = kr B_eq:   A_eq = kr (A0 + B0) / (kf + kr),   B_eq = kf (A0 + B0) / (kf + kr)
```

Origin: derived here; it is the root of the residual an `EQUIL` expression drives to zero (engine manual, section 8.3) together with conservation of A + B.

**Explicit Euler, one step per reaction step, s = (kf + kr) dt**

```
A_n = A_eq + (A0 - A_eq) (1 - s)^n
```

Origin: derived here from the amplification factor of explicit Euler for a linear equation. Stability limits of this kind are the subject of Hairer and Wanner (1996), which the engine manual cites for its stiff integrators; the expression was not taken from the book.

## Parameters

| Parameter | Value |
|---|---|
| `step_s` | 60 |
| `kf_over_kr` | 3 |
| `a_initial` | 1 |
| `b_initial` | 0 |
| `rate_times_step_values` | 1e-2 to 1e6 by decades |
| `integrators` | EUL, RK5, ROS2, BDF2 |

## Assumptions and limits

A closed, completely mixed volume at constant temperature, equal mass units.
From a rate-times-step of 100 upward the exact answer after one step is the
equilibrium to within double precision, so those rungs test whether an
integrator reaches it and stays there, not how it gets there.

## Engine model

The target is the engine's multi-species reaction system (process component
`org.hydrocouple.openswmm.reactions`), described in the OpenSWMM Engine Water
Quality Reference Manual, Chapter 8. What is said here about expression
forms and integrators was taken from that manual, not from the engine's
source; the manual lags the code in places, so the source and the input
reference must be checked when the deck is written. No deck has been written.

Still water in a storage node, or in a conduit with no flow, so that
transport does nothing and every transport solver should give the same
answer. Two `BULK` species in the same mass units, A = 1 and
B = 0 initially, routing step and reaction `TIMESTEP` 60 s.

- Rate form: `RATE A -kf*A + kr*B` and `RATE B kf*A - kr*B`, run once with
  each `SOLVER`. The manual says `EUL` does no error control. The first
  engine run showed that it takes one step per quality step and does not
  substep; the last three columns give that method's values.
- Equilibrium form: a conserved total as a third, inert species, A given by
  an `EQUIL` residual such as `kf*A - kr*(TOT - A)`, and B by the `FORMULA`
  `TOT - A`. This arrangement was written from the manual's description of
  the three forms (section 8.3) and has not been tried.

Solver columns to compare, the engine's `QUALITY_SOLVER` options, to which the reaction system is bound (engine manual, section 8.5): `LEGACY`, `EULERIAN_ARD`, `LAGRANGIAN`.

## What is measured

A and B after 1, 10 and 100 steps at every rung, for each integrator, and for the equilibrium form.

## Metric and proposed tolerance

Absolute error of A (as a fraction of A0 + B0) after 1, 10 and 100 steps; A + B against its initial value; no negative concentration. Report, per integrator, the highest rung at which the error limit is met. For `EUL` the error of A is taken against the explicit Euler columns.

| Quantity | Proposed limit |
|---|---|
| `a_abs` | 0.001 |
| `sum_frac` | 1e-09 |
| `equil_form_abs` | 1e-06 |
| `explicit_euler_abs` | 1e-06 |
| `explicit_euler` | against the explicit Euler columns, for rate_times_step <= 0.1 only |

Basis: first proposals. The limit on A is 0.1 % of the total, for the error-controlled integrators at their default `RTOL` and `ATOL`. One explicit Euler step per quality step is 0.14 % and 1.4 % from the exact answer at rate-times-step 0.01 and 0.1, so that limit cannot be met by the method; `EUL` is instead held to its own recurrence within 1e-6 of the total, which is about ten times the resolution of the single-precision output (the first run measured 1.6e-8). The limit was added on 2026-12-22; no other limit was changed. Above a rate-times-step of 2 the method is unstable; that is the method, not a defect.

## Reference dataset

`reference.csv` columns:

- `rate_times_step`: (kf + kr) times the step
- `kf_per_s`: forward rate
- `kr_per_s`: reverse rate
- `a_after_1_step`: exact A after one step
- `a_after_10_steps`: exact A after ten steps
- `a_after_100_steps`: exact A after a hundred steps
- `a_equilibrium`: A at equilibrium
- `b_equilibrium`: B at equilibrium
- `a_explicit_euler_1_step`: A after one explicit Euler step without substeps (the reference for `EUL`)
- `a_explicit_euler_10_steps`: A after ten such steps
- `a_explicit_euler_100_steps`: A after a hundred such steps

Regenerate with `python -m suites.analytical.reactions.suite --gen-refs`.

## Related cases

`quality/reactions` runs the engine on irreversible A -> B with all three solvers and four rate units; the engine's unit tests cover the integrators. Neither grades a reversible or stiff system against a closed form.

## Sources

- Hairer, E. and Wanner, G. (1996). Solving Ordinary Differential Equations II. Springer. doi:10.1007/978-3-642-05221-7 *Role:* stiff integrators (Rosenbrock, backward differentiation), cited by the engine manual; the book was not read *Catalogue check:* opened: Crossref record.
