# still-dynamic-slot-0p5

Still water under `SURCHARGE_METHOD DYNAMIC_SLOT`: three flat 300 m x 1 m circular pipes, every
junction and the fixed tailwater at 0.5 m, no inflow, 1 h.

**Exact solution.** Nothing moves: link flows stay zero, heads stay at 0.5 m, stored
volume is unchanged and the routing continuity error is zero. `reference.class` is
`self_consistency`: the run is graded by the solver-health ceiling and engine parity, not
against this exact answer; no engine output is used as the reference.

**Measured.** Measured routing continuity error 0.000 % (no expected failure).

Pattern: `corpus/hydraulics/still-slot-2p0`.
