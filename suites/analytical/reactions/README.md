# reactions — closed-form references for multi-species reactions and water age

Reaction systems and water-age balances with exact solutions: a first-order
chain A -> B -> C in a conduit, in plug flow and in mixed tanks in series; a
reversible reaction A <-> B relaxing to equilibrium over a ladder of
stiffness; water age in a mixed tank; and water age along a conduit.

| case | checks | reference | status |
|---|---|---|---|
| `chain-plug-flow` | First-order reaction chain A -> B -> C in a conduit: plug flow against mixed tanks in series | Rossman and Huber (2016); Chapra (1997) | reference + tests; first engine run, see ENGINE_RUN_REPORT.md |
| `reversible-equilibrium-stiff` | Reversible reaction A <-> B in a batch: relaxation to equilibrium over a ladder of stiffness | Hairer and Wanner (1996) | reference + tests; first engine run, see ENGINE_RUN_REPORT.md |
| `water-age-tank` | Water age in a completely mixed tank at constant flow | Danckwerts (1953); Rossman and Huber (2016) | reference + tests; first engine run, see ENGINE_RUN_REPORT.md |
| `water-age-conduit` | Water age along a conduit at constant velocity: plug flow against mixed tanks in series | Danckwerts (1953); Rossman and Huber (2016) | reference + tests; first engine run, see ENGINE_RUN_REPORT.md |

The status column is written by the shared table generator, and the case
files (`definition.md`, `provenance.yaml`) are generated with the same
wording. Both predate the engine runs described next and still say that no
engine was run.

## Status

Every case has a deck and a grader, and all four were run against an engine
on 2026-12-22: 40 cells, 21 PASS and 19 FAIL at the proposed tolerances.
The same day the explicit Euler integrator was regraded against its own
recurrence (three cells, now PASS) and the other sixteen failures were
marked as expected, each with its cause. The suite now reports 24 PASS and
16 XFAIL. `ENGINE_RUN_REPORT.md` gives the engine, the measured errors, the
diagnosis of every failure and what the regrade changed. The tolerances in
each `definition.md` are still proposals. One limit was added, for explicit
Euler; no other limit or reference value was changed.

`python run_regression.py --suite analytical/reactions` writes one cell per
case and variant (transport solver, conduit count, cell size, reaction
integrator):

- with an engine (`OPENSWMM_EXE=<path>`, or `--exe <path>`): `PASS` or `FAIL`
  with the measured error, `ERROR` if the engine fails or the output cannot
  be read;
- `XFAIL` for a variant marked as an expected failure that fails in the
  documented way (the reason is in the cell's note), `FAIL` if it fails in
  any other way, and `XPASS` if it passes, so that the mark is taken out;
- without one: `UNAVAILABLE` for every cell, which the verification badge
  counts as unchecked;
- `ERROR` for a case whose committed files no longer match what the formulas
  produce; that case is not run.

A `FAIL`, an `ERROR` or an `XPASS` makes the command exit with 1, as in
every suite. An `XFAIL` does not.

## Layout

| path | holds |
|---|---|
| `references.py` | the reference expressions, numpy and the standard library only |
| `cases.py` | the case registry: statement, formulas and their origin, parameters, metric, sources |
| `decks.py` | the engine input of each case (`.inp`, `.rxn`, `.age`, `.ard`), written from the registry's parameters |
| `engine_runs.py` | the variants of each case, what is read from the engine's output, and the graders |
| `step_study.py` | the resolution study behind the report: routing step, conduit count, cell size, parcel cap, scalar scheme |
| `ENGINE_RUN_REPORT.md` | the engine runs of 2026-12-22: errors, verdicts, findings |
| `cases/<id>/definition.md` | what is modelled, what is measured, metric and proposed tolerance |
| `cases/<id>/provenance.yaml` | parameters, column meanings, sources with DOI |
| `cases/<id>/reference.csv` | the reference table (absent for a planned case) |

The three case files are written from the registry:

```
python -m suites.analytical.reactions.suite --gen-refs
```

`tests/test_ref_reactions.py` checks the expressions against limiting cases,
identities, conservation and independent numerical integration, and that the
committed files are current. `tests/test_run_reactions.py` checks, without an
engine, that the decks are deterministic and complete, that every grader
passes on output built from the reference and fails on wrong output, and that
a missing executable gives `UNAVAILABLE` for every cell.

Runs and their files are kept under `results/analytical_reactions/` (not
committed): one folder per case, variant and run with the deck, the report
file and the binary output; `scores.json`; `report.md`. The resolution study
is run with `python -m suites.analytical.reactions.suite --study`. Citations and DOIs come from
`suites/analytical/literature.py`; the map of literature to cases is in the
manual (`docs/manual/reference/literature.rst`).

## Notes on the references

- The engine already runs reaction cases: `suites/quality/reactions` grades a
  single step A -> B in a closed reactor, wall reactions, setpoints and
  more, on all three transport solvers. The cases here add what that suite
  does not have: a second reaction step with through-flow, a reversible and
  stiff system, and water age.
- Every expression is derived in its case and checked in the tests against
  its differential equation, conservation and a numerical integration. The
  chain solution is usually credited to Bateman (1910); that record was not
  confirmed, so it is named in words and not in the bibliography.
- Plug flow and mixed tanks give different, equally exact, outlets. The
  tables carry both so that a solver is graded against the representation it
  uses (`LEGACY`: one mixed tank per conduit; `EULERIAN_ARD` and
  `LAGRANGIAN`: position along the conduit) and the gap between columns is
  read as a formulation difference, not an error.
- `reversible-equilibrium-stiff` is a ladder for the reaction integrators
  (EUL, RK5, ROS2, BDF2) and the equilibrium form. Its last column is what explicit
  Euler gives without substeps: a property of that method, shown so that a
  failure of `EUL` on the stiff rungs is read correctly.
- Water age is tabulated in hours, the unit the engine manual says it
  reports. The engine ages by whole routing steps and then mixes; the
  tolerances allow one step.
- What the case definitions say about the engine (expression forms,
  integrator names, solver behaviour, water-age input) was taken from its
  Water Quality Reference Manual, Chapters 5, 7, 8 and 9. The decks were
  written against the engine's source and input reference; where the
  definitions or the manual differ from what the engine does, the report
  lists it.
