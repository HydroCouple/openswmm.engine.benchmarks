#!/usr/bin/env python3
"""Engine runs of the heat cases: build a deck, run it, grade it, one cell each.

``variants()`` lists every cell of the suite, whether or not an engine is
present, so that a run without an engine reports the same cells as
UNAVAILABLE (or SKIP where no input file can express the variant). A cell is
named ``<case id>/<variant>`` with the transport solver in the solver column.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import numpy as np

from . import cases as C
from . import decks, grade

TIMEOUT = 600.0                  # seconds per engine run
TEMPERATURE = "__TEMPERATURE__"  # the reserved species, a pollutant column
NO_SOLVER = "porous-ground"      # the mesh aquifer has no QUALITY_SOLVER
START_SERIAL = (decks.START - _dt.datetime(1899, 12, 30)).days

NOTE_POND = ("storage node with vertical sides, 1 m of water, no inflow or "
             "outflow; deck in US units")
NOTE_TWO_BODY = ("verdict is for the water temperature; the engine does not "
                 "write the bed temperature, so the bed column and the energy "
                 "closure are not graded (implied_bed_* is a diagnostic)")
NOTE_DAILY = ("bed response INFERRED from the heat balance of the water in a "
              "through-flow reach: the engine does not write the bed "
              "temperature. Water made sinusoidal by two inflows of constant "
              "temperature with opposed flows")
NOTE_DAILY_SOLVER = ("not run: the inference needs one mixed body of water "
                     "per conduit. This solver resolves the reach along its "
                     "length, and the engine does not write the bed "
                     "temperature")
NOTE_GROUND = ("experimental engine model; saturated column, 1 cm layers, "
               "diffusivity set through the grain conductivity by the "
               "engine's arithmetic mixing rule")


@dataclass(frozen=True)
class Variant:
    case: str                    # cell name: <case id>/<variant>
    case_id: str
    solver: str
    run: Callable | None         # (exe, folder, shared) -> cell fields
    note: str = ""               # why it is not run, when run is None


def _seconds(datetimes) -> np.ndarray:
    """Whole seconds since the deck's start, from SWMM serial dates."""
    return np.round((np.asarray(datetimes) - START_SERIAL) * 86400.0)


def _execute(exe: Path, deck: decks.Deck, folder: Path) -> dict:
    """Write and run one deck. Returns the runner's result plus paths."""
    from harness import runner
    inp = deck.write(folder)
    rpt, out = inp.with_suffix(".rpt"), inp.with_suffix(".out")
    sha = hashlib.sha256()
    for name in sorted(deck.files):
        sha.update(deck.files[name].encode("utf-8"))
    result = runner.run(exe, inp.resolve(), rpt.resolve(), out.resolve(),
                        cwd=folder, timeout=TIMEOUT)
    result.update(out=out, folder=folder, input_sha256=sha.hexdigest())
    return result


def _failed(result: dict) -> dict | None:
    if result["ok"]:
        return None
    return {"verdict": "ERROR" if result["launched"] else "UNAVAILABLE",
            "note": (result["stderr"] or result["stdout"][-300:]).strip()[:300],
            "input_sha256": result["input_sha256"]}


def _out(result: dict):
    from harness.readers import Out
    data = Out(result["out"])
    if data.err_code or not data.n_periods:
        raise ValueError("the engine output is empty or carries an error code")
    if TEMPERATURE not in data.pollut_ids:
        raise ValueError(f"no {TEMPERATURE} column in the engine output")
    return data, data.pollut_ids.index(TEMPERATURE)


def _graded(result: dict, deck: decks.Deck, metrics: dict, note: str) -> dict:
    cell = dict(metrics)
    cell["note"] = "; ".join(n for n in (note, cell.pop("note", "")) if n)
    cell.update(routing_step_s=deck.meta["routing_step_s"], wall_s=round(result["wall"], 2),
                input_sha256=result["input_sha256"])
    return cell


# ── runners ─────────────────────────────────────────────────────────────────
def _run_pond(forcing: str, solver: str, step: float):
    def run(exe, folder, shared):
        deck = decks.pond(forcing, solver, step)
        result = _execute(exe, deck, folder)
        if (bad := _failed(result)):
            return bad
        data, col = _out(result)
        t_h = _seconds(data.datetimes()) / 3600.0
        temp = data.node_series(deck.meta["node"], 6 + col)
        return _graded(result, deck, grade.grade_pond(t_h, temp, forcing), NOTE_POND)
    return run


def _run_two_body(v_hyp: float, solver: str, step: float):
    def run(exe, folder, shared):
        deck = decks.two_body(v_hyp, solver, step)
        result = _execute(exe, deck, folder)
        if (bad := _failed(result)):
            return bad
        data, col = _out(result)
        link = deck.meta["link"]
        t_h = _seconds(data.datetimes()) / 3600.0
        temp = data.link_series(link, 5 + col)
        depth = float(np.mean(data.link_series(link, 1))) * decks.FT
        volume = float(np.mean(data.link_series(link, 3))) * decks.CFS
        radius = volume / ((decks.BED_WIDTH + 2.0 * depth) * decks.BED_LENGTH)
        metrics = grade.grade_two_body(t_h, temp, v_hyp, radius)
        metrics["hydraulic_radius_m"] = radius
        metrics["max_abs_flow_m3_per_s"] = float(
            np.max(np.abs(data.link_series(link, 0)))) * decks.CFS
        return _graded(result, deck, metrics, NOTE_TWO_BODY)
    return run


def _daily_series(exe, folder, y_bed, v_hyp, step, bed=True):
    deck = decks.daily_signal(y_bed, v_hyp, "LEGACY", step, bed=bed)
    result = _execute(exe, deck, folder)
    if _failed(result):
        return deck, result, None
    data, col = _out(result)
    link = deck.meta["link"]
    depth = float(np.mean(data.link_series(link, 1))) * decks.FT
    series = {
        "t_s": _seconds(data.datetimes()),
        "t_up_c": data.node_series(deck.meta["node"], 6 + col),
        "t_water_c": data.link_series(link, 5 + col),
        "flow": float(np.mean(data.link_series(link, 0))) * decks.CFS,
        "volume": float(np.mean(data.link_series(link, 3))) * decks.CFS,
        "bed_area": (decks.DS_WIDTH + 2.0 * depth) * decks.DS_LENGTH,
    }
    return deck, result, series


def _daily_control(exe, folder, step, shared) -> float | None:
    """Flux the inference reports for the same reach with the bed off."""
    key = ("daily-control", step)
    if key not in shared:
        _deck, _result, series = _daily_series(exe, folder, C.DS_YBED[0], 0.0, step, bed=False)
        shared[key] = (None if series is None
                       else grade.water_balance(**series)["flux_amplitude_per_degc"])
    return shared[key]


def _run_daily(y_bed: float, v_hyp: float, step: float):
    def run(exe, folder, shared):
        control = _daily_control(exe, folder.parent / f"control-bed-off-dt={step:g}s",
                                 step, shared)
        deck, result, series = _daily_series(exe, folder, y_bed, v_hyp, step)
        if (bad := _failed(result)):
            return bad
        metrics = grade.grade_daily(**series, y_bed=y_bed, v_hyp=v_hyp,
                                    control_flux_per_degc=control)
        metrics.update(flow_m3_per_s=series["flow"],
                       hydraulic_radius_m=series["volume"] / series["bed_area"])
        return _graded(result, deck, metrics, NOTE_DAILY)
    return run


def read_ground(path: Path):
    """(seconds since the start, layer-centre depths, temperature [time, layer])."""
    import h5py
    with h5py.File(path, "r") as f:
        days = f["time"][:]
        depth = f["Mesh2_face_soil_layer_center_depth"][:, 0]
        temp = f["Mesh2_face_soil_layer_temperature"][:, :, 0]
    return _seconds(days), np.asarray(depth, float), np.asarray(temp, float)


def _run_ground(alpha: float, step: float):
    def run(exe, folder, shared):
        deck = decks.ground_column(alpha, step)
        result = _execute(exe, deck, folder)
        if (bad := _failed(result)):
            return bad
        h5 = folder / deck.meta["h5"]
        if not h5.exists():
            raise ValueError("the engine wrote no 2D results file")
        metrics = grade.grade_ground(*read_ground(h5), alpha)
        metrics["layer_thickness_m"] = deck.meta["layer_thickness_m"]
        return _graded(result, deck, metrics, NOTE_GROUND)
    return run


# ── the cells ───────────────────────────────────────────────────────────────
def variants() -> list[Variant]:
    out: list[Variant] = []
    pid = grade.POND_ID
    for forcing in C.POND_SETS:
        for solver in decks.SOLVERS:
            out.append(Variant(f"{pid}/{forcing}", pid, solver,
                               _run_pond(forcing, solver, decks.POND_STEP)))
        for step in decks.POND_SWEEP:
            out.append(Variant(f"{pid}/{forcing}/dt={step:g}s", pid, "LEGACY",
                               _run_pond(forcing, "LEGACY", step)))
    tid = grade.TWO_BODY_ID
    for v in C.BED_VHYP:
        for solver in decks.SOLVERS:
            out.append(Variant(f"{tid}/v_hyp={v:g}", tid, solver,
                               _run_two_body(v, solver, decks.BED_STEP)))
        for step in decks.BED_SWEEP:
            out.append(Variant(f"{tid}/v_hyp={v:g}/dt={step:g}s", tid, "LEGACY",
                               _run_two_body(v, "LEGACY", step)))
    did = grade.DAILY_ID
    for y in C.DS_YBED:
        for v in C.DS_VHYP:
            out.append(Variant(f"{did}/inferred/bed={y:g}m/v_hyp={v:g}", did, "LEGACY",
                               _run_daily(y, v, decks.DS_STEP)))
    for step in decks.DS_SWEEP:
        y, v = C.DS_YBED[2], C.DS_VHYP[1]
        out.append(Variant(f"{did}/inferred/bed={y:g}m/v_hyp={v:g}/dt={step:g}s", did,
                           "LEGACY", _run_daily(y, v, step)))
    for solver in decks.SOLVERS[1:]:
        out.append(Variant(did, did, solver, None, NOTE_DAILY_SOLVER))
    gid = grade.GROUND_ID
    for a in C.GC_ALPHA:
        out.append(Variant(f"{gid}/alpha={a:g}", gid, NO_SOLVER,
                           _run_ground(a, decks.GC_STEP)))
    for step in decks.GC_SWEEP:
        a = C.GC_ALPHA[1]
        out.append(Variant(f"{gid}/alpha={a:g}/dt={step:g}s", gid, NO_SOLVER,
                           _run_ground(a, step)))
    return out


def _folder(results: Path, v: Variant) -> Path:
    return results / "runs" / v.case.replace("=", "-") / v.solver


def run_cells(exe: Path | None, results: Path, save: Callable[[dict], None],
              blocked: dict | None = None) -> None:
    """Run every variant and hand each finished cell to ``save``.

    ``blocked`` maps a case id to the reason its engine runs must not be
    graded (a stale reference file); those cells are ERROR.
    """
    from harness import engines
    have = engines.available(exe)
    shared: dict = {}
    for v in variants():
        cell = {"case": v.case, "solver": v.solver, "reference_class": "analytic"}
        if blocked and v.case_id in blocked:
            cell.update(verdict="ERROR", note=blocked[v.case_id])
        elif v.run is None:
            cell.update(verdict="SKIP", note=v.note)
        elif not have:
            cell.update(verdict="UNAVAILABLE", note="OpenSWMM 6 executable missing")
        else:
            try:
                cell.update(v.run(exe, _folder(results, v), shared))
            except (ValueError, KeyError, IndexError, OSError, ImportError) as error:
                cell.update(verdict="ERROR", note=f"{type(error).__name__}: {error}"[:300])
        save(cell)


# ── report tables ───────────────────────────────────────────────────────────
#: Quantities the engine does not write, so no run can grade them.
NOT_GRADED = ("bed_max_abs_err_c", "energy_closure_frac")


def _num(cell: dict, key: str, digits: int) -> str:
    x = cell.get(key)
    if x is None:
        return "not graded" if key in NOT_GRADED else "not measurable"
    return f"{x:.{digits}g}"


def tables(cells: list[dict]) -> str:
    """Markdown tables of the graded cells, one per case."""
    by = {}
    for c in cells:
        by.setdefault(c["case"].split("/")[0], []).append(c)
    L: list[str] = []

    def variant(c):
        return c["case"].split("/", 1)[1] if "/" in c["case"] else "(case)"

    def rows(case_id, head, fields):
        got = by.get(case_id, [])
        if not got:
            return
        L.extend([f"### {case_id}", "", "| variant | solver | " + " | ".join(head)
                  + " | verdict |", "|---|---|" + "---|" * (len(head) + 1)])
        for c in got:
            if c["verdict"] in ("PASS", "FAIL") or any(k in c for k, _d in fields):
                vals = [_num(c, k, d) for k, d in fields]
            else:
                vals = [""] * len(fields)
            L.append(f"| {variant(c)} | {c['solver']} | " + " | ".join(vals)
                     + f" | {c['verdict']} |")
        L.append("")

    rows(grade.POND_ID, ["final T error (degC)", "series max error (degC)",
                         "time constant error (fraction)"],
         [("equilibrium_abs_err_c", 2), ("series_max_abs_err_c", 2),
          ("time_constant_frac_err", 2)])
    rows(grade.TWO_BODY_ID, ["water max error (degC)", "bed", "energy closure",
                             "implied bed max error (degC), not graded"],
         [("water_max_abs_err_c", 2), ("bed_max_abs_err_c", 2),
          ("energy_closure_frac", 2), ("implied_bed_max_abs_err_c", 2)])
    rows(grade.DAILY_ID, ["amplitude ratio (inferred)", "ratio error (fraction)",
                          "lag error (h)", "mean bed error (degC)",
                          "flux amplitude error (fraction)", "resolution (fraction)"],
         [("amplitude_ratio", 4), ("amplitude_ratio_frac_err", 2), ("lag_abs_err_h", 2),
          ("mean_bed_abs_err_c", 2), ("flux_amplitude_frac_err", 2), ("resolution_frac", 2)])
    rows(grade.GROUND_ID, ["amplitude ratio max error (fraction)", "lag max error (h)",
                           "damping depth error (fraction)"],
         [("amplitude_ratio_max_frac_err", 2), ("lag_max_abs_err_h", 2),
          ("damping_depth_frac_err", 2)])
    return "\n".join(L)
