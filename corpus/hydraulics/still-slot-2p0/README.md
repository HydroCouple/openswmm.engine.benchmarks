# still-slot-2p0

Still water under `SURCHARGE_METHOD SLOT`: three flat 300 m x 1 m circular pipes, every
junction and the fixed tailwater at 2.0 m (1 m above the crown), no inflow, 1 h.

**Exact solution.** Nothing moves: link flows stay zero, heads stay at 2.0 m, stored
volume is unchanged and the routing continuity error is zero. `reference.class` is
`self_consistency`: the run is graded by the solver-health ceiling and engine parity, not
against this exact answer; no engine output is used as the reference.

**What fails today.** The slot water present at t=0 is not in Initial Stored Volume, so
the engines report about -7.757 % routing continuity error (EXTRAN reports 0.000 %). The
case grades through the solver-health check (`harness/solver_health.py`, 1 % ceiling), and
the expected failure is recorded in `metadata.yaml` with `check: solver_health` and
issue #249. When the defect is fixed the case grades XPASS; remove the `expected_failures`
entry then.

Pattern for the other initial-state cases (still-water at 0.5 m and with the other surcharge
methods, and the initial-flow pairs).
