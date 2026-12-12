# initflow-extran-0p02

Ten flat 300 m x 1 m circular pipes under `SURCHARGE_METHOD EXTRAN`, fully surcharged by a
fixed 2.0 m tailwater, 0.02 m3/s inflow at J1 for 6 h, conduit InitFlow 0.02 m3/s.

**Expectation.** The 0 and 0.02 m3/s runs agree (self-consistency). `reference.class` is
`self_consistency`; no closed-form answer is used.

**Measured.** Measured at engine 7578da65 the routing continuity error is -50.854 % (unchanged by engine commit e686a129); expected-fail (untracked: InitFlow storage).

Pattern: `corpus/hydraulics/still-slot-2p0`.
