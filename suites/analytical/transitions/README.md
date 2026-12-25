# transitions — open-channel ↔ pressurized flow

Purpose-built benchmarks for the moment a sewer stops being an open channel and
becomes a pipe under pressure — the regime change that stresses every routing
scheme differently.

| case | tests | analytic reference |
|---|---|---|
| `rapid-fill` | filling bore in a horizontal pipe from rest | front speed w = Q/(A_full−A₀) (Vasconcelos & Wiggert 2005) |
| `surcharge-cycle` | surcharge onset + relief under a hydrograph ~1.9× capacity | fully-pressurized peak-hold HGL at the friction slope |
| `inverted-siphon` | permanently pressurized siphon | steady energy balance HGL = stage + ΣSf·L |

This is the suite the LinkedIn call-out points at when asking for
transition-heavy and transient force-main models: contributed real-world cases
land in the corpus tagged `transition_pressurized` / `transient`, while the
analytic cases here stay the accuracy reference.

**Migrated** (2026-08-22) from `epaswmm5_qa/suites/transitions/`; `core.*`
imports rewritten to `harness.*`. All 3 cases regenerate their analytic
references without an engine.

The finite-volume columns run at the engine's default of four cells per conduit
(`FV_MIN_CELLS 4`, since 2026-12-24; one before). At one cell the front of
`rapid-fill` starts about 6 s late and `inverted-siphon` misses its tolerance.

## Literature cases (reference only)

Added 2026-12-22 from the literature review, for the same comparison the three
cases above make: SWMM 5's dynamic wave (`dw-legacy`), the improved dynamic
wave with and without the slot (`dw`, `dw-slot`) and the finite-volume solver
(`fv`, `fv-lts`).

| case | checks | reference | status |
|---|---|---|---|
| `utube-frictionless` | Rigid-column oscillation between two shafts, no friction (period and amplitude) | Ghidaoui et al. (2005); Pachaly et al. (2022) | reference + tests, no engine run |
| `utube-manning-damping` | Rigid-column oscillation between two shafts with Manning friction (successive extremes) | Ghidaoui et al. (2005); Pachaly et al. (2022) | reference + tests, no engine run |
| `slot-pressure-wave` | Pressure-wave speed and head rise in a Preissmann slot of given width | Cunge and Wegner (1964); Ghidaoui et al. (2005) | reference + tests, no engine run |
| `rapid-fill-deep` | Pipe-filling bore into half-full still water (front speed and head) | Wiggert (1972); Vasconcelos et al. (2006) | reference + tests, no engine run |
| `rapid-fill-sloped` | Pipe-filling bore into uniform flow on a slope (front speed and head) | Wiggert (1972); Vasconcelos et al. (2006) | reference + tests, no engine run |
| `depressurization-tailwater` | Depressurization front under a slowly falling tailwater (quasi-steady position) | Rossman (2017); Pachaly et al. (2020) | reference + tests, no engine run |
| `pressurized-hgl-rect` | Steady pressurized grade line in a closed rectangular section | Rossman (2017) | reference + tests, no engine run |
| `trajkovic-1999-lab` | Laboratory transition from free-surface to pressurized flow in a circular pipe (Trajkovic et al. 1999) | Trajkovic et al. (1999); Vasconcelos et al. (2006) | planned (no data) |
| `aureli-2015-lab` | Laboratory transient mixed flow test case (Aureli et al. 2015) | Aureli et al. (2015); Kerger et al. (2011) | planned (no data) |

**None of these has been run against an engine and none is in the sweep.**
Each has a `definition.md`, a `provenance.yaml` and, unless planned, a
`reference.csv`, written from `translib/litcases.py` with the closed forms in
`translib/litrefs.py`:

```
python -c "from suites.analytical.transitions import suite; suite.gen_literature_refs()"
```

`tests/test_ref_transitions.py` checks the closed forms and that the committed
files are current. `rapid-fill-deep` can be built with the suite's deck
generator for all five solver columns; the other cases need generator or
grader work that their definitions describe. The two laboratory cases hold no
measurements: the data must be digitised from the papers first.

`rapid-fill-deep` is the case on which the front speed is graded. The front-speed reference of `rapid-fill` is
approximate, about 4 % low: by the frictionless jump conditions its inflow
(2.0 m3/s into 0.2 m of still water) is below the discharge at which a single
bore fills the pipe, so its 10 % limit bounds the solvers and does not rank them.
