<!-- DRAFT - not posted. Follow-up for HydroCouple/openswmm.engine#228 (closed). -->

Thanks for the quick fix. I reran the full study on `swmm6_rel` at 57ca5975 (contains b95bec1e), same decks and settings, CPU backend, `LTS_TIERS 1`.

**Confirmed.** Flat and immersed-bump strips, 25 x 2 and 100 x 8 squares, order 2: max |eta - eta0| is 5.1e-15 to 7.3e-15 m at 200 s (was 0.08 to 0.19 m). Order 1 and MUSCL-off unchanged.

**The Sampson canal was the same defect.** Order-2 L-infinity depth error at dx = 100, 50, 25, 12.5 m: 0.32, 0.21, 0.15, 0.098 m (was 2.9, 7.1, 25, 36 m and growing). L1 pair orders are now 0.96, 1.08, 1.25. That strip is 2 to 16 rows wide, so it was dominated by wall cells.

**One case still leaves rest.** SWASHES lake at rest with an *emerged* bump (wet/dry shoreline on the bump), order 2, 50 x 4 squares (400 triangles), CFL 0.5, 200 s: max |eta - eta0| = 1.3e-02 m and max speed 0.13 m/s at 200 s (peak 0.18 m/s). It is bit-reproducible. The same case at 25 x 2 and 100 x 8 holds rest (6.4e-15 and 3.4e-15 m). Before the fix all three levels failed (2.9e-02, 2.5e-02, 2.8e-03 m). The new `LakeAtRestOrder2.*` tests cover the flat and immersed beds, not the emerged one. Deck attached below; cause not investigated.

**Unchanged, and so a separate question.** On the two Thacker paraboloid cases (shoreline inside the domain, walls dry) order-2 results are identical before and after the fix: L1 pair orders 1.14, 0.82, 0.64 (planar) and 1.01, 1.18, 0.91 (radial) over four levels, i.e. at or below first order and falling with refinement. I can open a separate issue for that if useful.
