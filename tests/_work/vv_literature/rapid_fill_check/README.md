# Independent check of the `rapid-fill` front speed (2026-12-22)

**Question.** A derivation made while adding `rapid-fill-deep` said the existing
`rapid-fill` case grades against the wrong front speed (2.97 m/s, where the
frictionless jump conditions give 4.27 m/s).

**Answer.** The derivation is right, but the graded speed is not wrong at the
case's tolerance. The reference is an approximation, about 4 % low, and its
stated justification was wrong. Pass and fail verdicts stand. Differences in
front speed below about 4 % between solvers cannot be ranked against it.

## Method

`rapid_fill_independent.py` solves the Saint-Venant equations for the case's
pipe (500 m, 1.0 m circular, horizontal, water at rest at 0.20 m, step inflow
2.0 m3/s) with a first-order Godunov scheme (HLL flux), Manning friction and a
narrow slot above the crown. It shares no code with the engine or the suite. The
front is measured as the suite measures it: the downstream end of the run of
cells at 0.95 D or more from the upstream end, fitted over 150 to 450 m.

Output of every run is in `results.txt`; the front positions are in the CSV files.

## Results

| Run | Pressurisation front | Leading free-surface bore |
|---|---|---|
| Suite reference, `Q/(A_full - A0)` | 2.969 m/s | |
| Frictionless jump conditions | pipe does not fill (threshold inflow 4.22 m3/s) | 4.272 m/s, depth 0.69 D |
| Solver, n = 0.0001 | never forms | 4.22 m/s |
| Solver, n = 0.010 (the case), slot celerity 40 m/s | 3.028 m/s | 3.07 m/s, about 150 to 165 m ahead |
| Solver, n = 0.010, slot celerity 80 m/s | 3.077 m/s | 3.08 m/s |
| Solver, n = 0.010, slot celerity 160 m/s | 3.076 m/s | 3.07 m/s |
| Solver, n = 0.005 | 3.30 m/s, forming only after 170 s | 3.82 m/s |

Grid spacing of 2, 1 and 0.5 m changes the speed by less than 0.3 %.

1. With almost no friction the solver reproduces the jump conditions (4.22 against
   4.27 m/s), which checks both the solver and the derivation.
2. At the case's roughness the pipe fills behind a free-surface bore that runs
   about 150 m ahead. The pressurisation front travels at **3.08 m/s**, 3.6 %
   above the reference, once the slot is narrow enough not to matter.
3. The speed depends on roughness, so the reference is not "friction-free to
   leading order" as the case said. The front does not advance into water at
   rest: the leading bore has already set it moving.

## The same check on `rapid-fill-deep`

Depth ahead 0.50 m, inflow 2.5 m3/s, above the threshold (1.54 m3/s). One front
forms. Its speed converges to the mass balance, 6.366 m/s, as the slot narrows
(6.193, 6.317, 6.354 m/s at slot celerities 40, 80, 160 m/s) and does not depend
on roughness (6.361 m/s at n = 0.005). For this case the reference is exact for
a rigid pipe.

## What was changed

- `translib/cases.py`, `translib/analytic.py` and the regenerated
  `cases/rapid-fill/provenance.yaml`: the comment, note and citation now say the
  reference is an approximation and point here. The graded value (2.97 m/s) and
  the tolerances are unchanged.
- `translib/litcases.py` and the regenerated `cases/rapid-fill-deep/definition.md`:
  the paragraph about the existing case now states the finding above.

## Decided and left open

- `rapid-fill` stays a loose check against
  2.97 m/s, and `rapid-fill-deep` is the graded front-speed case. The case
  notes, report legend and suite README say so. For the record, against
  3.08 m/s the slot option is 12 to 14 % low
  (2.70 m/s in the sweep of 17 December 2026, 2.66 m/s in the case's own note
  from an earlier build), inside its opened 15 % tolerance but closer to the limit.
- The solver here is first order and has not been compared with a second
  scheme. The 3.08 m/s is converged in grid and slot width, not proven exact.
