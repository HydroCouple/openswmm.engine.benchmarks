#!/usr/bin/env python3
"""Engine runs of the reactions suite: variants, measurement and grading.

For each case this module lists the variants to run (transport solver,
conduit count, cell size, reaction integrator), reads what the engine wrote,
and grades it against the committed ``reference.csv`` with the tolerances of
the case registry. The graders take plain numbers, not output files, so the
tests can feed them values built from the reference (must pass) and wrong
values (must fail) without an engine.

Verdicts: PASS / FAIL from a grader; ERROR when the engine fails on a graded
run, the output cannot be read, or the deck's hydraulics are not the uniform
flow the case needs; UNAVAILABLE when there is no executable.

What is read from the ``.out`` file is single precision (float32): a
concentration near 1 is known to about 6e-8. A sum limit below that
resolution is graded at the resolution (``sum_resolution``), and the cell
says so.
"""
from __future__ import annotations

import hashlib
import math
from pathlib import Path

import numpy as np

from . import cases as C
from . import decks

REFERENCE_CLASS = "analytic"
RUN_TIMEOUT_S = 120.0
#: Rounding of one float32 value below 1 as stored in the .out file.
FLOAT32_STEP = 2.0 ** -24
#: The uniform-flow velocity must hold to this fraction, or the cell is an
#: ERROR of the deck and not a result about transport.
VELOCITY_RTOL = 0.005

_CASE = {c.id: c for c in C.CASES}


def tolerance(case_id: str) -> dict:
    """The case's proposed limits, from the registry (never restated here)."""
    return dict(_CASE[case_id].tolerance)


def reference(case_id: str, cases_dir: Path | None = None) -> list[dict]:
    """Rows of the committed reference table as {column: value}."""
    path = (cases_dir or C.CASES_DIR) / case_id / "reference.csv"
    lines = [ln for ln in path.read_text(encoding="utf-8").splitlines()
             if ln.strip() and not ln.startswith("#")]
    cols = lines[0].split(",")
    return [dict(zip(cols, (float(v) for v in ln.split(",")))) for ln in lines[1:]]


def sum_resolution(n_terms: int) -> float:
    """Largest error float32 storage alone can put into a sum of n values <= 1."""
    return n_terms * FLOAT32_STEP


# ═══ variants ═══════════════════════════════════════════════════════════════
def _v(label: str, solver: str, **kw) -> dict:
    return {"label": label, "solver": solver, "extra": False, "note": "", "xfail": None, **kw}


# ═══ expected failures ══════════════════════════════════════════════════════
# A variant marked ``xfail=(kinds, reason)`` failed on the first engine run
# (2026-12-22) for a cause in the engine or in the mesh, set out in
# ENGINE_RUN_REPORT.md. Its cell is XFAIL when it fails in exactly those
# ways, FAIL when it fails in any other way, and XPASS when it passes. XPASS
# gates, so a mark is taken out when the cause is gone. No limit is loosened.
_X_STEP = ({"concentration"},
           "the mixing solver is first order in the routing step; over 20 conduits at a "
           "5 s step its error is 0.026 against the 20-tank columns and halves with the step")
_X_COARSE = ({"concentration"},
             "the default mesh is 4 cells of 250 m, which cannot hold the profile; at "
             "50 m and 10 m cells the concentration error is inside the limit")
_X_LIMITER = ({"mass_sum"},
              "on a mesh finer than the default the outlet cycles and A + B + C leaves 1 "
              "under the default MINMOD limiter; the other limiters hold the sum (first "
              "run's limiter study; cause in the engine not traced further)")
_X_PARCEL_CAP = ({"concentration"},
                 "at the default cap of 100 parcels the Lagrangian solver merges the newest "
                 "two parcels, so the water that leaves is of mixed age; with the cap at 500 "
                 "the error is 5e-5")
_X_STIFFEST = ({"stiffest_rung"},
               "at a rate-times-step of 1e6 the adaptive integrator reaches its substep cap, "
               "leaves the state unreacted and reports no error; every rung up to 1e5 is met")
_X_AGE_COARSE = ({"age"},
                 "62.5 m cells smear the front of the initial water beyond the excluded "
                 "band; at 12.5 m cells the error is inside the limit")
_X_AGE_STEP = ({"age", "steady"},
               "the mixing solver reads one routing step high per conduit, so 20 conduits "
               "at 5 s add 0.028 h; the 4-conduit variants are inside the limit")


def failure_kinds(case: str, cell: dict) -> set[str]:
    """The ways a graded cell failed, in the words the xfail marks use."""
    if case == "chain-plug-flow":
        return ({"concentration"} if not cell["concentration_ok"] else set()) | \
               ({"mass_sum"} if not cell["mass_sum_ok"] else set())
    if case == "reversible-equilibrium-stiff":
        bad = [r["rate_times_step"] for r in cell["rungs"] if r["graded"] and not r["ok"]]
        if not bad:
            return set()
        return {"stiffest_rung"} if bad == [max(C.RV_LADDER)] else {"other_rungs"}
    if case == "water-age-conduit":
        return ({"age"} if not cell["max_abs_error"] <= cell["tolerance"] else set()) | \
               ({"steady"} if not cell["steady_error"] <= cell["steady_tolerance"] else set())
    return {"unclassified"}


def apply_expected_failure(case: str, v: dict, cell: dict) -> dict:
    """XFAIL / XPASS for a variant with an ``xfail`` mark; see the block above."""
    if not v.get("xfail") or cell.get("verdict") not in ("PASS", "FAIL"):
        return cell
    kinds, reason = v["xfail"]
    if cell["verdict"] == "PASS":
        cell.update(verdict="XPASS", note=f"expected to fail ({reason}) and passed")
    else:
        seen = failure_kinds(case, cell)
        if seen and seen <= set(kinds):
            cell.update(verdict="XFAIL", note=f"XFAIL: {reason}")
        else:
            cell["note"] = (f"failed on {sorted(seen)}, not only on the expected "
                            f"{sorted(kinds)}: not an expected failure")
    return cell


#: chain-plug-flow. ``columns`` is the suffix of the reference columns the
#: variant is graded against; ``limit`` the tolerance key.
CHAIN_VARIANTS = [
    _v("LEGACY", "LEGACY", n=1, columns="1_tank", limit="c_frac_of_inlet",
       note="one conduit: one completely mixed cell, graded against the 1-tank columns"),
    _v("LEGACY/5-conduits", "LEGACY", n=5, columns="5_tanks", limit="c_frac_of_inlet",
       extra=True, note="extra: channel split into 5 conduits, against the 5-tank columns"),
    _v("LEGACY/20-conduits", "LEGACY", n=20, columns="20_tanks", limit="c_frac_of_inlet",
       extra=True, xfail=_X_STEP,
       note="extra: channel split into 20 conduits, against the 20-tank columns"),
    _v("EULERIAN_ARD", "EULERIAN_ARD", n=1, columns="plug", limit="c_frac_of_inlet_eulerian",
       xfail=_X_COARSE,
       note="one conduit, the engine's default mesh of 4 cells (250 m), against plug flow"),
    _v("EULERIAN_ARD/dx=50m", "EULERIAN_ARD", n=1, columns="plug",
       limit="c_frac_of_inlet_eulerian", target_dx_m=50.0, extra=True, xfail=_X_LIMITER,
       note="extra: TARGET_DX 50 m (20 cells), against plug flow"),
    _v("EULERIAN_ARD/dx=10m", "EULERIAN_ARD", n=1, columns="plug",
       limit="c_frac_of_inlet_eulerian", target_dx_m=10.0, extra=True, xfail=_X_LIMITER,
       note="extra: TARGET_DX 10 m (100 cells), against plug flow"),
    _v("LAGRANGIAN", "LAGRANGIAN", n=1, columns="plug", limit="c_frac_of_inlet",
       xfail=_X_PARCEL_CAP,
       note="one conduit, default parcel cap (MAX_SEGMENTS_PER_LINK 100), against plug flow"),
    _v("LAGRANGIAN/max-segments=500", "LAGRANGIAN", n=1, columns="plug",
       limit="c_frac_of_inlet", options=("MAX_SEGMENTS_PER_LINK 500",), extra=True,
       note="extra: parcel cap raised above travel time / routing step (400), against plug flow"),
]
#: Trailing part of the run over which the outlet is read: two travel times.
CHAIN_WINDOW_S = 2.0 * C.CH_TAU

#: reversible-equilibrium-stiff: every integrator on every transport solver,
#: and the equilibrium form.
REVERSIBLE_VARIANTS = (
    [_v(f"{s}/{i}", s, integrator=i, form="rate", xfail=None if i == "EUL" else _X_STIFFEST)
     for s in C.SOLVERS for i in C.INTEGRATORS]
    + [_v(f"{s}/EQUIL-form", s, integrator="RK5", form="equil",
          note="A by an EQUIL residual, B by a FORMULA, conserved total as a third species")
       for s in C.SOLVERS])
#: Explicit Euler is graded only up to this rate-times-step (case tolerance),
#: and there against its own recurrence, not against the exact solution.
EULER_GRADED_MAX = 0.1
REVERSIBLE_ELEMENTS = ("Tank", "Pipe")

AGE_TANK_VARIANTS = [
    _v(f"{s}/{name.replace('_', '-')}", s, set=name, inflow_age_h=a_in, initial_age_h=a0)
    for s in C.SOLVERS for name, a_in, a0 in C.AT_SETS]
#: The tank run is carried this far beyond the 12 h table to read the steady age.
AGE_TANK_END_S = 48.0 * C.HOUR

AGE_CONDUIT_INFLOWS = (("fresh-inflow", 0.0), ("aged-inflow", C.AC_AIN_H))


def _age_conduit_variants() -> list[dict]:
    out = []
    for tag, a_in in AGE_CONDUIT_INFLOWS:
        tanks = "age_4_tanks_h" if a_in == 0.0 else "age_4_tanks_aged_inflow_h"
        plug = "age_plug_h" if a_in == 0.0 else "age_plug_aged_inflow_h"
        out += [
            _v(f"LEGACY/{tag}", "LEGACY", n=4, column=tanks, inflow_age_h=a_in,
               note="4 conduits: 4 mixed cells, against the 4-tank column"),
            _v(f"EULERIAN_ARD/{tag}", "EULERIAN_ARD", n=4, column=plug, inflow_age_h=a_in,
               xfail=_X_AGE_COARSE if a_in else None,
               note="4 conduits of 4 cells (62.5 m), against plug flow"),
            _v(f"LAGRANGIAN/{tag}", "LAGRANGIAN", n=4, column=plug, inflow_age_h=a_in,
               note="4 conduits, parcels of one routing step (2.5 m), against plug flow"),
        ]
    out.append(_v("LEGACY/20-conduits/fresh-inflow", "LEGACY", n=20, column="age_20_tanks_h",
                  inflow_age_h=0.0, extra=True, xfail=_X_AGE_STEP,
                  note="extra: 20 conduits, against the 20-tank column"))
    out.append(_v("EULERIAN_ARD/dx=12.5m/aged-inflow", "EULERIAN_ARD", n=4,
                  column="age_plug_aged_inflow_h", inflow_age_h=C.AC_AIN_H,
                  target_dx_m=12.5, extra=True,
                  note="extra: TARGET_DX 12.5 m (20 cells per conduit), against plug flow"))
    return out


AGE_CONDUIT_VARIANTS = _age_conduit_variants()

CASE_VARIANTS = {
    "chain-plug-flow": CHAIN_VARIANTS,
    "reversible-equilibrium-stiff": REVERSIBLE_VARIANTS,
    "water-age-tank": AGE_TANK_VARIANTS,
    "water-age-conduit": AGE_CONDUIT_VARIANTS,
}


def cell_keys() -> list[tuple[str, str]]:
    """(case, solver label) of every engine cell, in run order."""
    return [(case, v["label"]) for case, vs in CASE_VARIANTS.items() for v in vs]


# ═══ graders (pure: numbers in, metrics and verdict out) ════════════════════
def _finite(*values) -> bool:
    return all(np.all(np.isfinite(np.asarray(v, dtype=float))) for v in values)


def grade_chain(measured: list[dict], ref_rows: list[dict], columns: str,
                limit: float, sum_limit: float) -> dict:
    """chain-plug-flow: outlet A, B, C against one representation's columns.

    ``measured``: one entry per reference row, {"k1_tau", "k2_tau", "a", "b",
    "c"} with the outlet series over the trailing window (inlet A = 1). The
    error of a species is the largest over the window, so an outlet that
    never settles is graded on its worst value, not on where the run stopped.
    """
    if len(measured) != len(ref_rows):
        raise ValueError(f"{len(measured)} measured rows for {len(ref_rows)} reference rows")
    rows, worst, worst_sum, worst_range = [], 0.0, 0.0, 0.0
    for m, r in zip(measured, ref_rows):
        if (m["k1_tau"], m["k2_tau"]) != (r["k1_tau"], r["k2_tau"]):
            raise ValueError("measured rows are not in the reference order")
        series = {s: np.atleast_1d(np.asarray(m[s], dtype=float)) for s in "abc"}
        if not _finite(*series.values()):
            raise ValueError("non-finite outlet concentration")
        err = {s: float(np.max(np.abs(series[s] - r[f"{s}_{columns}"]))) for s in "abc"}
        total = series["a"] + series["b"] + series["c"]
        sum_err = float(np.max(np.abs(total - 1.0)))
        spread = max(float(np.ptp(series[s])) for s in "abc")
        rows.append({"k1_tau": r["k1_tau"], "k2_tau": r["k2_tau"],
                     **{f"err_{s}": err[s] for s in "abc"},
                     **{f"final_{s}": float(series[s][-1]) for s in "abc"},
                     "sum_error": sum_err, "outlet_range": spread})
        worst = max(worst, *err.values())
        worst_sum = max(worst_sum, sum_err)
        worst_range = max(worst_range, spread)
    ok_c, ok_sum = worst <= limit, worst_sum <= sum_limit
    return {"verdict": "PASS" if ok_c and ok_sum else "FAIL",
            "max_abs_error": worst, "tolerance": limit,
            "max_mass_sum_error": worst_sum, "mass_sum_tolerance": sum_limit,
            "max_outlet_range": worst_range,
            "concentration_ok": ok_c, "mass_sum_ok": ok_sum, "rows": rows}


def grade_reversible(measured: dict, ref_rows: list[dict], form: str, integrator: str,
                     tol: dict) -> dict:
    """reversible-equilibrium-stiff: A after 1, 10 and 100 steps at every rung.

    ``measured``: {rate_times_step: {"error": text} or {element: {"a": [3],
    "b": [3]}}} with the values after 1, 10 and 100 steps. For the
    equilibrium form the reference at every step is the equilibrium. Explicit
    Euler is graded up to a rate-times-step of 0.1 only, and there against
    the explicit Euler columns (one step per quality step) within
    ``explicit_euler_abs``; its distance from the exact solution is recorded
    as ``abs_error_vs_exact``. Its other rungs are recorded against the exact
    solution. A rung on which the engine failed counts against the verdict
    only if it is graded.
    """
    euler = form == "rate" and integrator == "EUL"
    limit = (tol["equil_form_abs"] if form == "equil" else
             tol["explicit_euler_abs"] if euler else tol["a_abs"])
    sum_limit = max(tol["sum_frac"], sum_resolution(2))
    total0 = C.RV_A0 + C.RV_B0
    rungs, met = [], []
    failed_graded, engine_error = False, False
    for r in ref_rows:
        s = r["rate_times_step"]
        graded = not (euler and s > EULER_GRADED_MAX)
        m = measured.get(s)
        row = {"rate_times_step": s, "graded": graded}
        columns = "a_explicit_euler" if euler and graded else "a_after"
        if euler:
            row["reference"] = "explicit Euler" if graded else "exact (recorded only)"
        row_limit = limit if graded or not euler else tol["a_abs"]
        if m is None or "error" in m:
            row.update(ok=False, engine_error=(m or {}).get("error", "no result"))
            if graded:
                engine_error = True
        else:
            ref = ([r["a_equilibrium"]] * 3 if form == "equil" else
                   [r[f"{columns}_{n}_step{'s' if n > 1 else ''}"] for n in C.RV_STEPS])
            exact = [r[f"a_after_{n}_step{'s' if n > 1 else ''}"] for n in C.RV_STEPS]
            a_err = sum_err = lowest = exact_err = 0.0
            finite = True
            for values in m.values():
                a, b = np.asarray(values["a"], float), np.asarray(values["b"], float)
                if not _finite(a, b):
                    finite = False
                    continue
                a_err = max(a_err, float(np.max(np.abs(a - np.asarray(ref))) / total0))
                exact_err = max(exact_err, float(np.max(np.abs(a - np.asarray(exact))) / total0))
                sum_err = max(sum_err, float(np.max(np.abs(a + b - total0)) / total0))
                lowest = min(lowest, float(a.min()), float(b.min()))
            ok = finite and a_err <= row_limit and sum_err <= sum_limit and lowest >= 0.0
            if euler and graded:
                row["abs_error_vs_exact"] = exact_err if finite else None
            row.update(ok=ok, a_abs_error=a_err if finite else None,
                       sum_error=sum_err if finite else None,
                       lowest_concentration=lowest if finite else None, finite=finite)
            if graded and not ok:
                failed_graded = True
        rungs.append(row)
        met.append(row["ok"])
    highest = None
    for r, ok in zip(rungs, met):       # contiguous from the slow end
        if not ok:
            break
        highest = r["rate_times_step"]
    graded_rows = [r for r in rungs if r["graded"] and "a_abs_error" in r
                   and r["a_abs_error"] is not None]
    cell = {}
    if euler:
        cell["reference"] = "explicit Euler, one step per quality step"
        cell["max_deviation_from_explicit_euler"] = _euler_deviation(measured, ref_rows)
        cell["max_abs_error_vs_exact"] = max(
            (r["abs_error_vs_exact"] for r in rungs if r.get("abs_error_vs_exact") is not None),
            default=None)
    cell.update({"max_abs_error": max((r["a_abs_error"] for r in graded_rows), default=None),
            "tolerance": limit,
            "max_sum_error": max((r["sum_error"] for r in graded_rows), default=None),
            "sum_tolerance": tol["sum_frac"], "sum_limit_applied": sum_limit,
            "highest_rung_met": highest,
            "graded_rungs": sum(1 for r in rungs if r["graded"]),
            "rungs": rungs})
    cell["verdict"] = "ERROR" if engine_error else "FAIL" if failed_graded else "PASS"
    return cell


def _euler_deviation(measured: dict, ref_rows: list[dict]) -> float | None:
    """Largest gap between measured A and explicit Euler with one step per
    routing step, A_n = A_eq + (A0 - A_eq) (1 - s)^n, over the rungs where
    that sequence stays non-negative (s <= 1). It covers one rung more than the
    graded ones (s = 1) and does not itself enter the verdict."""
    from . import references as R
    worst = None
    for r in ref_rows:
        s, m = r["rate_times_step"], measured.get(r["rate_times_step"])
        if s > 1.0 or m is None or "error" in m:
            continue
        euler = [R.reversible_explicit_euler(n, s, C.RV_A0, r["a_equilibrium"]) for n in C.RV_STEPS]
        for values in m.values():
            a = np.asarray(values["a"], float)
            if _finite(a):
                worst = max(worst or 0.0, float(np.max(np.abs(a - np.asarray(euler)))))
    return worst


def grade_age_tank(times_h, ages_h, ref_rows: list[dict], column: str,
                   steady_measured_h: float, steady_reference_h: float, tol: dict) -> dict:
    """water-age-tank: age history against the table, and the steady age.

    ``times_h`` / ``ages_h``: the engine's report times and node ages. Every
    reference row with t > 0 must have a report at its time; the row at t = 0
    is the deck's initial state and is not an output.
    """
    times = np.asarray(times_h, float)
    ages = np.asarray(ages_h, float)
    if not _finite(times, ages, steady_measured_h):
        raise ValueError("non-finite age")
    worst, at, n = 0.0, None, 0
    for r in ref_rows:
        if r["t_h"] <= 0.0:
            continue
        i = int(np.argmin(np.abs(times - r["t_h"])))
        if abs(times[i] - r["t_h"]) > 1e-6:
            raise ValueError(f"no report at t = {r['t_h']} h")
        e = abs(float(ages[i]) - r[column])
        n += 1
        if e > worst:
            worst, at = e, r["t_h"]
    steady = abs(steady_measured_h - steady_reference_h)
    ok = worst <= tol["age_abs_h"] and steady <= tol["steady_abs_h"]
    return {"verdict": "PASS" if ok else "FAIL", "max_abs_error": worst,
            "max_abs_error_at_h": at, "tolerance": tol["age_abs_h"],
            "steady_error": steady, "steady_tolerance": tol["steady_abs_h"],
            "steady_measured_h": float(steady_measured_h), "points": n}


def grade_age_conduit(measured: dict, ref_rows: list[dict], column: str,
                      exclusion_m: float | None, inflow_age_h: float, tol: dict) -> dict:
    """water-age-conduit: node ages at the tabulated times, and the steady profile.

    ``measured``: {(t_s, x_m): age in hours}. With ``exclusion_m`` (plug-flow
    columns) a point within that distance of the front of the initial water,
    |x - u t| <= exclusion_m, is recorded but not graded. The steady profile
    is the last tabulated time against inflow age + x / u.
    """
    worst, at, graded, excluded, front_worst = 0.0, None, 0, 0, 0.0
    t_last = max(r["t_s"] for r in ref_rows)
    steady = 0.0
    for r in ref_rows:
        key = (r["t_s"], r["x_m"])
        if key not in measured:
            raise ValueError(f"no measurement at t = {key[0]} s, x = {key[1]} m")
        value = float(measured[key])
        if not math.isfinite(value):
            raise ValueError("non-finite age")
        e = abs(value - r[column])
        if exclusion_m is not None and abs(r["x_m"] - C.AC_U * r["t_s"]) <= exclusion_m:
            excluded += 1
            front_worst = max(front_worst, e)
        else:
            graded += 1
            if e > worst:
                worst, at = e, key
        if r["t_s"] == t_last:
            steady = max(steady, abs(value - (inflow_age_h + r["x_m"] / C.AC_U / C.HOUR)))
    ok = worst <= tol["age_abs_h"] and steady <= tol["steady_abs_h"]
    return {"verdict": "PASS" if ok else "FAIL", "max_abs_error": worst,
            "max_abs_error_at": list(at) if at else None, "tolerance": tol["age_abs_h"],
            "steady_error": steady, "steady_tolerance": tol["steady_abs_h"],
            "points_graded": graded, "points_near_front_not_graded": excluded,
            "max_error_near_front": front_worst, "front_exclusion_m": exclusion_m}


# ═══ measurement ════════════════════════════════════════════════════════════
# Each ``measure_*`` takes an opened output (``harness.readers.Out``, or
# anything with its ``node_series`` / ``link_series`` / ``datetimes``), so the
# tests can hand it a synthetic one. Species columns follow the six standard
# node variables and the five standard link variables, in the order of
# ``pollut_ids``; water age is reported in hours.
NODE_SPECIES, LINK_SPECIES = 6, 5
LINK_FLOW, LINK_VELOCITY, NODE_VOLUME = 0, 2, 2


def open_output(out_path: Path):
    from harness.readers import Out
    return Out(out_path)


def _check(data, species: list[str]) -> None:
    if data.err_code or not data.n_periods:
        raise ValueError("invalid or empty output file")
    if data.flow_units != "CMS":
        raise ValueError(f"output flow units are {data.flow_units}, not CMS")
    if list(data.pollut_ids) != species:
        raise ValueError(f"output species are {list(data.pollut_ids)}, expected {species}")


def _seconds(data) -> np.ndarray:
    """Report times in seconds from the start of the run."""
    step = (data.datetimes()[1] - data.datetimes()[0]) * 86400.0 if data.n_periods > 1 else 0.0
    return np.round(step) * np.arange(1, data.n_periods + 1)


def _velocity_deviation(data, links: list[str], velocity: float, last: int) -> float:
    return max(float(np.max(np.abs(data.link_series(k, LINK_VELOCITY)[-last:] / velocity - 1.0)))
               for k in links)


def measure_chain(data, n: int) -> dict:
    """Outlet (outfall node) A, B, C over the trailing window."""
    _check(data, ["A", "B", "C"])
    t = _seconds(data)
    window = t >= t[-1] - CHAIN_WINDOW_S - 1e-6
    outlet = f"N{n}"
    m = {s: data.node_series(outlet, NODE_SPECIES + i)[window] for i, s in enumerate("abc")}
    m["velocity_dev"] = _velocity_deviation(data, [f"C{i + 1}" for i in range(n)], C.CH_U,
                                            int(window.sum()))
    return m


def measure_reversible(data, form: str) -> dict:
    """A and B after 1, 10 and 100 steps, in the storage node and in the conduit."""
    _check(data, ["A", "B"] if form == "rate" else ["A", "B", "TOT"])
    if data.n_periods != decks.REVERSIBLE_STEPS:
        raise ValueError(f"{data.n_periods} report periods, expected {decks.REVERSIBLE_STEPS}")
    if float(np.max(np.abs(data.link_series("Pipe", LINK_FLOW)))) > 1e-6:
        raise ValueError("the pool is not still: flow in Pipe")
    idx = [n - 1 for n in C.RV_STEPS]
    return {"Tank": {"a": data.node_series("Tank", NODE_SPECIES)[idx],
                     "b": data.node_series("Tank", NODE_SPECIES + 1)[idx]},
            "Pipe": {"a": data.link_series("Pipe", LINK_SPECIES)[idx],
                     "b": data.link_series("Pipe", LINK_SPECIES + 1)[idx]}}


def measure_age_tank(data) -> dict:
    """Age in the tank at every report, and at the end of the run."""
    _check(data, ["__WATER_AGE__"])
    volume = data.node_series("Tank", NODE_VOLUME)
    if float(np.max(np.abs(volume / decks.TANK_VOLUME_M3 - 1.0))) > VELOCITY_RTOL:
        raise ValueError("tank volume is not constant")
    age = data.node_series("Tank", NODE_SPECIES)
    return {"t_h": _seconds(data) / C.HOUR, "age_h": age, "steady_h": float(age[-1])}


def measure_age_conduit(data, n: int) -> dict:
    """Age at the nodes 250, 500, 750 and 1000 m from the inlet, at the tabulated times."""
    _check(data, ["__WATER_AGE__"])
    t = _seconds(data)
    ages = {}
    for x in C.AC_X:
        node = f"N{round(x / C.AC_L * n)}"
        series = data.node_series(node, NODE_SPECIES)
        for ts in C.AC_TIMES:
            i = int(np.argmin(np.abs(t - ts)))
            if abs(t[i] - ts) > 1e-6:
                raise ValueError(f"no report at t = {ts} s")
            ages[(ts, x)] = float(series[i])
    return {"ages": ages,
            "velocity_dev": _velocity_deviation(data, [f"C{i + 1}" for i in range(n)],
                                                C.AC_U, max(1, data.n_periods // 2))}


# ═══ running ════════════════════════════════════════════════════════════════
def _run(exe: Path, folder: Path, files: dict) -> dict:
    """Write one deck and run it. Returns the harness runner's result plus paths."""
    from harness import runner
    decks.write(folder, files)
    inp = next(folder / n for n in files if n.endswith(".inp"))
    rpt, out = inp.with_suffix(".rpt"), inp.with_suffix(".out")
    res = runner.run(exe, inp.resolve(), rpt.resolve(), out.resolve(), cwd=folder,
                     timeout=RUN_TIMEOUT_S)
    res.update(out=out, rpt=rpt)
    if res["ok"] and not out.exists():
        res.update(ok=False, stderr="engine exited 0 but wrote no output file")
    if not res["ok"] and res["launched"]:
        res["stderr"] = (res["stderr"] or _report_error(rpt)
                         or f"engine exit code {res['returncode']}")
    return res


def _report_error(rpt: Path) -> str:
    """First error line of a report file (what the engine said went wrong)."""
    if not rpt.exists():
        return ""
    for line in rpt.read_text(encoding="utf-8", errors="replace").splitlines():
        if "ERROR" in line.upper():
            return line.strip()[:300]
    return ""


def _report_lines(rpt: Path, starts_with: str) -> list[str]:
    """Distinct report-file lines that start with a given text (engine messages)."""
    if not rpt.exists():
        return []
    seen = []
    for line in rpt.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if line.startswith(starts_with) and line[:200] not in seen:
            seen.append(line[:200])
    return seen


def _sha(parts: list[dict]) -> str:
    h = hashlib.sha256()
    for files in parts:
        for name in sorted(files):
            h.update(name.encode("utf-8") + b"\0" + files[name].encode("utf-8") + b"\0")
    return h.hexdigest()


class _EngineFailed(Exception):
    def __init__(self, result: dict):
        super().__init__(result["stderr"])
        self.launched = result["launched"]


def _must(result: dict) -> dict:
    if not result["ok"]:
        raise _EngineFailed(result)
    return result


def _slug(text: str) -> str:
    return "".join(ch if ch.isalnum() or ch in "-_." else "_" for ch in text)


def _step(v: dict) -> float:
    """Routing step of a channel variant (the step study overrides the default)."""
    return v.get("routing_step_s", decks.CHANNEL_ROUTING_STEP_S)


def run_chain(exe: Path, folder: Path, v: dict) -> dict:
    ref = reference("chain-plug-flow")
    tol = tolerance("chain-plug-flow")
    measured, all_files, vdev = [], [], 0.0
    for r in ref:
        files = decks.chain_deck(r["k1_tau"], r["k2_tau"], v["solver"], v["n"],
                                 v.get("target_dx_m"), _step(v), v.get("options", ()),
                                 v.get("ard_options", ()))
        all_files.append(files)
        sub = folder / _slug(f"k1tau_{r['k1_tau']:g}_k2tau_{r['k2_tau']:g}")
        res = _must(_run(exe, sub, files))
        m = measure_chain(open_output(res["out"]), v["n"])
        vdev = max(vdev, m.pop("velocity_dev"))
        measured.append({"k1_tau": r["k1_tau"], "k2_tau": r["k2_tau"], **m})
    cell = grade_chain(measured, ref, v["columns"], tol[v["limit"]], tol["mass_sum_frac"])
    cell.update(reference_columns=v["columns"], runs=len(ref), velocity_deviation=vdev,
                routing_step_s=_step(v), input_sha256=_sha(all_files))
    return _hydraulics(cell, vdev)


def run_reversible(exe: Path, folder: Path, v: dict) -> dict:
    ref = reference("reversible-equilibrium-stiff")
    measured, all_files, messages = {}, [], {}
    for r in ref:
        s = r["rate_times_step"]
        files = decks.reversible_deck(s, v["integrator"], v["solver"], v["form"])
        all_files.append(files)
        res = _run(exe, folder / _slug(f"rate_x_step_{s:g}"), files)
        if not res["launched"]:
            raise _EngineFailed(res)
        if not res["ok"]:
            measured[s] = {"error": res["stderr"][:300]}
            continue
        try:
            measured[s] = measure_reversible(open_output(res["out"]), v["form"])
        except (ValueError, KeyError, IndexError, OSError) as exc:
            measured[s] = {"error": f"output: {exc}"}
        messages[s] = _report_lines(res["rpt"], "Reaction step")
    cell = grade_reversible(measured, ref, v["form"], v["integrator"],
                            tolerance("reversible-equilibrium-stiff"))
    for row in cell["rungs"]:
        if messages.get(row["rate_times_step"]):
            row["engine_report"] = messages[row["rate_times_step"]]
    cell.update(runs=len(ref), routing_step_s=C.RV_DT, input_sha256=_sha(all_files))
    return cell


def run_age_tank(exe: Path, folder: Path, v: dict) -> dict:
    ref = reference("water-age-tank")
    step = v.get("routing_step_s", decks.TANK_ROUTING_STEP_S)
    files = decks.age_tank_deck(v["inflow_age_h"], v["initial_age_h"], v["solver"], step,
                                end_s=AGE_TANK_END_S)
    m = measure_age_tank(open_output(_must(_run(exe, folder, files))["out"]))
    cell = grade_age_tank(m["t_h"], m["age_h"], ref, f"age_{v['set']}_h", m["steady_h"],
                          v["inflow_age_h"] + C.AT_TAU_H, tolerance("water-age-tank"))
    cell.update(runs=1, routing_step_s=step,
                steady_read_at_h=AGE_TANK_END_S / C.HOUR, input_sha256=_sha([files]))
    return cell


def front_exclusion_m(v: dict) -> float | None:
    """Half-width of the ungraded band around the front, for plug-flow columns."""
    if v["solver"] == "LEGACY":
        return None
    if v["solver"] == "EULERIAN_ARD":
        cell = v.get("target_dx_m") or C.AC_L / v["n"] / decks.ARD_DEFAULT_CELLS
        return 2.0 * cell
    return 2.0 * C.AC_U * _step(v)      # two parcel lengths


def run_age_conduit(exe: Path, folder: Path, v: dict) -> dict:
    ref = reference("water-age-conduit")
    files = decks.age_conduit_deck(v["inflow_age_h"], v["solver"], v["n"],
                                   v.get("target_dx_m"), _step(v))
    m = measure_age_conduit(open_output(_must(_run(exe, folder, files))["out"]), v["n"])
    cell = grade_age_conduit(m["ages"], ref, v["column"], front_exclusion_m(v),
                             v["inflow_age_h"], tolerance("water-age-conduit"))
    cell.update(reference_column=v["column"], runs=1, velocity_deviation=m["velocity_dev"],
                routing_step_s=_step(v), input_sha256=_sha([files]))
    return _hydraulics(cell, m["velocity_dev"])


def _hydraulics(cell: dict, velocity_dev: float) -> dict:
    if velocity_dev > VELOCITY_RTOL:
        cell.update(verdict="ERROR",
                    note=f"deck hydraulics: velocity off uniform by {velocity_dev:.3g}")
    return cell


RUNNERS = {
    "chain-plug-flow": run_chain,
    "reversible-equilibrium-stiff": run_reversible,
    "water-age-tank": run_age_tank,
    "water-age-conduit": run_age_conduit,
}


def engine_version(exe: Path | None) -> str | None:
    """What ``<exe> --version`` prints, or None."""
    import subprocess
    from harness import engines
    if not engines.available(exe):
        return None
    try:
        res = subprocess.run([str(exe), "--version"], capture_output=True, text=True,
                             timeout=30, env=engines.env())
    except (OSError, subprocess.SubprocessError):
        return None
    return res.stdout.strip().splitlines()[0] if res.stdout.strip() else None


def base_cell(case: str, v: dict) -> dict:
    cell = {"case": case, "solver": v["label"], "reference_class": REFERENCE_CLASS,
            "quality_solver": v["solver"], "extra_variant": v["extra"]}
    if v["note"]:
        cell["variant"] = v["note"]
    return cell


def run_cell(exe: Path | None, results_dir: Path, case: str, v: dict) -> dict:
    """One graded cell; UNAVAILABLE without an executable."""
    from harness import engines
    cell = base_cell(case, v)
    if not engines.available(exe):
        return {**cell, "verdict": "UNAVAILABLE", "note": "OpenSWMM 6 executable missing"}
    folder = Path(results_dir) / case / _slug(v["label"])
    try:
        cell.update(RUNNERS[case](Path(exe), folder, v))
        apply_expected_failure(case, v, cell)
    except _EngineFailed as exc:
        cell.update(verdict="ERROR" if exc.launched else "UNAVAILABLE", note=str(exc)[:300])
    except (ValueError, KeyError, IndexError, OSError) as exc:
        cell.update(verdict="ERROR", note=f"{type(exc).__name__}: {exc}"[:300])
    return cell
