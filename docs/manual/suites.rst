======
Suites
======

``python run_regression.py --list`` names twenty suites. Sixteen produce
cells; four are scaffolds that produce none. Six of the sixteen
(``analytical/groundwater``, ``analytical/transport``,
``analytical/hydrology``, ``analytical/lid``, ``analytical/heat`` and
``analytical/reactions``) hold reference solutions
that no engine has been run against yet, and produce only ``SKIP`` cells.
Each suite owns its case list,
its grading and its output folder; :doc:`concepts/grading` explains the
verdicts and reference classes used below.

.. list-table::
   :header-rows: 1
   :widths: 24 30 18 28

   * - Suite
     - Measures
     - Needs
     - Scores envelope
   * - ``parity``
     - Engine-to-engine parity, mass balance, convergence
     - Two engines
     - ``results/parity/scores_<tier>.json``
   * - ``analytical/swashes``
     - 1D and 2D shallow-water profiles against closed-form solutions
     - Engine
     - ``suites/analytical/swashes/swashes_scores.json``
   * - ``analytical/transitions``
     - Open-channel to pressurized transitions against closed-form references
     - Engine
     - ``suites/analytical/transitions/transitions_scores.json``
   * - ``analytical/manufactured``
     - Reproducibility of exact-by-construction reference datasets
     - Nothing
     - ``results/analytical_manufactured/scores.json``
   * - ``analytical/hydraulic_jumps``
     - 2D jumps and wall-reflected bores against Rankine-Hugoniot states
     - Engine with 2D HDF5 output, h5py
     - ``results/analytical_hydraulic_jumps/``
   * - ``analytical/momentum2d``
     - 2D Coriolis, Smagorinsky and wall-friction terms
     - Engine with 2D HDF5 output, h5py
     - ``results/analytical_momentum2d/``
   * - ``analytical/groundwater``
     - Nothing yet: closed-form references for the 2D groundwater module
     - Nothing
     - ``results/analytical_groundwater/scores.json``
   * - ``analytical/transport``
     - Nothing yet: closed-form references for Eulerian and particle transport
     - Nothing
     - ``results/analytical_transport/scores.json``
   * - ``analytical/hydrology``
     - Nothing yet: closed-form references for runoff and infiltration
     - Nothing
     - ``results/analytical_hydrology/scores.json``
   * - ``analytical/lid``
     - Nothing yet: closed-form references for LID layers, planned datasets
     - Nothing
     - ``results/analytical_lid/scores.json``
   * - ``analytical/heat``
     - Nothing yet: references for surface heat exchange, the bed zone and
       ground conduction, one planned dataset
     - Nothing
     - ``results/analytical_heat/scores.json``
   * - ``analytical/reactions``
     - Nothing yet: closed-form references for reaction chains, a stiff
       reversible reaction and water age
     - Nothing
     - ``results/analytical_reactions/scores.json``
   * - ``quality/reactions``
     - Multispecies reaction kinetics and conservation
     - Engine
     - ``results/quality_reactions/scores.json``
   * - ``coupling``
     - Rubinato et al. (2017) 1D-2D exchange
     - Native engine test binaries
     - ``results/coupling/``
   * - ``bridge_flume``
     - University of Kansas bridge flume, nine measured runs
     - Engine with 2D HDF5 output
     - ``results/bridge_flume/``
   * - ``rd52_2d``
     - Long-wave run-up and the Malpasset dam break (data fetched)
     - Engine with 2D HDF5 output
     - ``results/rd52_2d/``
   * - ``uk_2d``
     - UK Environment Agency 2D benchmark scenarios
     - Engine with 2D HDF5 output
     - ``results/uk_2d/``
   * - ``uk_river``
     - UK W5-105 river benchmarks
     - Engine with 2D HDF5 output
     - ``results/uk_river/``
   * - ``epa_qa``, ``stability``, ``performance``, ``quality``
     - Nothing yet (scaffolds)
     - Nothing
     - An empty envelope, not written to disk

Regression: ``parity``
======================

The central sweep. Every case in the selected tier runs through every
resolved engine, and every comparison declared in ``harness/engines.yaml`` is
evaluated across all subcatchment, node, link and system variables at every
reporting period (:doc:`concepts/architecture` walks through one case).
Today that is ``swmm-5.3.0`` (the vendored legacy engine) against
``openswmm-v6`` at ``rtol`` 1e-9 and ``atol`` 1e-12, gated: OpenSWMM 6 must
reproduce the legacy engine on the whole corpus, model by model.

Most cases are ``self_consistency``: no external truth exists for them, so
agreement between engines plus the mass-balance and convergence figures are
the whole result. Cases tagged ``uk_ea_2d`` or ``uk_ea_river`` are never run
here, even with ``--only``. Tiers are tag queries in
``suites/parity/manifests/``:

.. list-table::
   :header-rows: 1
   :widths: 14 58 14 14

   * - Tier
     - ``select``
     - ``timeout_s``
     - Cases listing it
   * - ``pr``
     - ``(hydraulics OR hydrology OR quality OR lid) AND NOT performance AND NOT long_term``
     - 120
     - 0
   * - ``nightly``
     - every case (``null``)
     - 600
     - 1,419
   * - ``weekly``
     - no manifest (``tier_weekly.yaml`` does not exist)
     - n/a
     - 17

A case runs only when it matches the query *and* lists the tier under
``tiers`` in its metadata. No case lists ``pr`` yet, so the ``pr`` tier
selects nothing and records an ``ERROR`` cell (``tier 'pr' selected no
cases``) rather than a pass over zero models. The seventeen cases that list
``weekly`` are the UK cases, which the parity suite never runs; it has no
``tier_weekly.yaml``, and ``--tier weekly`` stops with ``no manifest for
tier 'weekly'``.
``manifests/skip_list.yaml`` excludes 90 cases, each with a reason (most
reference input files that were never in the repository).

Mass balance
============

There is no separate mass-balance suite. Each parity run cell carries the
report's routing continuity error (``continuity_err``, percent), runoff
continuity error and worst pollutant continuity error, scraped by
:func:`harness.rptparse.parse`. These figures do not change the cell's
verdict; they feed the ``mass-balance`` badge, which reports the worst
absolute routing continuity error and is green up to 1 %, yellow up to 5 %.
Thirty-eight cases are tagged ``expected_high_continuity`` because the report
committed beside the model, written by an earlier engine, already shows more
than 10 % error; they are still run and still gated on parity, but left out
of the badge and counted on it.

Stability
=========

The ``stability`` suite is a scaffold. Convergence is graded from the parity
sweep: each run cell carries the report's ``% of Steps Not Converging``
(``pct_not_converging``), average iterations per step and minimum time step,
and a crash or timeout makes the run cell ``ERROR``. The ``stability`` badge
counts a run as stable at or below 1.0 % of steps not converging.

Verification
============

Cells graded against an exact or manufactured solution. These are the only
cells that count toward the ``verification`` badge.

``analytical/swashes``
   Shallow-water solutions from Delestre et al. (2013), *SWASHES: a
   compilation of shallow water analytic solutions for hydraulic and
   environmental studies* (doi:10.1002/fld.3741): steady flow over a bump,
   MacDonald channels, dam breaks (Ritter, Stoker, Dressler), Thacker
   oscillations, lakes at rest and 2D paraboloid cases, 33 cases in all, each
   run on a matrix of six solver configurations: ``1d-dynwave``,
   ``1d-dynwave-legacy``, ``1d-dynwave-semi``, ``1d-dynwave-vj``, ``1d-fv``
   and ``2d-explicit``. Six ``bend*`` cases use engine-generated 2D
   references. Runs and the envelope
   stay inside the suite folder. The committed
   :repo:`suites/analytical/swashes/SWASHES_REPORT.md` holds the last full
   matrix. Options: ``--cases <glob>``, ``--solvers a,b``, ``--force``,
   ``--shard K/N`` (every Nth case-solver cell) and ``--ci-resolution``.

   Since the cases were refined to 1 m (2026-08-13) the seven long McDonald
   cases cost 5–70 min per solver, more than a Nightly job can hold. Each
   carries a ``ci_nx`` (dx 5 m, 20 m for ``macdonald-periodic``); with
   ``--ci-resolution`` they run at it and are graded only against a pin made
   at that resolution in ``cases/<id>/baselines/ci/``, written to
   ``swashes_ci_scores.json``. A coarse run is not their analytic verdict:
   measured on 2026-11-22, DW improves when coarse (``macdonald-periodic``
   FAILs at 1 m and passes at 20 m) and FV worsens. The Nightly passes
   ``--ci-resolution``; ``swashes_weekly.yml`` grades every case at full
   resolution. Pin a reviewed coarse run with
   ``python run_swashes.py pin-baseline --ci --case ID --solver ID``.

``analytical/transitions``
   Three cases for the moment a pipe goes from open-channel flow to
   pressurized flow: a filling bore in a horizontal pipe (front speed), a
   surcharge cycle (pressurized peak hydraulic grade line), and an inverted
   siphon (steady energy balance). See
   :repo:`suites/analytical/transitions/README.md`. The folder also holds
   nine literature cases that are not in the sweep (next section).

``analytical/manufactured``
   Seventeen reference datasets that are exact by construction (infiltration,
   groundwater recession, ODE integrators, cross-section geometry and
   others). Most have no ``.inp``: they feed the engine's own unit tests. The
   suite reruns each case's generator script in the case folder and requires
   a byte-identical ``reference.csv``; a mismatch is restored and graded
   ``FAIL`` (``--regen`` keeps the new file instead). Six cases ship a
   generator and pass; eleven are ``SKIP``, seven of which claim
   ``reproducible: true`` in their provenance without a generator, which the
   suite reports. No engine is needed.

``analytical/hydraulic_jumps``
   Sixteen 2D full shallow-water cases: stationary, moving and oblique
   hydraulic jumps and a bore reflected from a wall, at two reconstruction
   orders and two orientations, against conjugate states from the mass and
   momentum jump conditions. See
   :repo:`suites/analytical/hydraulic_jumps/README.md`.

``analytical/momentum2d``
   Uniform inertial oscillations under Coriolis forcing, a lake at rest with
   Smagorinsky viscosity, closed-domain shear decay, and wall-friction
   channels with an exact decay law. The shear-decay cells are
   ``self_consistency`` (conservation and energy properties); the others are
   ``analytic``. See :repo:`suites/analytical/momentum2d/README.md`.

``quality/reactions``
   Parent and product species decaying with closed-form concentrations across
   the three network quality solvers, four rate units and per-element
   parameter overrides, plus conservation checks for wet pools, WALL
   geometry, dry buildup, bioretention and SETPOINT profiles. The
   conservation-only cells are ``self_consistency``. See
   :repo:`suites/quality/reactions/README.md`.

Reference solutions not yet run
===============================

Thirty-seven cases added from a literature review on 2026-12-22. Thirty have
a definition, provenance and a reference table generated by pure Python from
closed forms, with unit tests of the generator (limiting cases, identities,
conservation, comparison with independent numerical integration). Seven are
planned: a definition and provenance only, with no measurements in the
repository. **No engine has been run on any of them.** Their tolerances are
proposals, and whether an engine can be set up for each (a prescribed
velocity field, a fixed-head groundwater boundary, a well) is stated per case
and not yet established.

Ten more were added the same day for parts of the engine that had no
reference: sorbing solute transport in groundwater, heat transport,
multi-species reactions and water age. Nine have a reference table and one
is planned, on the same terms. Their formulas are derived in the cases or
taken from the engine's own manual, with the section named; one table (the
approach of a water body to its equilibrium temperature) is a converged
numerical integration of the documented equation, and says so.

The six suites below regenerate each case's files from its formulas and
report ``SKIP`` when they match, ``ERROR`` when a committed file is stale.
They never report ``PASS``, so the ``verification`` badge counts their cases
as unchecked. :doc:`reference/literature` maps each case to its source.

``analytical/transitions`` (literature cases)
   Seven reference cases for comparing SWMM 5's dynamic wave, the improved
   dynamic wave with and without the slot, and the finite-volume solver:
   rigid-column oscillation between two shafts without and with Manning
   friction, pressure-wave speed and head rise in a Preissmann slot,
   pipe-filling bores into still water and into uniform flow on a slope, a
   depressurization front under a falling tailwater, and the pressurized
   grade line in a closed rectangular section. Two laboratory experiments
   (Trajkovic et al. 1999, Aureli et al. 2015) are planned and need their
   data digitised. These cases are not part of the suite's sweep.

``analytical/groundwater``
   Theis drawdown, the Dupuit recharge mound between two fixed heads, the
   nonlinear Boussinesq drainage recession (shape and outflow), the
   linearised response to a step in boundary head, and the front of a
   linearly sorbing solute in uniform flow for retardation factors 1, 2 and
   5. The recharge experiment of Vauclin et al. (1979) is planned. See
   :repo:`suites/analytical/groundwater/README.md`.

``analytical/transport``
   Eight Eulerian cases (mixed reactor with a square pulse, Ogata-Banks,
   finite pulse with dispersion, pure advection of a square pulse, plug-flow
   decay, tanks in series, 2D point source, rotating Gaussian hill) and four
   particle-tracking cases (cloud moments, the well-mixed condition, sampling
   error against particle count, paths in solid-body rotation), the latter
   with the statistical tolerance that the particle count allows. See
   :repo:`suites/analytical/transport/README.md`.

``analytical/hydrology``
   The kinematic-wave hydrograph of a plane, the nonlinear reservoir under
   constant rain, and Green-Ampt infiltration with the Mein-Larson ponding
   time. See :repo:`suites/analytical/hydrology/README.md`.

``analytical/lid``
   Storage-layer drawdown through an underdrain, the steady flux balance of
   a soil-over-storage unit, and a fill-and-drain event with its layer mass
   balance; four open monitoring datasets are planned, with DOI and licence
   recorded and no data downloaded. See
   :repo:`suites/analytical/lid/README.md`.

``analytical/heat``
   The equilibrium temperature of a still water body under constant weather
   and its approach to it, the water body and bed zone relaxing to the
   deep-ground temperature, the bed zone under a daily water-temperature
   cycle, and a daily temperature wave conducted into deep ground (for the
   mesh aquifer's ground heat, which the engine labels experimental). The
   equations are those of the engine's manual, so these cases check that the
   engine solves what it documents. A comparison with a stream-temperature
   dataset is planned; no dataset has been selected. See
   :repo:`suites/analytical/heat/README.md`.

``analytical/reactions``
   A first-order chain A to B to C in a conduit, in plug flow and in mixed
   tanks in series; a reversible reaction relaxing to equilibrium over a
   ladder of stiffness for the reaction integrators; and water age in a
   mixed tank and along a conduit. ``quality/reactions`` already runs the
   engine on single-step kinetics; these add the cases it does not have.
   See :repo:`suites/analytical/reactions/README.md`.

Measured references
===================

Suites that compare with laboratory or field data. The fit is reported, not
gated, and a ``PASS`` means the numerical checks passed (completion, finite
and nonnegative fields, continuity), not that the model matches the
measurements.

``coupling``
   The Rubinato et al. (2017) flume: observed steady exchange rows, legacy
   orifice anchors, physical-shaft sensitivities, an anti-choking check and
   synthetic events. It runs two native engine test programs
   (``test_engine_2d_exchange_rubinato_*``) from ``--native-bin`` and loads
   the engine library given by ``--library``. See
   :repo:`suites/coupling/README.md`.

``bridge_flume``
   Flow through a bridge opening (Parr et al. 2010, as printed in RD-52):
   nine measured water-surface profiles against the 2D shallow-water solver,
   with nothing adjusted. The same flume without the bridge is graded for the
   1D solvers against a standard-step backwater profile; the dynamic wave is
   an expected failure there. See :repo:`suites/bridge_flume/README.md`.

``rd52_2d``
   Two 2D cases of the HEC-RAS verification report. Run-up of a long wave on
   a frictionless slope (Carrier et al. 2003) is graded against the published
   solution. The Malpasset dam break of 1959 is run on the TELEMAC example
   mesh and compared with surveyed levels and a physical model, reported and
   not graded. Both need data that are downloaded on first use and never
   stored here. See :repo:`suites/rd52_2d/README.md`.

``uk_2d``
   The UK Environment Agency 2D benchmark: ten historical scenarios kept
   visible in coverage, seven with decks rebuilt from the source archive,
   compared only with measured or analytical references and the suite's own
   reviewed baselines. Tiers ``pr``, ``nightly`` and ``weekly``, and flags
   ``--require-complete``, ``--require-regression`` and
   ``--require-observed`` that turn missing coverage into a failure. See
   :repo:`suites/uk_2d/README.md`.

``uk_river``
   The W5-105 river benchmarks: analytical water levels, tabulated
   laboratory histories and measured bridge afflux, with the bridge case and
   one analytical comparison still unavailable. See
   :repo:`suites/uk_river/README.md`.

Both UK suites publish a coverage badge that always reads ``validation
pending``.

Scaffolds
=========

``epa_qa``
   Meant to repeat the Rossman (2006) EPA SWMM 5 quality assurance comparison
   on its 21 models (``extran1`` to ``extran10`` with ``extran8a`` and
   ``extran8b``, ``test1`` to ``test5``, ``user1`` to ``user5``) against the
   original SWMM 4 reference series. The 21 models are in the corpus and run
   in the parity sweep; the QA sweep itself is not written.
``stability``
   Meant to run stress cases selected by tag. Convergence is graded by the
   parity sweep instead.
``performance``
   Meant to time synthetic scale models and real networks per engine for a
   trend dashboard. Nothing is timed today beyond the ``wall`` time on parity
   run cells.
``quality``
   Meant to select water-quality and LID-pollutant cases by tag. Those cases
   are run by the parity sweep; the separate ``quality/reactions`` suite is
   implemented.

Each prints ``scaffold stub — not yet migrated; no cells produced`` and
returns an empty envelope.

Adding a suite
==============

Copy :repo:`suites/_suite_template.py` to ``suites/<name>/suite.py`` and
implement ``run`` and ``report``. Put ``case``, ``solver`` or ``pair``,
``verdict`` and ``reference_class`` on every cell, write cells with
:func:`harness.scoring.save_cell`, return ``UNAVAILABLE`` cells when an
engine is missing, and write under ``results/<name>/``. The runner finds the
suite on its next run; there is no registration step.
