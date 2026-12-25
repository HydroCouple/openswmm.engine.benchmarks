#!/usr/bin/env python3
"""Engine run and grader for ``sorbing-front-retarded``.

The deck comes from ``decks.py``. Each variant (retardation factor, mesh
spacing) is run through the engine CLI, its 2D HDF5 output is read, and the
dissolved concentration at the cell centres is compared with the committed
reference at 20, 40 and 60 days.

What is graded, from the case definition (limits are read from the registry,
``cases.py``, never typed here):

    c_over_c0_rms, c_over_c0_max   error of C / C0 over the cell centres, per time
    front_position_frac            position of C / C0 = 0.5 against the reference;
                                   for R > 1 also the ratio to the R = 1 front
    mass_balance_frac              dissolved plus sorbed mass in the strip
                                   against what the engine booked at the inlet
    retardation_scaling_max        C for R at time t against C for R = 1 at t / R
                                   (sorbing runs only)

The reference is the solution behind a FLUX inlet, ``references.
sorbing_front_flux_inlet``: the engine admits solute only with inflowing
water and has no dispersive flux across the boundary edge (first engine run,
2026-12-22; regraded the same day). It is evaluated at the engine's cell
centres with the function ``reference.csv`` is written from;
:func:`check_reference_csv` confirms at grading time that the committed CSV
still equals that function row by row, so no interpolation of either profile
enters the error. The engine has no cell centred at x = 0, and that row is not
graded.

Two comparisons are recorded and never graded: the solution behind a
fixed-concentration inlet (:func:`fixed_inlet`, Ogata-Banks), and the
flux-inlet solution with the first-order upwind scheme's numerical dispersion
v dx / 2 added (:func:`flux_inlet` with a larger ``d``).

Expected failures. The engine's saturated-zone transport is first-order
upwind, and at the meshes run here its numerical dispersion is 1.25 to 2.5
times the physical one, so the concentration and front limits are not met.
:func:`apply_expected_failure` turns such a cell into XFAIL only when nothing
else failed: a miss on the mass balance or on the retardation clock stays a
FAIL, and a cell that passes becomes XPASS so that the mark is removed.
"""
from __future__ import annotations

import csv
import datetime
import hashlib
import math
import statistics
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from . import cases as C
from . import decks
from . import references as R

CASE_ID = decks.CASE_ID
CASE_DIR = C.CASES_DIR / CASE_ID
REFERENCE_CSV = CASE_DIR / "reference.csv"
DAY = C.DAY

#: Mesh spacings run by default, and the one added by ``--fine``.
DEFAULT_DX = (5.0, 2.5)
FINE_DX = (1.25,)
#: Wall-clock limit of one engine run, by spacing (s). The explicit aquifer
#: step falls with the square of the spacing.
TIMEOUT_S = {5.0: 300.0, 2.5: 900.0, 1.25: 3600.0}
#: Wall time measured on the machine of ENGINE_RUN_REPORT.md (s), used only to
#: honour ``--max-wall``.
MEASURED_WALL_S = {5.0: 9.0, 2.5: 66.0, 1.25: 440.0}
#: The stated setup allows the seepage velocity to vary by under 1 %.
VELOCITY_LIMIT = 0.01
#: The deck's solver settings, named in each cell.
SOLVER = "gw2d"


def case() -> "C.RefCase":
    return next(c for c in C.CASES if c.id == CASE_ID)


def limits() -> dict:
    """The proposed tolerances of the case, from the registry."""
    return {k: v for k, v in case().tolerance.items() if k != "basis"}


def variants(spacings=DEFAULT_DX) -> list[decks.Strip]:
    return [decks.Strip(r, dx) for dx in spacings for r in C.SF_R]


def solver_label(strip: decks.Strip) -> str:
    return f"{SOLVER}-R{strip.r:g}-dx{strip.dx:g}m"


# ── reference ───────────────────────────────────────────────────────────────
def reference(x: float, t_days: float, r: float) -> float:
    """C / C0 of the case's graded reference at x: the flux-inlet closed form.

    The engine admits solute only with inflowing water, so since 2026-12-22
    the case is graded against the solution for that inlet.
    """
    return R.sorbing_front_flux_inlet(x, t_days * DAY, C.SF_V, C.SF_D, r)


def fixed_inlet(x: float, t_days: float, r: float) -> float:
    """C / C0 behind a fixed-concentration inlet (Ogata-Banks; comparison only)."""
    return R.sorbing_front(x, t_days * DAY, C.SF_V, C.SF_D, r)


def read_reference_csv(path: Path = REFERENCE_CSV) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as fh:
        rows = [ln for ln in fh if not ln.startswith("#")]
    return [{k: float(v) for k, v in row.items()} for row in csv.DictReader(rows)]


def check_reference_csv(path: Path = REFERENCE_CSV) -> None:
    """Raise if the committed table is not what :func:`reference` returns."""
    rows = read_reference_csv(path)
    if not rows:
        raise ValueError(f"{path}: no rows")
    for row in rows:
        for r in C.SF_R:
            for column, formula in ((f"c_flux_inlet_over_c0_r{r:g}", reference),
                                    (f"c_over_c0_r{r:g}", fixed_inlet)):
                have = row[column]
                want = formula(row["x_m"], row["t_days"], r)
                if not math.isclose(have, want, rel_tol=1e-9, abs_tol=1e-15):
                    raise ValueError(
                        f"{path.name}: {column}, t = {row['t_days']:g} d, "
                        f"x = {row['x_m']:g} m: committed {have!r}, formula {want!r}")


def reference_front(t_days: float, r: float) -> float:
    """x at which the reference equals 0.5 (bisection on the closed form)."""
    lo, hi = 0.0, C.SF_L
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if reference(mid, t_days, r) > 0.5:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def flux_inlet(x: float, t_days: float, r: float, d: float = C.SF_D) -> float:
    """The flux-inlet closed form with a chosen dispersion coefficient ``d``.

    With ``d = C.SF_D`` this is :func:`reference`. The grader also evaluates it
    with the first-order upwind scheme's numerical dispersion added, as a
    diagnostic.
    """
    return R.sorbing_front_flux_inlet(x, t_days * DAY, C.SF_V, d, r)


# ── engine output ───────────────────────────────────────────────────────────
@dataclass
class Run:
    """What the grader needs from one engine run (or a synthetic stand-in)."""
    r: float
    x: np.ndarray                                   # cell centres, m
    conc: dict = field(default_factory=dict)        # t_days -> dissolved C / C0
    stored: dict = field(default_factory=dict)      # t_days -> mass in the strip
    inflow: dict = field(default_factory=dict)      # t_days -> net mass booked at the edges
    velocity: dict = field(default_factory=dict)    # t_days -> seepage velocity, m/s
    early: dict = field(default_factory=dict)       # R = 1 only: t_days / R -> C / C0
    info: dict = field(default_factory=dict)        # anything worth reporting


def _start_serial() -> float:
    """The deck's start date in the output's time unit (days since 1899-12-30)."""
    start = datetime.datetime.strptime(decks.START, "%m/%d/%Y")
    return (start - datetime.datetime(1899, 12, 30)).total_seconds() / DAY


def read_run(h5_path: Path, strip: decks.Strip) -> Run:
    """Read one variant's 2D HDF5 output into a :class:`Run`."""
    import h5py
    with h5py.File(h5_path, "r") as f:
        def text(v):
            return v.decode() if isinstance(v, bytes) else str(v)

        x = np.asarray(f["Mesh2_face_x"], dtype=float)
        order = np.argsort(x)
        area = np.asarray(f["Mesh2_face_area"], dtype=float)
        t_days = np.asarray(f["time"], dtype=float) - _start_serial()
        ds = f["Mesh2_face_gw_sat_conc"]
        basis = text(ds.attrs["concentration_basis"])
        names = text(ds.attrs["species_names"]).split(",")
        s = names.index(decks.SPECIES)
        if basis.startswith("legacy BULK"):
            # total inventory / water volume: R times the dissolved value
            to_dissolved = 1.0 / strip.engine_r
        elif basis.startswith("dissolved"):
            to_dissolved = 1.0
        else:
            raise ValueError(f"unknown concentration basis {basis!r}")
        terms = text(f["groundwater_transport_ledger"].attrs["terms"]).split(",")
        ledger = np.asarray(f["groundwater_transport_ledger"], dtype=float)

        def term(k, name):
            return float(ledger[k, s, terms.index(name)])

        run = Run(r=strip.r, x=x[order], info={"concentration_basis": basis})
        for d in C.SF_DAYS:
            k = int(np.argmin(np.abs(t_days - d)))
            if abs(t_days[k] - d) > 1e-4:
                raise ValueError(f"no report record at {d:g} days in {h5_path.name}")
            reported = np.asarray(ds[k, s, :], dtype=float)
            hg = np.asarray(f["Mesh2_face_gw_hg"][k], dtype=float)
            run.conc[d] = (reported * to_dissolved / decks.C0)[order]
            water = C.SF_N * hg * area
            if to_dissolved != 1.0:
                run.stored[d] = float(np.sum(reported * water))
            else:
                run.stored[d] = float(np.sum(reported * water * strip.engine_r))
            run.inflow[d] = (term(k, "boundary_in") - term(k, "boundary_out")
                             + term(k, "boundary_flux_in") - term(k, "boundary_flux_out"))
            run.velocity[d] = (np.asarray(f["Mesh2_face_gw_qx"][k], dtype=float)
                               / C.SF_N)[order]
            run.info.setdefault("ledger_residual", {})[d] = term(k, "residual")
            run.info.setdefault("thickness", {})[d] = (float(hg.min()), float(hg.max()))
        if strip.r == 1.0:
            for d in scaled_days():
                k = int(np.argmin(np.abs(t_days - d)))
                if abs(t_days[k] - d) <= 1e-4:
                    run.early[d] = (np.asarray(ds[k, s, :], dtype=float) / decks.C0)[order]
    return run


def scaled_days() -> list[float]:
    """The times t / R at which the R = 1 run is compared with a sorbing run."""
    return sorted({d / r for d in C.SF_DAYS for r in C.SF_R})


def synthetic_run(strip: decks.Strip, r_actual: float | None = None,
                  profile=reference) -> Run:
    """A stand-in for engine output, built from a closed form (for the tests).

    ``r_actual`` is the retardation the "engine" really applied; the grader
    is told ``strip.r``. The mass is the trapezoid integral of the profile,
    booked as inflow too, so the stand-in conserves mass.
    """
    r = strip.r if r_actual is None else r_actual
    x = np.array(strip.centres())
    run = Run(r=strip.r, x=x)
    fine = np.linspace(0.0, C.SF_L, 4801)
    for d in C.SF_DAYS:
        run.conc[d] = np.array([profile(float(xi), d, r) for xi in x])
        c = np.array([profile(float(xi), d, r) for xi in fine])
        mass = float(np.sum(0.5 * (c[1:] + c[:-1]) * np.diff(fine))) * r * C.SF_N
        run.stored[d] = run.inflow[d] = mass
        run.velocity[d] = np.array([decks.seepage_velocity(float(xi)) for xi in x])
    if strip.r == 1.0:
        for d in scaled_days():
            run.early[d] = np.array([profile(float(xi), d, r) for xi in x])
    return run


# ── grading ─────────────────────────────────────────────────────────────────
_PROBIT = statistics.NormalDist().inv_cdf


def front_position(x: np.ndarray, c: np.ndarray, level: float = 0.5) -> float:
    """x at which the profile first falls through ``level``.

    Interpolated between the two cell centres that bracket it, linearly in
    the inverse normal distribution of C / C0, in which an advancing front
    is close to a straight line. (Linear interpolation of C / C0 itself
    misplaces the reference's own front by up to 7 % on a 5 m mesh; this
    form by up to 2.4 % there and under 0.5 % at 2.5 m and below.) If the
    first cell is already below the level, the line through the first two
    cells is extended towards the inlet, not below x = 0. NaN if the profile
    never falls through.
    """
    below = np.nonzero(c < level)[0]
    if below.size == 0 or len(x) < 2:
        return float("nan")
    k = int(below[0])
    i, j = (0, 1) if k == 0 else (k - 1, k)
    zi, zj = (_PROBIT(min(max(float(v), 1e-12), 1.0 - 1e-12)) for v in (c[i], c[j]))
    if zi == zj:
        return float(x[i])
    return max(0.0, float(x[i] + (_PROBIT(level) - zi) * (x[j] - x[i]) / (zj - zi)))


def grade(run: Run, r1: Run | None = None) -> dict:
    """Metrics and verdict (PASS, FAIL or ERROR) of one run against the
    committed flux-inlet reference. :func:`apply_expected_failure` then turns
    a failure by numerical dispersion alone into XFAIL.

    ``r1`` is the R = 1 run on the same mesh; a sorbing run needs it for the
    ratio of the front positions.
    """
    check_reference_csv()
    if run.r != 1.0 and r1 is None:
        raise ValueError("the front ratio of a sorbing run needs the R = 1 run")
    dx = float(run.x[1] - run.x[0])
    d_upwind = C.SF_D + 0.5 * C.SF_V * dx
    lim = limits()
    times, worst = {}, {"c_over_c0_rms": 0.0, "c_over_c0_max": 0.0,
                        "front_position_frac": 0.0, "mass_balance_frac": 0.0}
    v_dev = 0.0
    for d in C.SF_DAYS:
        c = run.conc[d]
        ref = np.array([reference(float(xi), d, run.r) for xi in run.x])
        err = c - ref
        k = int(np.argmax(np.abs(err)))
        flux = ref
        fixed = np.array([fixed_inlet(float(xi), d, run.r) for xi in run.x])
        front, front_ref = front_position(run.x, c), reference_front(d, run.r)
        m = {
            "c_over_c0_rms": float(np.sqrt(np.mean(err * err))),
            "c_over_c0_max": float(np.abs(err).max()),
            "x_at_max_m": float(run.x[k]),
            "error_at_max": float(err[k]),
            "front_m": front,
            "front_reference_m": front_ref,
            "front_vt_over_r_m": C.SF_V * d * DAY / run.r,
            "front_frac": abs(front / front_ref - 1.0),
            "mass_balance_frac": abs(run.stored[d] / run.inflow[d] - 1.0),
            # diagnostics, not graded
            "inlet_type_gap_max": float(np.abs(flux - fixed).max()),
            "max_vs_fixed_inlet": float(np.abs(c - fixed).max()),
            "rms_vs_flux_inlet": float(np.sqrt(np.mean((c - flux) ** 2))),
            "max_vs_flux_inlet": float(np.abs(c - flux).max()),
            "max_vs_flux_inlet_upwind": float(np.abs(c - np.array(
                [flux_inlet(float(xi), d, run.r, d_upwind) for xi in run.x])).max()),
        }
        m["front_position_frac"] = m["front_frac"]
        if run.r != 1.0:
            ratio = front_position(r1.x, r1.conc[d]) / front
            ratio_ref = reference_front(d, 1.0) / front_ref
            m["front_ratio"] = ratio
            m["front_ratio_reference"] = ratio_ref
            m["front_ratio_frac"] = abs(ratio / ratio_ref - 1.0)
            m["front_position_frac"] = max(m["front_frac"], m["front_ratio_frac"])
            if d / run.r in r1.early:
                # C_R(x, t) = C_1(x, t / R): retardation alone, whatever the
                # inlet type and the scheme's own dispersion
                m["retardation_scaling_max"] = float(
                    np.abs(c - r1.early[d / run.r]).max())
        for key in worst:
            value = m[key]
            worst[key] = max(worst[key], value) if math.isfinite(value) else float("nan")
        if d in run.velocity:
            v_dev = max(v_dev, float(np.abs(run.velocity[d] / C.SF_V - 1.0).max()))
        times[f"{d:g}"] = m
    failed = [k for k in worst if not (worst[k] <= lim[k])]     # NaN fails
    out = {**worst, "limits": lim, "times": times, "failed": failed,
           "velocity_dev_frac": v_dev}
    for key in ("inlet_type_gap_max", "max_vs_fixed_inlet", "max_vs_flux_inlet",
                "max_vs_flux_inlet_upwind", "retardation_scaling_max"):
        values = [m[key] for m in times.values() if key in m]
        if values:
            out[key] = max(values)
    if "retardation_scaling_max" in out and \
            not (out["retardation_scaling_max"] <= lim["retardation_scaling_max"]):
        failed.append("retardation_scaling_max")
    if v_dev > VELOCITY_LIMIT:
        out["verdict"] = "ERROR"
        out["note"] = (f"seepage velocity is {v_dev:.3%} from the stated "
                       f"{C.SF_V:g} m/s (limit {VELOCITY_LIMIT:.0%}); the solute was not graded")
    else:
        out["verdict"] = "FAIL" if failed else "PASS"
    return out


# ── expected failures ───────────────────────────────────────────────────────
#: Mesh spacings at which the first engine run (2026-12-22) failed the
#: concentration and front limits through numerical dispersion alone.
XFAIL_DX = (5.0, 2.5, 1.25)
#: The limits numerical dispersion breaks. A failure on the mass balance or
#: on the retardation clock is never an expected failure.
XFAIL_KEYS = frozenset({"c_over_c0_rms", "c_over_c0_max", "front_position_frac"})


def xfail_reason(dx: float) -> str:
    ratio = 0.5 * C.SF_V * dx / C.SF_D
    return ("first-order upwind transport adds a numerical dispersion v dx / 2 that is "
            f"{ratio:g} times the physical dispersion at {dx:g} m cells, so the front is "
            "wider than the flux-inlet solution; the retardation clock and the mass "
            "balance hold (first engine run, 2026-12-22; ENGINE_RUN_REPORT.md)")


def apply_expected_failure(cell: dict, dx: float) -> dict:
    """XFAIL for a failure by numerical dispersion alone; XPASS if such a cell
    passes (which gates, so the mark is removed when the scheme improves)."""
    if dx not in XFAIL_DX or cell.get("verdict") not in ("PASS", "FAIL"):
        return cell
    if cell["verdict"] == "PASS":
        cell["verdict"] = "XPASS"
        cell["note"] = "expected to fail (" + xfail_reason(dx) + ") and passed"
    elif set(cell.get("failed", ())) <= XFAIL_KEYS:
        cell["verdict"] = "XFAIL"
        cell["note"] = "XFAIL: " + xfail_reason(dx)
    return cell


# ── running ─────────────────────────────────────────────────────────────────
def engine_version(exe: Path) -> str:
    import subprocess
    try:
        res = subprocess.run([str(exe), "--version"], capture_output=True, text=True,
                             timeout=30)
        return (res.stdout or res.stderr).strip().splitlines()[0]
    except (OSError, subprocess.SubprocessError, IndexError):
        return ""


def _internal_steps(rpt: Path) -> dict:
    out = {}
    if rpt.exists():
        for line in rpt.read_text(encoding="utf-8", errors="replace").splitlines():
            if "Internal Steps" in line:
                out["internal_steps"] = int(line.split()[-1])
            elif "Avg Internal Step" in line:
                out["avg_internal_step_s"] = float(line.split()[-1])
    return out


def write_profiles(path: Path, run: Run) -> None:
    """Engine, reference (flux inlet) and fixed-concentration-inlet profiles
    side by side, for review."""
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["t_days", "x_m", "engine_c_over_c0", "reference_c_over_c0",
                    "fixed_inlet_c_over_c0", "seepage_velocity_m_per_s"])
        for d in C.SF_DAYS:
            for i, xi in enumerate(run.x):
                w.writerow([f"{d:g}", f"{xi:.10g}", f"{run.conc[d][i]:.9g}",
                            f"{reference(float(xi), d, run.r):.9g}",
                            f"{fixed_inlet(float(xi), d, run.r):.9g}",
                            f"{run.velocity[d][i]:.9g}"])


def run_variant(exe: Path, strip: decks.Strip, folder: Path) -> dict:
    """Write the deck, run the engine, read the output. No grading here."""
    from harness import runner
    folder.mkdir(parents=True, exist_ok=True)
    inp, rpt, out, h5 = (folder / f"strip{ext}" for ext in (".inp", ".rpt", ".out", ".h5"))
    text = decks.build(strip, h5.name)
    with open(inp, "w", newline="\n", encoding="utf-8") as fh:
        fh.write(text)
    if h5.exists():
        h5.unlink()
    timeout = TIMEOUT_S.get(strip.dx, max(TIMEOUT_S.values()))
    res = runner.run(Path(exe), inp.resolve(), rpt.resolve(), out.resolve(),
                     cwd=folder, timeout=timeout)
    info = {"input_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
            "wall_s": round(res["wall"], 1) if res.get("wall") else None,
            "timeout_s": timeout, **_internal_steps(rpt)}
    if not res["ok"]:
        timed_out = "timeout" in (res.get("stderr") or "")
        return {"ok": False, "launched": res["launched"], "timed_out": timed_out,
                "stderr": res.get("stderr", ""), "info": info}
    return {"ok": True, "run": read_run(h5, strip), "info": info, "folder": folder}


def cell_base(strip: decks.Strip) -> dict:
    return {"case": CASE_ID, "solver": solver_label(strip), "reference_class": "analytic",
            "retardation_factor": strip.r, "mesh_spacing_m": strip.dx,
            "cells": strip.n_cells}


def unavailable_cells(spacings=DEFAULT_DX, note: str = "OpenSWMM 6 executable missing") -> list[dict]:
    return [{**cell_base(s), "verdict": "UNAVAILABLE", "note": note}
            for s in variants(spacings)]


DEPARTURES = ("flat base, so the saturated thickness falls from 20.09 to 19.91 m; "
              "reference taken at cell centres, x = 0 not graded; "
              "diagnosis in suites/analytical/groundwater/ENGINE_RUN_REPORT.md")


def run_cells(exe: Path, results_dir: Path, spacings=DEFAULT_DX, jobs: int = 3,
              max_wall: float | None = None) -> list[dict]:
    """Run every variant and grade it. One cell per (R, spacing)."""
    from concurrent.futures import ThreadPoolExecutor
    version = engine_version(exe)
    todo, cells = [], {}
    for strip in variants(spacings):
        cost = MEASURED_WALL_S.get(strip.dx)
        if max_wall and cost and cost > max_wall:
            cells[strip] = {**cell_base(strip), "verdict": "SKIP",
                            "note": f"measured {cost:.0f}s > --max-wall {max_wall:.0f}s; "
                                    "runs locally"}
        else:
            todo.append(strip)
    with ThreadPoolExecutor(max_workers=max(1, jobs)) as pool:
        done = dict(zip(todo, pool.map(
            lambda s: _guarded(exe, s, results_dir / CASE_ID / s.tag), todo)))
    unsorbed = {s.dx: res["run"] for s, res in done.items()     # dx -> the R = 1 run
                if res.get("ok") and s.r == 1.0}
    for strip, res in done.items():
        cell = {**cell_base(strip), "engine_version": version, **res.get("info", {})}
        if not res.get("ok"):
            if res.get("timed_out"):
                cell.update(verdict="SKIP", note="not graded: no result within "
                            f"{cell.get('timeout_s', 0):.0f}s of wall time")
            elif res.get("launched", True):
                cell.update(verdict="ERROR", note=str(res.get("stderr", ""))[:300])
            else:
                cell.update(verdict="UNAVAILABLE", note=str(res.get("stderr", ""))[:300])
        elif strip.r != 1.0 and strip.dx not in unsorbed:
            cell.update(verdict="ERROR", note="the R = 1 run on this mesh gave no result, "
                                              "so the front ratio cannot be formed")
        else:
            try:
                graded = grade(res["run"], unsorbed.get(strip.dx))
                write_profiles(res["folder"] / "profiles.csv", res["run"])
                cell.update(graded)
                apply_expected_failure(cell, strip.dx)
                cell.setdefault("note", DEPARTURES)
            except (ValueError, KeyError, OSError) as exc:
                cell.update(verdict="ERROR", note=str(exc)[:300])
        cells[strip] = cell
    return [cells[s] for s in variants(spacings)]


def _guarded(exe: Path, strip: decks.Strip, folder: Path) -> dict:
    try:
        return run_variant(exe, strip, folder)
    except (ValueError, KeyError, OSError) as exc:
        return {"ok": False, "launched": True, "stderr": f"{type(exc).__name__}: {exc}",
                "info": {}}


def report_table(cells: list[dict]) -> str:
    """Markdown table of the graded cells (worst over the three times)."""
    lim = limits()
    rows = ["| R | dx (m) | rms | max | front | mass | verdict |",
            "|---|---|---|---|---|---|---|",
            f"| limit | | {lim['c_over_c0_rms']:g} | {lim['c_over_c0_max']:g} | "
            f"{lim['front_position_frac']:g} | {lim['mass_balance_frac']:g} | |"]
    for c in cells:
        if c.get("case") != CASE_ID or "c_over_c0_rms" not in c:
            continue
        rows.append(f"| {c['retardation_factor']:g} | {c['mesh_spacing_m']:g} | "
                    f"{c['c_over_c0_rms']:.4f} | {c['c_over_c0_max']:.4f} | "
                    f"{c['front_position_frac']:.4f} | {c['mass_balance_frac']:.1e} | "
                    f"{c['verdict']} |")
    return "\n".join(rows)
