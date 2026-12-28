# initflow-slot-0p02

Ten flat 300 m x 1 m circular pipes under `SURCHARGE_METHOD SLOT`, fully surcharged by a
fixed 2.0 m tailwater, 0.02 m3/s inflow at J1 for 6 h, conduit InitFlow 0.02 m3/s.

**Expectation.** The 0 and 0.02 m3/s runs agree (self-consistency). `reference.class` is
`self_consistency`; no closed-form answer is used.

**Measured.** Measured at engine 7578da65 the routing continuity error is 0.002 % (-60.741 % before engine commit e686a129), so no expected failure.

Pattern: `corpus/hydraulics/still-slot-2p0`.
