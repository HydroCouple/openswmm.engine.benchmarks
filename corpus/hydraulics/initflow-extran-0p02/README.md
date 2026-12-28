# initflow-extran-0p02

Ten flat 300 m x 1 m circular pipes under `SURCHARGE_METHOD EXTRAN`, fully surcharged by a
fixed 2.0 m tailwater, 0.02 m3/s inflow at J1 for 6 h, conduit InitFlow 0.02 m3/s.

**Expectation.** The 0 and 0.02 m3/s runs agree (self-consistency). `reference.class` is
`self_consistency`; no closed-form answer is used.

**Measured.** Measured routing continuity error 0.000 % at engine 4eb5ff84; it was -50.854 % before engine commit 598b907f (HydroCouple/openswmm.engine#256).

Pattern: `corpus/hydraulics/still-slot-2p0`.
