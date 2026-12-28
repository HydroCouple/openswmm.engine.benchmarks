# still-dynamic-slot-2p0

Still water under `SURCHARGE_METHOD DYNAMIC_SLOT`: three flat 300 m x 1 m circular pipes, every
junction and the fixed tailwater at 2.0 m, no inflow, 1 h.

**Exact solution.** Nothing moves: link flows stay zero, heads stay at 2.0 m, stored
volume is unchanged and the routing continuity error is zero. `reference.class` is
`self_consistency`: the run is graded by the solver-health ceiling and engine parity, not
against this exact answer; no engine output is used as the reference.

**Measured.** Measured at engine 7578da65 the routing continuity error is 0.000 % (-14.147 % before engine commit e686a129), so the solver-health check passes with no expected failure.

Pattern: `corpus/hydraulics/still-slot-2p0`.
