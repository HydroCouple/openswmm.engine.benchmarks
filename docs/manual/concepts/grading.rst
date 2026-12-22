=======
Grading
=======

Every result is a *cell*: a JSON object with at least ``case``, ``solver``
(or ``pair`` for a comparison), ``verdict`` and ``reference_class``. A suite
returns its cells in a *scores envelope*. Two of the six cells from the sweep
in :doc:`../get-started`, a run cell and a pair cell:

.. code-block:: json

   {
     "suite": "parity",
     "engine_sha": "ce190b08-dirty",
     "timestamp": "2026-11-21T12:33:38",
     "cells": [
       {
         "case": "extran1",
         "solver": "openswmm-v6",
         "reference_class": "self_consistency",
         "verdict": "PASS",
         "wall": 0.08439458399880095,
         "continuity_err": 0.011,
         "runoff_err": null,
         "quality_err": null,
         "pct_not_converging": 3.68,
         "expected_high_continuity": false,
         "trimmed": false,
         "note": ""
       },
       {
         "case": "extran1",
         "pair": "swmm-5.3.0 vs openswmm-v6",
         "reference_class": "self_consistency",
         "verdict": "PASS",
         "gate": "fail",
         "max_rel": 0.0,
         "worst_var": null,
         "worst_element": null,
         "first_div_period": null,
         "total_cells": 3840,
         "total_over_tol": 0,
         "dialects": {
           "a": "swmm53",
           "b": "swmm53"
         },
         "note": ""
       }
     ]
   }

``total_cells`` counts compared values (element, variable and period), not
envelope cells. :func:`harness.scoring.save_cell` rewrites the envelope file after every
cell, replacing any earlier cell with the same ``(case, solver)``, so an
interrupted sweep leaves a usable partial envelope.

Verification is not regression
==============================

What a verdict means depends on what the case is graded against. Each case
declares a *reference class*, and the class decides what may be computed
from it and which badge its cells feed.

.. list-table::
   :header-rows: 1
   :widths: 20 30 30 20

   * - Reference class
     - Graded against
     - A failure means
     - Counts toward
   * - ``analytic``
     - A closed-form exact solution
     - The engine is wrong
     - verification
   * - ``manufactured``
     - A solution exact by construction
     - The engine is wrong
     - verification
   * - ``external_reference``
     - Another tool's results
     - The engines disagree
     - regression
   * - ``observed``
     - Laboratory or field measurements
     - The fit is poor
     - regression
   * - ``blessed_baseline``
     - A reviewed, pinned earlier output
     - The behavior changed
     - regression
   * - ``self_consistency``
     - Nothing external: invariants and engine-to-engine parity
     - The engines differ
     - regression

Only ``analytic`` and ``manufactured`` are ground truth. Error norms and
convergence order are meaningful for those alone
(:func:`harness.scoring.check_accuracy_allowed` refuses the rest), and only
their cells count toward the ``verification`` badge. Most of the corpus is
``self_consistency``, so a corpus-wide pass is a regression result, not an
accuracy claim.

Verdicts
========

.. list-table::
   :header-rows: 1
   :widths: 22 60 18

   * - Verdict
     - Meaning
     - Gates CI
   * - ``PASS`` / ``FAIL``
     - Within, or outside, the tolerance for the reference.
     - ``FAIL``
   * - ``BASELINE-PASS`` / ``BASELINE-FAIL``
     - Graded against a pinned baseline; the parity suite also uses
       ``BASELINE-PASS`` for a difference under a ``report`` gate.
     - ``BASELINE-FAIL``
   * - ``XFAIL``
     - A documented expected failure that still fails.
     - no
   * - ``XPASS``
     - A documented expected failure that now passes: someone has to look.
     - yes
   * - ``ERROR``
     - Nonzero exit, missing or unreadable output, an inconsistent
       comparison, or a harness error.
     - yes
   * - ``SKIP``
     - Not run on purpose (skip list, runtime limit, not applicable).
     - no
   * - ``UNAVAILABLE``
     - The engine or input is not present in this environment.
     - no

:func:`harness.scoring.exit_code` returns 1 when any cell has a gating
verdict (``FAIL``, ``BASELINE-FAIL``, ``ERROR``, ``XPASS``). ``UNAVAILABLE``
never gates, so a machine without every registered engine does not fail.

``harness.scoring.DEFAULT_GATE`` records the intended gate per reference
class. No suite reads it today: the parity suite takes its gate from the
comparison pair in ``engines.yaml``, or from ``tolerances.gate`` in the
case's metadata.

How the parity suite grades
===========================

Run cells
---------

One per case and engine. ``PASS`` when the run succeeded (exit status 0, a
readable ``.out``, no ``ERROR`` line in the report), ``ERROR`` when it ran
and failed, ``UNAVAILABLE`` when the executable could not be launched. An
``expected_failures`` entry with a ``report_error`` text turns a matching
input rejection into ``XFAIL``, and a run that succeeds despite that entry
into ``XPASS``.

When every engine that launched rejected the deck with ``ERROR`` codes, and
the sets of codes are the same, or one engine's set contains the other's (one
engine checks further than the other), or either list stopped at the
100-error cap both engines share (a truncated list cannot be compared), the
engines agree. Each run cell is then ``XFAIL`` with a note naming each
engine's codes, as is the pair cell. The deck still runs every night; the note
says it needs repair. Codes that differ both ways, a timeout, a crash, a
divergence, or a refusal with no reported error stay ``ERROR``.

The report figures ride on the run cell: ``continuity_err`` (routing
continuity, percent), ``runoff_err``, ``quality_err`` (worst pollutant),
``pct_not_converging`` and ``wall``. For a dynamic-wave case the first and
fourth also set the verdict (below); the others only feed the badges. The
``continuity_warn_pct`` field in the metadata schema is not read by any code.

A case that declares ``tolerances.continuity_fail_pct`` fails past that limit,
whatever its routing method or pin. Under ``gate: report`` it keeps its
``PASS`` and the note records the excess.

.. _grading-solver-health:

Solver health
~~~~~~~~~~~~~

A ``PASS`` run cell of a dynamic-wave case (``routing: DYNWAVE``) is then
graded on ``pct_not_converging`` and the absolute ``continuity_err`` by
:mod:`harness.solver_health`. The cell gets a ``health`` field and may have
its verdict replaced. Two tiers:

* **Tier 1, the ceiling.** At most 1 % of steps not converging and at most
  1 % absolute routing continuity error, exactly. Every case without a pin is
  held to it, so a new case that is over fails (``FAIL``). A case's declared
  ``continuity_fail_pct`` replaces the 1 % continuity ceiling.
* **Tier 2, the pin.** A case already over a ceiling is pinned at its measured
  value, per platform and per engine, in
  ``data/solver_health_pins/<Platform>-<engine>.csv`` (``case``,
  ``pct_not_converging``, ``continuity_err``). It fails (``BASELINE-FAIL``)
  above its pin plus 0.1 points not converging or 0.05 points continuity, and
  grades ``XPASS`` below its pin by more than the same tolerance, which gates
  the night so the pin gets lowered. A half whose pin is under its ceiling is
  held to the ceiling.
* **Unpinned.** Over a ceiling on a platform and engine with no pin file
  (macOS has no nightly shard) grades ``UNAVAILABLE`` with ``health:
  unpinned``: not a pass, and it does not gate. On a platform in
  ``PINNED_PLATFORMS`` (Linux, Windows) a missing pin file is an error
  instead, so a renamed engine id or a deleted file cannot switch the gate off.
* **No figure.** A dynamic-wave run whose report has no
  convergence or continuity figure grades ``UNAVAILABLE`` with ``health:
  no_data``; it is never passed.

A case under ``gate: report`` never gates here either: a verdict that would gate
stays ``PASS``, and ``health`` and the note say what was found.

Pins are data, reviewed like code. Regenerate them from the score files of one
nightly run (all shards of one platform):

.. code-block:: console

   python tools/solver_health_pins.py <scores_nightly.json or folders> [--dry-run]

A pinned case with no figure in those scores keeps its pin, and a case under
``gate: report`` gets none. It prints every pin added, removed, lowered or raised against the file on
disk, pins both engines at the better value where they disagree, and refuses
to raise a pin, or to add one to a pin file that already exists, unless
``--allow-raise ISSUE`` names the issue that justifies it; the issue is written
into the file as a ``# <case>: <issue>`` comment.

Two exemptions and one expected failure:

* ``expected_high_continuity`` exempts the continuity half, as for the
  mass-balance badge.
* ``expected_not_converging`` exempts the non-convergence half and is excluded
  from the ``stability`` badge, counted there as ``n by design``. It is applied
  only to a case that already carries ``expected_high_continuity`` and is over
  1 % not converging.
* A known defect is an ``expected_failures`` entry with ``check:
  solver_health`` and the issue number as ``issue``. Its ``engine`` is ``'*'``
  (or absent) for every engine, or one engine id, in which case only that
  engine's cell is expected to fail, and the tool pins that engine at its own
  measured value, not the better engine's. The case grades
  ``XFAIL`` while it is over, ``XPASS`` once it is healthy, and
  ``BASELINE-FAIL`` if it gets worse than its pin. The entry does not touch the
  parity pair cells, and it cancels the two exemptions above, which would hide
  the defect.

Pair cells
----------

One per case and active comparison, from
:func:`harness.compare.compare_full`. Every subcatchment, node, link and
system variable that both files carry, pollutants included, is compared at
every reporting period, matched by name. A value passes when
``|a - b| <= atol + rtol * |a|``, with the pair's tolerances or the case's
``tolerances`` override. Two NaNs,
or two equal infinities, agree; any other non-finite pair fails. The verdict
is ``PASS`` when every value passes, ``FAIL`` otherwise, and ``ERROR`` when
the files are inconsistent: different element ids, different period counts,
a binary error code, no reporting periods, or different output dialects.

Then the gate applies: a ``FAIL`` under a ``report`` gate becomes
``BASELINE-PASS``, and an ``expected_failures`` entry without
``report_error`` or ``check`` turns the result into ``XFAIL``, or ``XPASS`` if
it passed.
The cell records the worst offender (variable, element, first period over
tolerance, largest relative difference) and the cell counts.

.. note::

   Two behaviors to know before a second comparison resolves:

   * A dialect difference (``swmm52`` against ``swmm53``) is recorded as a
     fault, so that comparison grades ``ERROR`` even though the shared
     variables are still compared. The declared ``swmm-5.2.4`` against
     ``swmm-5.3.0`` pair is such a comparison.
   * Pair cells have no ``solver``, so they share the key ``(case, None)``
     in :func:`~harness.scoring.save_cell`. With two active comparisons, the
     second pair cell replaces the first for each case. Today only one
     comparison resolves, so this does not arise yet.

:func:`harness.compare.compare` is a stricter, separate check used from the
command line: link flow, link depth and node depth must be bit-identical in
float32, the other variables within 1.5 float32 units in the last place, and
it also reports raw byte equality of the results section.

.. _grading-badges:

Badges
======

:func:`harness.scoring.badges` turns envelopes into shields.io endpoint
files (``{"schemaVersion": 1, "label", "message", "color"}``), one per badge:

.. list-table::
   :header-rows: 1
   :widths: 16 34 50

   * - Badge
     - Cells counted
     - Message and color
   * - ``verification``
     - Reference class ``analytic`` or ``manufactured``
     - ``passed/checked checked``; ``SKIP`` and ``UNAVAILABLE`` cells are left
       out of the ratio and disclosed as ``· n unchecked``. Red if any
       checked cell failed, yellow if all passed but some are unchecked,
       green otherwise, gray if none was checked.
   * - ``regression``
     - Every other cell
     - ``passing`` (green) or ``n failing`` (red), counting gating verdicts.
   * - ``parity``
     - Cells with ``max_rel`` (pair cells)
     - ``max rel`` of the worst cell (green), or ``fail`` (red) if any is
       gating.
   * - ``mass-balance``
     - Cells with ``continuity_err`` (run cells)
     - ``worst x.xx%`` by absolute value: green up to 1 %, yellow up to 5 %,
       red above. Cases tagged ``expected_high_continuity`` are left out and
       disclosed as ``· n by design``.
   * - ``stability``
     - Cells with ``pct_not_converging`` (run cells)
     - Share of cells at or below 1.0 % of steps not converging: green from
       99 %, yellow from 90 %, red below.
       Cases tagged ``expected_not_converging`` are left out and disclosed as
       ``· n by design``.
   * - ``excess-over-legacy``
     - Parity cases that ran on both openswmm-v6 and swmm-5.3.0
     - Runs where v6 is more than 1 percentage point worse than legacy in any
       continuity error or in steps not converging: ``none`` (green) or
       ``n runs`` (yellow). Never red, because the gate is parity.
   * - ``models``
     - None; the corpus size
     - Written only by the dashboard build.
   * - ``uk-2d-coverage``, ``uk-river-coverage``
     - The suites' ``coverage`` block
     - ``executed/requested requested · validation pending``; yellow when
       anything executed, gray otherwise.
   * - ``status``
     - Written when there are no cells at all
     - ``no results`` (red).

For example, the two-case sweep in :doc:`../get-started`, with the
manufactured suite, gives:

.. code-block:: text

   parity         max rel 0.0e+00              brightgreen
   regression     passing                      brightgreen
   mass balance   worst 0.01%                  brightgreen
   stability      0% stable                    red
   verification   6/6 checked · 11 unchecked   yellow
   models         1,419                        blue

The stability badge is red because EXTRAN example 1 reports 3.68 % of
routing steps not converging and ``test1`` 2.5 %, on both engines, above the
1.0 % line. Both models pass parity and conserve mass; the badge measures
convergence only.
