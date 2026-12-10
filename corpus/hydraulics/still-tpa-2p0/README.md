# still-tpa-2p0

Still water under `SURCHARGE_METHOD TPA`: three flat 300 m x 1 m circular pipes, every
junction and the fixed tailwater at 2.0 m, no inflow, 1 h.

**Exact solution.** Nothing moves: link flows stay zero, heads stay at 2.0 m, stored
volume is unchanged and the routing continuity error is zero. `reference.class` is
`self_consistency`: the run is graded by the solver-health ceiling and engine parity, not
against this exact answer; no engine output is used as the reference.

**Measured.** Measured routing continuity error -0.0981 %, under the 1 % ceiling, so no expected failure. The stored volume still jumps by 24.5 ft3 at t=0, which this gate cannot see.

Pattern: `corpus/hydraulics/still-slot-2p0`.
