# Scoring rules for Y2, written before any model run was looked at

Written 17 December 2026, 00:00 local, when the only engine run started was a pilot that was
still waiting for the laptop to become idle. The rules are fixed here so that no choice below
can be made after seeing which one flatters the engine. Any later change is listed at the end
with its reason.

## Baseline configuration (the one that is scored)

Martins et al. (2017) surface-depth cases:

- 2D momentum: `FULL_SWE`, first order. Reason: the flow round the manhole is supercritical
  with a hydraulic jump, which the paper models with shock-capturing schemes; the engine's
  default (`LOCAL_INERTIAL`) leaves out the term that makes a jump. `LOCAL_INERTIAL` is run as
  a sensitivity, not scored as the baseline.
- Manning n 0.011 (the paper's). Inflow uniform across the width. Manhole 1.5 m below the
  inlet weir (digitized estimate). Downstream `NORMAL_FLOW` at the bed slope.
- Coupling: the corpus Rubinato decks' settings unchanged (`WEIR_ORIFICE`, `RUBINATO2017`
  coefficients, `STENCIL_WET_MEAN`, `CHAMBER`, `H_EPS` 0.0033333, routing step 0.5 s,
  `MIN_SURFAREA` the shaft area).
- Meshes 0.1, 0.05 and 0.025 m; the finest is the scored one, the others show convergence.
- Run 300 s from the uniform-flow depth; averages over the last 60 s.

Rubinato et al. (2017) Table 2: the corpus generator's rules as they stand on `dev`
(`fbfc7d73`), all 36 rows, 0.2 m mesh, 0.5 s routing step.

Co-UDlabs no-grate tests: the same generator, measured Q3 as sewer inflow, measured upstream
pipe head imposed as the manhole stage, measured Q1 on the surface where there is one.

## Metrics

1. **Depth at a gauge** (Martins): model minus measured mean, in mm. A gauge "agrees" when the
   model depth lies inside the measured interquartile range widened by the calibration
   deviation (0.109 mm) on each side. Reported per gauge and test; the count of agreeing
   gauge-tests out of 60 is the headline. Also the paper's own two metrics, so the engine can
   be set beside the paper's four models: relative L2 per gauge over the ten tests, and the
   mean absolute difference over all 60.
2. **Exchange discharge** (Rubinato, Co-UDlabs): model minus measured, l/s and per cent.
   Rubinato rows keep the existing band (|difference| <= xi_f + 2 % of measured). Co-UDlabs
   rows use |difference| <= 2 sigma with sigma = 0.025 sqrt(Q3^2 + Q4^2), an estimate (see the
   data inventory).
3. **Steadiness**: change of the exchange rate and of each gauge depth between the last two
   60 s windows. A run is "steady" when the exchange changes by at most 2 % and every gauge by
   at most 0.2 mm. Runs that are not steady are reported as such and their scores are flagged,
   not removed.
4. **Mass balance**: the 1D routing continuity error the engine reports, with the suite's
   existing 2 % limit. In the Martins decks the exchange must equal the imposed Qe at steady
   state; the difference is reported as a conservation check, not as agreement with a
   measurement.
5. **Mesh convergence**: the scored quantity at the three (Martins) or four (Rubinato) mesh
   sizes, with the change between successive meshes. No order of convergence is required. If
   the change does not shrink, that is reported as "not converged".

## What is not scored

- Velocity and transients: no measured reference.
- The Co-UDlabs grate and small-opening tests: no documented coefficients for them in the engine.
- The `ORIFICE` law, routing-step, roughness, inflow-skew, manhole-position and order-2 runs:
  sensitivities, reported next to the baseline. None of them replaces the baseline score,
  whichever fits better.

## Failures

Every run that errors, does not reach steady state, breaks the continuity limit or misses its
band is listed in the report. No tolerance is widened.

## Changes after this point

Both changes below were made at 00:20 on 17 December, still before any engine run had
finished (the pilot was waiting for the laptop), after the project owner supplied two papers
that led to more data.

1. **Added: measured transient replay.** The raw Rubinato et al. (2017) series turned out to be
   public (Zenodo record 1434156), including unsteady tests T1 to T9. Rules for them:
   - Drive: measured Q3(t) into the sewer inlet, measured sewer head h_p(t) as the outfall
     stage, Q1 at its test mean; 1 s block means of the 20 Hz record; 120 s of spin-up at the
     initial values. Corpus mesh (0.2 m), routing step 0.5 s, corpus coupling settings.
   - Reference: Qe(t) = Q3(t) - Q4(t), the paper's definition, as 1 s means.
   - Both series are smoothed with the same centred 5 s moving mean before scoring.
   - Scored: peak Qe; the times Qe rises through, and falls back through, half the measured
     peak; the surcharge volume (integral of positive Qe); the drainage volume (integral of
     negative Qe); the root-mean-square difference of Qe(t).
   - There is no stated uncertainty for a transient Qe. The flow-meter figure (2.5 % of each
     of Q3 and Q4) is quoted beside the results as a guide. No pass band is set: the numbers
     are reported as they are.
   - Known limit of the reference: while the sewer head is below the manhole rim, Q3 - Q4 also
     contains the water filling or leaving the shaft (0.045 m2 times the rate of rise), so it
     is not purely exchange then. Above the rim that term is nil.
   - Sensitivities on T9 only: 0.1 m mesh; routing steps 0.1 and 0.05 s.

2. **Added: a datum caveat on the Martins depths.** In the Rubinato raw data the surface
   transducer's mean reads 3.7 mm more than the surface depth printed in the paper's Table 2,
   in all 28 rows that have one (3.68 to 3.75 mm). The paper does not mention a correction.
   The Martins gauges are the same kind of sensor on the same bed, and whether their published
   values carry a similar offset is unknown. The baseline score stays as written above (values
   as published). Beside it, the report gives the same score with 3.7 mm subtracted from every
   measured depth, labelled as a hypothesis. The second is not a replacement for the first.

3. **Added after the first results (03:50, 17 December): every exchange row again at a 0.1 s
   routing step.** This one was decided after seeing results, and is labelled as such
   wherever it is used. Reason: the four pre-declared sensitivity rows showed that the
   exchange at the corpus step (0.5 s) differs by a factor of up to 2.7 from the exchange at
   0.1 s and 0.05 s, which agree with each other. A comparison at 0.5 s alone would therefore
   describe the time step, not the exchange law. Stage `posthoc-dt01`: the 36 Rubinato rows,
   the 116 Co-UDlabs runs and unsteady tests T1 to T8, all at 0.1 s, everything else
   unchanged, same bands. The 0.5 s results remain the headline for "the corpus as it is";
   the 0.1 s results are reported beside them. Neither set passes, so this choice does not
   turn a failure into a pass.

4. **Amendment agreed with the project owner (09:20, 17 December), after all the results above
   had been seen.** Everything in this item is post hoc and is labelled so wherever it is
   used. The earlier scores stay in the report beside the new ones. The dividing line: a rule
   is written down when it rests on a measurement or on a quality check that does not depend
   on the answer; anything that is an unknown input or an engine setting is explored and
   reported, and never chosen for its fit.

   a. **Roughness: Manning n 0.009 becomes the Martins baseline.** 0.009 is the value measured
      for this flume (data inventory); 0.011 was the figure used in the paper's models and
      taken as the baseline before the measured value was found. Known before this change:
      at 5 cm cells, tests 1, 5 and 10, the mean difference was 1.95 mm with 0.009 against
      2.84 mm with 0.011. So this change is expected to improve the score, and that is the
      reason it is flagged rather than made quietly. New runs: all ten tests at 10, 5 and
      2.5 cm with n 0.009, nothing else changed. The n 0.011 results remain in every table.

   b. **The 3.7 mm difference: two references, no extra tolerance.** The band is not widened.
      Where both a published and a raw value of the surface depth exist (Rubinato scenarios S1
      to S3), the model depth is compared with each. The band round either reference is the
      standard deviation of the raw 20 Hz series plus the calibration deviation (0.109 mm),
      on each side. This is somewhat wider than the quartile band used for Martins, because
      quartiles were not reduced from the raw files. The published value is the primary
      reference. A depth comparison is "settled" only when the verdict is the same against
      both references. For Martins the rule of item 2 is unchanged (published values scored;
      the minus 3.7 mm version shown as a hypothesis).

   c. **Convergence is required before a result counts.** A result at cell size h and routing
      step dt is "numerically settled" only if the same case at half the cell size (same
      step) and at half the routing step (same cell size) each differ from it by no more than
      the measured band (exchange: the row's band; depth: half the width of the gauge's
      band). If the finer run does not exist the check is "not shown", which does not count
      as settled. A result "passes" only when it is settled and inside the band. A result
      inside the band but not settled is reported as exactly that. New runs so the check can
      be made on the four sensitivity rows (S1-8, S2-3, S3-4, S4-4): routing step 0.25 s at
      0.2 m cells, and 0.1 m cells at steps 0.1 and 0.05 s. For Martins the mesh half of the
      check uses the three meshes; the 2.5 cm results cannot be checked (a 1.25 cm mesh is
      beyond the 30 minute budget per case) and are therefore "not shown". The step half is
      available only for tests 1, 5 and 10 at 5 cm (0.1 s against 0.05 s, n 0.011).

   d. **Explored, not scored** (unchanged in substance, restated): the manhole position (both
      ends of the 1.0 to 2.0 m range are run and the spread is shown beside the score, not
      added to the band); the Co-UDlabs comparison under either reading of the head datum,
      until the datum is confirmed; the coupling law, the surface solver and its order.
