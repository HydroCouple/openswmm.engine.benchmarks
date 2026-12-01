#!/usr/bin/env python3
"""2D analytic convergence study (brief Y1): absolute cell-wise error norms,
observed order, Richardson extrapolation, and Roache GCI for solution
functionals.

    python run_swashes.py convergence-2d run     [--cases GLOB] [--schemes o1,o2]
                                                 [--levels 1,2,3] [--max-est-s 1800]
    python run_swashes.py convergence-2d analyze

`run` builds each deck with dataclasses.replace(case, nx=N), runs the engine
(one run at a time, `caffeinate -i nice -n 10`, THREADS 3,
OPENSWMM_2D_BACKEND=cpu), computes the norms and functionals from the
engine's surface.h5, keeps a compressed field extract (extract.npz) and
DELETES surface.h5. `analyze` only reads the per-level files under
reports/convergence_2d/levels/ (no engine) and writes the aggregate CSVs and
plots.

Decks written by this driver differ from the suite's default decks in
exactly these ways (gen2d.py itself keeps its defaults):
  * INIT_DEPTH and vertex z are written with 17 significant digits
    (gen2d.build_inp(init_depth_fmt=".17g", z_fmt=".17g")), so the initial
    state is the DISCRETE rest state to rounding, not off by ~5e-7 m;
  * [2D_OPTIONS] OUTPUT_PRECISION FLOAT64 (default FLOAT32);
  * sub-second REPORT/WET/DRY steps are written as H:MM:SS.ss (see _fix_step);
  * THREADS 3.

Definitions (also in report.md)
  h            = dx = L/nx, the horizontal edge of the union-jack triangulation.
  cell weight  = triangle area (uniform here: dx*dy/2).
  L1 = sum A|e| (an area integral: m^3 for h), L2 = sqrt(sum A e^2),
  Linf = max|e|; ALSO L1/A_domain and L2/sqrt(A_domain) (metres).
  analytic     = POINT value at the cell centroid.
  bed          = the DISCRETE cell bed the solver uses (h5 Mesh2_face_z);
                 h_an_disc = h_an + (z_an(centroid) - z_cell) where analytic-wet.
  masks        = "all", "awet" (analytic depth > 0) and, for Thacker, Sampson
                 and Ritter, "interior": analytic-wet cells whose disc of
                 radius 3*dx around the centroid is entirely analytic-wet.
"""
from __future__ import annotations

import csv
import dataclasses
import json
import os
import platform
import re
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

from . import analytic as an
from . import config, gen2d
from .casespec import SolverSpec
from .genrefs import case_by_id

_REPO = config.SUITE_ROOT.parents[2]          # benchmarks repo root (harness/)
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

REPORT_DIR = config.SUITE_ROOT / "reports" / "convergence_2d"
# NOT "runs/": .gitignore ignores suites/**/runs/ (generated run trees).
LEVELS_DIR = REPORT_DIR / "levels"

THREADS = 3
FS_GCI = 1.25
RATIO = 2.0

#: nx levels (coarse -> fine); ratio 2 so h halves each time.
CASE_PLAN = {
    "lake-at-rest-immersed": dict(levels=(25, 50, 100), t_end=None),
    "lake-at-rest-emerged": dict(levels=(25, 50, 100), t_end=None),
    "thacker-planar-2d": dict(levels=(40, 80, 160), t_end="max_compare"),
    "thacker-radial-2d": dict(levels=(40, 80, 160), t_end="max_compare"),
    "ritter-dry-dam-break": dict(levels=(100, 200, 400), t_end="max_compare"),
    "stoker-wet-dam-break": dict(levels=(100, 200, 400), t_end="max_compare"),
    "sampson-canal-2d": dict(levels=(90, 180, 360), t_end=None),
}
#: every scheme: FULL_SWE written explicitly, global dt (LTS_TIERS 1), so o1 and
#: o2 differ only in RECONSTRUCTION_ORDER (spatial; order 2 also SSP-RK2 in time).
SCHEMES = {
    "o1": {"MOMENTUM_EQUATION": "FULL_SWE", "RECONSTRUCTION_ORDER": "1",
           "LTS_TIERS": "1"},
    "o2": {"MOMENTUM_EQUATION": "FULL_SWE", "RECONSTRUCTION_ORDER": "2",
           "LTS_TIERS": "1"},
}
FORMAL_ORDER = {"o1": 1.0, "o2": 2.0}
DECK_2D_OPTS = {"OUTPUT_PRECISION": "FLOAT64"}
VARS = ("h", "h_abed", "eta", "hu", "hv")
NORMS = ("L1", "L2", "Linf", "L1_over_A", "L2_over_sqrtA")
MASKS = ("all", "awet", "interior")
INTERIOR_CASES = ("thacker", "sampson", "ritter")
SHORE_THR = 0.1         # m; primary shoreline = this depth contour
FILM_THR = 1.0e-3       # m; engine default DRY_DEPTH: film-tracking shoreline
RITTER_FRONT_THR = 5.0e-4   # m; 10 % of the left depth 5 mm
THACKER_WET_THR = 1.0e-3    # m; 10 * DRY_DEPTH (1e-4)


# ── analytic state ──────────────────────────────────────────────────────────
def analytic_at(case, x, y, t):
    """(h, u, v, z_an) at points; z_an is the analytic bed (datum-anchored)."""
    cid = case.id
    if case.z2d is not None:
        z = case.z2d(x, y)
    else:
        z = case.z(x)
    if cid.startswith("lake-at-rest"):
        h, _ = an.lake_at_rest(x, case.downstream.eta, z_fn=an.bump_z)
        return h, 0.0 * h, 0.0 * h, z
    if cid in ("stoker-wet-dam-break", "ritter-dry-dam-break"):
        fn = an.stoker if cid.startswith("stoker") else an.ritter
        x = np.asarray(x)
        h, u = fn(x.ravel(), t)                 # 1D formulas
        h, u = h.reshape(x.shape), u.reshape(x.shape)
    elif cid == "thacker-radial-2d":
        return (*an.thacker2d_radial(x, y, t), z)
    elif cid == "thacker-planar-2d":
        return (*an.thacker2d_planar(x, y, t), z)
    elif cid == "sampson-canal-2d":
        return (*an.sampson_canal(x, y, t, tau=0.0), z)
    else:
        raise KeyError(cid)
    return h, u, 0.0 * h, z


def _norms(e, w, a_domain):
    if e.size == 0:
        return dict.fromkeys(NORMS, 0.0)
    a = np.abs(e)
    l1 = float(np.sum(w * a))
    l2 = float(np.sqrt(np.sum(w * e * e)))
    return {"L1": l1, "L2": l2, "Linf": float(a.max()),
            "L1_over_A": l1 / a_domain, "L2_over_sqrtA": l2 / np.sqrt(a_domain)}


def interior_mask(case, fx, fy, t, dx, radius_cells=3.0, ndir=16):
    """Analytic-wet cells whose disc of radius radius_cells*dx is analytic-wet
    (centre and ndir points on the circle)."""
    ang = np.linspace(0.0, 2.0 * np.pi, ndir, endpoint=False)
    r = radius_cells * dx
    px = np.concatenate([fx[:, None], fx[:, None] + r * np.cos(ang)], axis=1)
    py = np.concatenate([fy[:, None], fy[:, None] + r * np.sin(ang)], axis=1)
    h, _, _, _ = analytic_at(case, px, py, t)
    return (h > 0.0).all(axis=1)


def error_rows(case, fx, fy, fz, depth, vx, vy, t, area, a_domain, dx):
    """{(var, mask, norm): value} for one frame."""
    h_an, u_an, v_an, z_an = analytic_at(case, fx, fy, t)
    wet_an = h_an > 0.0
    h_disc = np.where(wet_an, np.maximum(h_an + (z_an - fz), 0.0), 0.0)
    eta_num = fz + depth
    eta_an = np.where(wet_an, h_disc + fz, fz)
    fields = {
        "h": (depth, h_disc),
        "h_abed": (depth, h_an),
        "eta": (eta_num, eta_an),
        "hu": (depth * vx, h_an * u_an),
        "hv": (depth * vy, h_an * v_an),
    }
    masks = {"all": np.ones_like(wet_an), "awet": wet_an}
    if case.id.startswith(INTERIOR_CASES):
        masks["interior"] = interior_mask(case, fx, fy, t, dx)
    out = {}
    for var, (num, ana) in fields.items():
        e = num - ana
        for mname, m in masks.items():
            nrm = _norms(e[m], np.full(int(m.sum()), area), a_domain)
            for k, v in nrm.items():
                out[(var, mname, k)] = v
    for mname, m in masks.items():
        out[("meta", mname, "n_cells")] = float(m.sum())
    out[("meta", "all", "n_numwet")] = float((depth > 0.0).sum())
    return out


# ── time axis ───────────────────────────────────────────────────────────────
def elapsed_seconds(times) -> np.ndarray:
    """Same convention as extract.extract_2d_strip: /time is days since
    1899-12-30, the first frame is at t = report_step."""
    times = np.asarray(times, dtype=float)
    if times.size and times[0] > 1e4:
        step = (times[1] - times[0]) * 86400.0 if times.size > 1 else 0.0
        times = (times - times[0]) * 86400.0 + step
    return times


# ── shorelines / fronts ─────────────────────────────────────────────────────
def _contour(x, d, thr):
    """(left, right) x where the profile d(x) first/last reaches thr, linearly
    interpolated between adjacent samples; nan if never reached or touching
    an end of the array."""
    idx = np.nonzero(d >= thr)[0]
    if idx.size == 0:
        return np.nan, np.nan
    out = []
    for j, k in ((idx[0], idx[0] - 1), (idx[-1], idx[-1] + 1)):
        if k < 0 or k >= d.size:
            out.append(np.nan)
        else:
            out.append(x[k] + (thr - d[k]) * (x[j] - x[k]) / (d[j] - d[k]))
    return out[0], out[1]


def column_mean_depth(fx, depth, nx, L):
    dx = L / nx
    col = np.clip((fx / dx).astype(int), 0, nx - 1)
    cnt = np.bincount(col, minlength=nx).astype(float)
    xc = (np.arange(nx) + 0.5) * dx
    d = np.stack([np.bincount(col, weights=depth[p], minlength=nx) / cnt
                  for p in range(depth.shape[0])])
    return xc, d


def numerical_shorelines(fx, depth, nx, L, thr=SHORE_THR):
    """(x_left, x_right) per frame: the thr-depth contour of the COLUMN-mean
    depth (cells of one x-column averaged), linearly interpolated between
    column centres. thr = SHORE_THR (0.1 m) is the primary shoreline;
    thr = FILM_THR (1 mm) tracks the thin film the engine leaves behind a
    retreating front. The analytic shoreline is reported on the same contour
    (analytic_contour), so no bias from thr enters the error."""
    xc, d = column_mean_depth(fx, depth, nx, L)
    return np.array([_contour(xc, d[p], thr) for p in range(d.shape[0])])


def analytic_contour(t, thr=SHORE_THR, dxf=0.25):
    xs = np.arange(0.0, an.SA_L + dxf, dxf)
    h, _, _ = an.sampson_canal(xs, 0.0 * xs, t, tau=0.0)
    return _contour(xs, h, thr)


def _dense_wet_functionals(case, t, thr, n=801):
    """Analytic wet-region equivalent radius and area centroid on a dense grid
    (thacker radial/planar)."""
    xs = np.linspace(0.0, case.L, n)
    ys = np.linspace(0.0, case.W2d, n)
    X, Y = np.meshgrid(xs, ys)
    h, _, _, _ = analytic_at(case, X, Y, t)
    wet = h > thr
    a = wet.sum() * (xs[1] - xs[0]) * (ys[1] - ys[0])
    return (float(np.sqrt(a / np.pi)), float((X * wet).sum() / wet.sum()),
            float((Y * wet).sum() / wet.sum()))


def functionals(case, fx, fy, depth, t, area):
    """{name: (numerical, exact)} solution functionals at one frame.
    depth is a single frame (n_cells,)."""
    out = {}
    cid = case.id
    if cid == "sampson-canal-2d":
        xc, d = column_mean_depth(fx, depth[None, :], case.nx, case.L)
        nl, nr = _contour(xc, d[0], SHORE_THR)
        al, ar = analytic_contour(t, SHORE_THR)
        out["shore_left_0.1m"] = (nl, al)
        out["shore_right_0.1m"] = (nr, ar)
    elif cid == "ritter-dry-dam-break":
        xc, d = column_mean_depth(fx, depth[None, :], case.nx, case.L)
        xs = np.arange(0.0, case.L + 0.001, 0.001)
        h, _ = an.ritter(xs, t)
        out["front_x_5e-4m"] = (_contour(xc, d[0], RITTER_FRONT_THR)[1],
                                _contour(xs, h, RITTER_FRONT_THR)[1])
    elif cid.startswith("thacker"):
        wet = depth > THACKER_WET_THR
        a = float(wet.sum() * area)
        r_num = float(np.sqrt(a / np.pi))
        r_ex, xc_ex, yc_ex = _dense_wet_functionals(case, t, THACKER_WET_THR)
        out["wet_radius_eq_1e-3m"] = (r_num, r_ex)
        if cid == "thacker-planar-2d":
            out["wet_centroid_x"] = (float((fx * wet).sum() / wet.sum()), xc_ex)
            out["wet_centroid_y"] = (float((fy * wet).sum() / wet.sum()), yc_ex)
    return out


# ── engine run ──────────────────────────────────────────────────────────────
def _cpu_model() -> str:
    try:
        return subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"],
                              capture_output=True, text=True,
                              timeout=10).stdout.strip()
    except Exception:
        return platform.processor()


def _engine_commit() -> str:
    d = os.environ.get("OPENSWMM_ENGINE_DIR", "")
    try:
        return subprocess.run(["git", "-C", d, "rev-parse", "--short=8", "HEAD"],
                              capture_output=True, text=True,
                              timeout=30).stdout.strip()
    except Exception:
        return ""


NOTE_RE = r"warn|reduced|2D solver:|CFL|clamp|unstable|fallback|tier"


def parse_rpt(path: Path) -> dict:
    text = path.read_text(encoding="utf-8", errors="replace")
    out = {}
    for key, pat in (("steps", r"Internal Steps \.+\s+(\d+)"),
                     ("face_evals", r"Face-Kernel Evals \.+\s+(\d+)"),
                     ("avg_dt_s", r"Avg Internal Step \(s\) \.+\s+([\d.eE+-]+)")):
        m = re.search(pat, text)
        out[key] = m.group(1) if m else ""
    m = re.search(r"2D Surface Routing Continuity.*?Continuity Error \(%\) \.+\s+"
                  r"([-\d.eE+]+)", text, re.S)
    out["continuity_pct"] = m.group(1) if m else ""
    out["rpt_notes"] = " | ".join(ln.strip() for ln in text.splitlines()
                                  if re.search(NOTE_RE, ln, re.I))
    return out


def _fix_step(m) -> str:
    """gen2d._step writes a bare '0.25' for sub-second steps. In [OPTIONS]
    REPORT_STEP/WET_STEP/DRY_STEP a bare decimal is legacy decimal HOURS
    (OptionsHandler.cpp:539-571), so 0.25 is 900 s, clamped to the run length,
    and surface.h5 gets ONE frame. H:MM:SS.ss is honoured. Fixed here only;
    gen2d.py is deliberately untouched. Correct for any step (>= 60 s too)."""
    v = float(m.group(3))
    if abs(v - round(v)) < 1e-9:
        return m.group(0)               # whole seconds were already H:MM:SS
    h = int(v // 3600)
    mi = int((v - 3600 * h) // 60)
    s = v - 3600 * h - 60 * mi
    return f"{m.group(1)}{m.group(2)}{h}:{mi:02d}:{s:05.2f}"


def deck_text(case_n, scheme: str, extra_opts: dict | None = None) -> str:
    """Deck for an already-resized CaseSpec; shared with the findings scripts."""
    opts = dict(SCHEMES[scheme])
    opts.update(DECK_2D_OPTS)
    opts.update(extra_opts or {})
    solver = SolverSpec(id=f"2d-conv-{scheme}", dim=2, exe="refact",
                        opts_2d=opts)
    text = gen2d.build_inp(case_n, solver, "surface.h5",
                           init_depth_fmt=".17g", z_fmt=".17g")
    text = re.sub(r"(?m)^THREADS\s+\d+\s*$", f"{'THREADS':<20s} {THREADS}", text)
    text = re.sub(r"(?m)^(REPORT_STEP|WET_STEP|DRY_STEP)(\s+)([\d.]+)\s*$",
                  _fix_step, text)
    return text


def build_level(cid: str, scheme: str, nx: int, extra_opts=None):
    case = case_by_id(cid)
    plan = CASE_PLAN[cid]
    kw = {"nx": nx}
    if plan["t_end"] == "max_compare":
        kw["t_end"] = float(max(case.compare_times))
    case_n = dataclasses.replace(case, **kw)
    return case_n, deck_text(case_n, scheme, extra_opts)


def run_engine(d: Path, env_extra: dict | None = None, timeout=2400.0) -> dict:
    """caffeinate -i nice -n 10 openswmm model.inp model_rpt.txt model.out in d;
    stderr (where CFL/LTS notices go) is saved to engine_stderr.txt."""
    exe = os.environ["OPENSWMM_EXE"]
    env = dict(os.environ, OPENSWMM_2D_BACKEND="cpu")
    env.update(env_extra or {})
    load = os.getloadavg()[0]
    t0 = time.perf_counter()
    r = subprocess.run(["caffeinate", "-i", "nice", "-n", "10", exe,
                        "model.inp", "model_rpt.txt", "model.out"], cwd=d,
                       env=env, capture_output=True, text=True,
                       timeout=timeout)
    wall = time.perf_counter() - t0
    (d / "engine_stderr.txt").write_text(r.stderr, encoding="utf-8")
    notes = " | ".join(ln.strip() for ln in r.stderr.splitlines()
                       if re.search(NOTE_RE, ln, re.I))
    return {"wall_s": round(wall, 3), "returncode": r.returncode,
            "loadavg_1m_before": round(load, 2), "stderr_notes": notes,
            "stderr_tail": r.stderr[-300:]}


def level_dir(cid: str, scheme: str, nx: int) -> Path:
    return LEVELS_DIR / cid / f"{scheme}_nx{nx}"


def run_level(cid: str, scheme: str, nx: int, *, force=False,
              keep_deck=False) -> dict | None:
    d = level_dir(cid, scheme, nx)
    info_path = d / "run_info.json"
    if info_path.exists() and not force:
        return json.loads(info_path.read_text(encoding="utf-8"))
    d.mkdir(parents=True, exist_ok=True)
    case_n, text = build_level(cid, scheme, nx)
    inp = d / "model.inp"
    inp.write_text(text, encoding="utf-8")
    res = run_engine(d)
    info = {"case": cid, "scheme": scheme, "nx": nx,
            "dx_m": case_n.L / nx,
            "n_cells": 2 * nx * gen2d.strip_ny(case_n),
            "strip_rows": gen2d.strip_ny(case_n),
            "wall_s": res["wall_s"], "threads": THREADS,
            "cpu_model": _cpu_model(), "engine_commit": _engine_commit(),
            "returncode": res["returncode"],
            "loadavg_1m_before": res["loadavg_1m_before"],
            "t_end_s": case_n.t_end, "stderr_notes": res["stderr_notes"]}
    rpt = d / "model_rpt.txt"
    if rpt.exists():
        info.update(parse_rpt(rpt))
    h5 = d / "surface.h5"
    if res["returncode"] != 0 or not h5.exists():
        info["status"] = f"FAILED rc={res['returncode']}: {res['stderr_tail']}"
        info_path.write_text(json.dumps(info, indent=1), encoding="utf-8")
        return info
    info.update(analyse_h5(case_n, h5, d))   # a failure here keeps surface.h5
    info["status"] = "ok"
    h5.unlink(missing_ok=True)
    (d / "model.out").unlink(missing_ok=True)
    if not keep_deck:
        inp.unlink(missing_ok=True)
    info_path.write_text(json.dumps(info, indent=1), encoding="utf-8")
    return info


def analyse_h5(case, h5_path: Path, d: Path) -> dict:
    from harness.readers import Surface2DOutput
    nx = case.nx
    with Surface2DOutput(h5_path) as srf:
        t_all = elapsed_seconds(srf.times)
        fx, fy, fz = srf.face_x, srf.face_y, srf.face_z
        depth = srf.face_series("depth")
        vx = srf.face_series("vx")
        vy = srf.face_series("vy")
    ny = gen2d.strip_ny(case)
    dx, dy = case.L / nx, case.W2d / ny
    area = 0.5 * dx * dy
    a_domain = case.L * case.W2d
    assert fx.size == 2 * nx * ny, (fx.size, nx, ny)
    scheme = d.name.split("_")[0]
    info: dict = {"h5_depth_dtype": str(depth.dtype),
                  "h5_coord_dtype": str(fz.dtype),
                  "output_times_s": [round(float(t), 6) for t in t_all[:3]]
                  + ["..."] + [round(float(t), 6) for t in t_all[-2:]],
                  "n_frames": int(t_all.size), "area_cell_m2": area,
                  "area_domain_m2": a_domain}
    rows, frows, tmis, idxs = [], [], [], []
    for tc in case.compare_times:
        p = int(np.argmin(np.abs(t_all - tc)))
        idxs.append(p)
        tmis.append(float(t_all[p] - tc))
        out = error_rows(case, fx, fy, fz, depth[p], vx[p], vy[p],
                         float(t_all[p]), area, a_domain, dx)
        for (var, mask, norm), v in out.items():
            rows.append([case.id, scheme, nx, dx, tc, float(t_all[p]), var,
                         mask, norm, f"{v:.12e}"])
        for name, (num, ex) in functionals(case, fx, fy, depth[p],
                                           float(t_all[p]), area).items():
            frows.append([case.id, scheme, nx, dx, tc, float(t_all[p]), name,
                          f"{num:.12e}", f"{ex:.12e}"])
    info["compare_time_mismatch_s"] = tmis
    info["compare_times_used_s"] = [float(t) for t in case.compare_times]
    _write_csv(d / "errors.csv", ["case", "scheme", "nx", "dx_m", "t_cmp_s",
                                  "t_out_s", "variable", "mask", "norm",
                                  "value"], rows)
    if frows:
        _write_csv(d / "functionals.csv",
                   ["case", "scheme", "nx", "dx_m", "t_cmp_s", "t_out_s",
                    "functional", "numerical", "exact"], frows)
    # compressed field extract: compare-time frames (Sampson: every frame)
    sel = list(range(t_all.size)) if case.id == "sampson-canal-2d" else idxs
    np.savez_compressed(d / "extract.npz", face_x=fx, face_y=fy, face_z=fz,
                        area=np.array(area), frame_index=np.array(sel),
                        t_out_s=t_all[sel], depth=depth[sel], vx=vx[sel],
                        vy=vy[sel], t_cmp_s=np.array(case.compare_times))
    info["extract_npz_bytes"] = (d / "extract.npz").stat().st_size
    try:
        info["strip_metrics"] = strip_metrics(case, h5_path)
    except Exception as exc:                      # noqa: BLE001 - informational
        info["strip_metrics"] = f"unavailable: {exc}"
    if case.id.startswith("lake-at-rest"):
        info["lake"] = lake_stats(case, fz, depth, vx, vy, t_all)
    if case.id == "sampson-canal-2d":
        shore_rows(case, fx, depth, t_all, d, scheme)
    return info


def strip_metrics(case, h5_path):
    from . import runcase2d
    from .runcase import _analytic_metrics
    res = runcase2d.extract_for_case(case, h5_path)
    am = _analytic_metrics(case, res)
    return {k: (None if isinstance(v, float) and not np.isfinite(v) else v)
            for k, v in am.items()}


def lake_stats(case, fz, depth, vx, vy, t_all):
    eta0 = case.downstream.eta
    wet = depth > 0.0
    eta_dev = np.where(wet, np.abs(fz + depth - eta0), 0.0)
    spd = np.where(wet, np.sqrt(vx ** 2 + vy ** 2), 0.0)
    return {"eta0_m": eta0,
            "initial_max_abs_eta_dev_m": float(eta_dev[0].max()),
            "max_abs_eta_dev_end_m": float(eta_dev[-1].max()),
            "max_abs_eta_dev_run_m": float(eta_dev.max()),
            "max_speed_first_frame_ms": float(spd[0].max()),
            "max_speed_end_ms": float(spd[-1].max()),
            "max_speed_run_ms": float(spd.max()),
            "n_wet_end": int(wet[-1].sum()), "t_end_out_s": float(t_all[-1]),
            "n_frames": int(depth.shape[0])}


def shore_rows(case, fx, depth, t_all, d, scheme):
    num = numerical_shorelines(fx, depth, case.nx, case.L, SHORE_THR)
    film = numerical_shorelines(fx, depth, case.nx, case.L, FILM_THR)
    rows = []
    for p, t in enumerate(t_all):
        xl, xr = analytic_contour(float(t), SHORE_THR)
        fl, fr = analytic_contour(float(t), FILM_THR)
        zl, zr = an.sampson_shore(float(t), tau=0.0)
        rows.append([case.id, scheme, case.nx, case.L / case.nx, float(t),
                     num[p, 0], num[p, 1], xl, xr, num[p, 0] - xl,
                     num[p, 1] - xr, film[p, 0], film[p, 1], fl, fr,
                     film[p, 0] - fl, film[p, 1] - fr, zl, zr])
    _write_csv(d / "shoreline.csv",
               ["case", "scheme", "nx", "dx_m", "t_s", "x_left_num_m",
                "x_right_num_m", "x_left_an_m", "x_right_an_m", "err_left_m",
                "err_right_m", "film_left_num_m", "film_right_num_m",
                "film_left_an_m", "film_right_an_m", "film_err_left_m",
                "film_err_right_m", "x_left_zero_depth_an_m",
                "x_right_zero_depth_an_m"], rows)


def _write_csv(path: Path, header, rows) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


# ── driver ──────────────────────────────────────────────────────────────────
def run(cases_glob=None, schemes=None, levels=None, max_est_s=1800.0,
        force=False) -> int:
    import fnmatch
    schemes = schemes or list(SCHEMES)
    for cid, plan in CASE_PLAN.items():
        if cases_glob and not fnmatch.fnmatch(cid, cases_glob):
            continue
        lv = plan["levels"]
        if levels:
            lv = tuple(lv[i - 1] for i in levels)
        for scheme in schemes:
            last_wall = None
            for k, nx in enumerate(lv):
                waited = 0
                while os.getloadavg()[0] > 12.0:      # other jobs: wait
                    if waited >= 1800:
                        print("load average > 12 for 30 min -- stopping")
                        return 3
                    time.sleep(60)
                    waited += 60
                est = None if last_wall is None else last_wall * 8.0
                if est is not None and est > max_est_s:
                    print(f"{cid} {scheme} nx={nx}: est {est:.0f}s > "
                          f"{max_est_s:.0f}s -> deferred to R2")
                    _write_deferred(cid, scheme, nx, est)
                    continue
                print(f"{cid} {scheme} nx={nx} (est {est}) ...", flush=True)
                info = run_level(cid, scheme, nx, force=force,
                                 keep_deck=(k == 0))
                print(f"   {info.get('status')} wall={info.get('wall_s')}s "
                      f"steps={info.get('steps')} evals={info.get('face_evals')}",
                      flush=True)
                last_wall = info.get("wall_s") or last_wall
                time.sleep(60.0 if (info.get("wall_s") or 0) > 300 else 10.0)
    return 0


def _write_deferred(cid, scheme, nx, est):
    d = level_dir(cid, scheme, nx)
    d.mkdir(parents=True, exist_ok=True)
    (d / "run_info.json").write_text(json.dumps(
        {"case": cid, "scheme": scheme, "nx": nx, "status": "deferred to R2",
         "estimated_wall_s": est, "threads": THREADS}, indent=1),
        encoding="utf-8")


# ── analysis ────────────────────────────────────────────────────────────────
def observed_orders(h, e):
    """Pairwise p for consecutive (coarse -> fine) and 3-level (Richardson)
    p with the extrapolated error e_ext = e1 - (e2-e1)/(r^p-1) where the
    error sequence is strictly decreasing. NO GCI for error norms: applied to
    an error norm Roache's asymptotic check reduces to e_fine/e_mid and
    GCI_fine to 1.25*(1 - e_ext/e_fine)."""
    out = []
    n = len(h)
    for i in range(n - 1):
        hc, hf, ec, ef = h[i], h[i + 1], e[i], e[i + 1]
        p = (float(np.log(ec / ef) / np.log(hc / hf))
             if min(ec, ef) > 0 else float("nan"))
        out.append({"kind": "pair", "h_coarse": hc, "h_fine": hf,
                    "e_coarse": ec, "e_fine": ef, "p": p,
                    "e_ext": float("nan"), "flag": ""})
    for i in range(n - 2):
        h3, h2, h1 = h[i], h[i + 1], h[i + 2]           # coarse, mid, fine
        e3, e2, e1 = e[i], e[i + 1], e[i + 2]
        r = h3 / h2
        rec = {"kind": "triple", "h_coarse": h3, "h_fine": h1, "e_coarse": e3,
               "e_fine": e1, "p": float("nan"), "e_ext": float("nan"),
               "flag": ""}
        if abs(h3 / h2 - h2 / h1) > 1e-9:
            rec["flag"] = "non-uniform ratio"
        elif not (e3 > e2 > e1 > 0):
            rec["flag"] = "non-monotone"
        else:
            p = float(np.log((e3 - e2) / (e2 - e1)) / np.log(r))
            rec["p"] = p
            if p <= 0:
                rec["flag"] = "p <= 0"
            else:
                rec["e_ext"] = float(e1 - (e2 - e1) / (r ** p - 1.0))
                rec["flag"] = ("monotone" if rec["e_ext"] > 0 else
                               "monotone; e_ext < 0 (extrapolation overshoots "
                               "zero, not meaningful)")
        out.append(rec)
    return out


def functional_gci(scheme, f3, f2, f1, exact, r=RATIO):
    """Roache GCI (Fs = 1.25) for a SOLUTION FUNCTIONAL with values at the
    coarse (f3), mid (f2), fine (f1) levels. Reported with the observed
    3-level p (where the difference sequence is monotone and p > 0) and with
    the formal order of the scheme (1 for o1, 2 for o2). With the observed p
    the asymptotic ratio GCI23/(r^p GCI12) is f1/f2 identically, so only
    the formal-order ratio is reported. Absolute values are in the units of f."""
    d32, d21 = f3 - f2, f2 - f1
    rec = {"p_obs": float("nan"), "f_ext": float("nan"),
           "gci_obs_abs": float("nan"), "gci_obs_rel": float("nan"),
           "gci_formal_abs": float("nan"), "asym_ratio_formal": float("nan"),
           "err_fine_vs_exact": f1 - exact, "flag": ""}
    pf = FORMAL_ORDER[scheme]
    if d21 != 0 and np.isfinite(d21) and np.isfinite(d32):
        rec["gci_formal_abs"] = FS_GCI * abs(d21) / (r ** pf - 1.0)
        if f2 != 0 and f1 != 0:
            rec["asym_ratio_formal"] = ((abs(d32) / abs(f2))
                                        / (r ** pf * abs(d21) / abs(f1)))
    if d32 * d21 > 0:
        p = float(np.log(abs(d32 / d21)) / np.log(r))
        rec["p_obs"] = p
        if p > 0:
            rec["f_ext"] = float(f1 - d21 / (r ** p - 1.0))
            rec["gci_obs_abs"] = FS_GCI * abs(d21) / (r ** p - 1.0)
            rec["gci_obs_rel"] = rec["gci_obs_abs"] / abs(f1) if f1 else float("nan")
            rec["flag"] = "monotone"
        else:
            rec["flag"] = "p <= 0"
    else:
        rec["flag"] = "non-monotone"
    return rec


def _read_all(pattern):
    rows = []
    for p in sorted(LEVELS_DIR.glob(pattern)):
        with open(p, encoding="utf-8", newline="") as f:
            rows.extend(list(csv.DictReader(f)))
    return rows


def analyze() -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    runs = [json.loads(p.read_text(encoding="utf-8"))
            for p in sorted(LEVELS_DIR.glob("*/*/run_info.json"))]
    err = _read_all("*/*/errors.csv")
    hdr = ["case", "scheme", "nx", "dx_m", "t_cmp_s", "t_out_s", "variable",
           "mask", "norm", "value"]
    _write_csv(REPORT_DIR / "errors.csv", hdr,
               [[r[k] for k in hdr] for r in err])
    rhdr = ["case", "scheme", "nx", "dx_m", "n_cells", "strip_rows", "wall_s",
            "threads", "cpu_model", "engine_commit", "steps", "face_evals",
            "avg_dt_s", "continuity_pct", "t_end_s", "loadavg_1m_before",
            "status", "compare_times_used_s", "compare_time_mismatch_s",
            "output_times_s", "n_frames", "extract_npz_bytes", "rpt_notes",
            "stderr_notes"]
    _write_csv(REPORT_DIR / "runs.csv", rhdr,
               [[(json.dumps(i.get(k)) if isinstance(i.get(k), (list, dict))
                  else i.get(k, "")) for k in rhdr] for i in runs])

    # lake-at-rest summary
    lhdr = ["case", "scheme", "nx", "initial_max_abs_eta_dev_m",
            "max_abs_eta_dev_end_m", "max_abs_eta_dev_run_m",
            "max_speed_first_frame_ms", "max_speed_end_ms", "max_speed_run_ms"]
    _write_csv(REPORT_DIR / "lake_rest.csv", lhdr,
               [[i["case"], i["scheme"], i["nx"]] + [i["lake"][k] for k in lhdr[3:]]
                for i in runs if "lake" in i])

    # orders (error norms): pair p, 3-level p, Richardson e_ext. No GCI.
    by = {}
    for r in err:
        if r["variable"] == "meta":
            continue
        key = (r["case"], r["scheme"], r["t_cmp_s"], r["variable"], r["mask"],
               r["norm"])
        by.setdefault(key, {})[int(r["nx"])] = float(r["value"])
    ohdr = ["case", "scheme", "t_cmp_s", "variable", "mask", "norm", "kind",
            "h_coarse_m", "h_fine_m", "e_coarse", "e_fine", "p_observed",
            "e_richardson_extrapolated", "flag"]
    orows = []
    for key, dd in sorted(by.items()):
        if key[5] in ("L1_over_A", "L2_over_sqrtA"):
            continue                       # same orders as L1/L2 (constant scale)
        nxs = sorted(dd)
        if len(nxs) < 2:
            continue
        L = case_by_id(key[0]).L
        h = [L / n for n in nxs]
        e = [dd[n] for n in nxs]
        for rec in observed_orders(h, e):
            orows.append([*key, rec["kind"], rec["h_coarse"], rec["h_fine"],
                          rec["e_coarse"], rec["e_fine"], rec["p"],
                          rec["e_ext"], rec["flag"]])
    _write_csv(REPORT_DIR / "orders.csv", ohdr, orows)

    # functionals + Roache GCI
    fr = _read_all("*/*/functionals.csv")
    fhdr = ["case", "scheme", "nx", "dx_m", "t_cmp_s", "t_out_s", "functional",
            "numerical", "exact"]
    _write_csv(REPORT_DIR / "functionals.csv", fhdr,
               [[r[k] for k in fhdr] for r in fr])
    fby = {}
    for r in fr:
        fby.setdefault((r["case"], r["scheme"], r["t_cmp_s"], r["functional"]),
                       {})[int(r["nx"])] = (float(r["numerical"]), float(r["exact"]))
    ghdr = ["case", "scheme", "t_cmp_s", "functional", "f_coarse", "f_mid",
            "f_fine", "exact", "err_fine_vs_exact", "p_observed", "f_richardson",
            "gci_fine_observed_abs", "gci_fine_observed_rel",
            "gci_fine_formal_order_abs", "asymptotic_ratio_formal_order",
            "flag"]
    grows = []
    for key, dd in sorted(fby.items()):
        nxs = sorted(dd)
        if len(nxs) != 3:
            continue
        f3, f2, f1 = (dd[n][0] for n in nxs)
        ex = dd[nxs[-1]][1]
        g = functional_gci(key[1], f3, f2, f1, ex)
        grows.append([*key, f3, f2, f1, ex, g["err_fine_vs_exact"], g["p_obs"],
                      g["f_ext"], g["gci_obs_abs"], g["gci_obs_rel"],
                      g["gci_formal_abs"], g["asym_ratio_formal"], g["flag"]])
    _write_csv(REPORT_DIR / "functionals_gci.csv", ghdr, grows)

    # log-log plots: depth h, last compare time, L1/L2/Linf; all (solid) and
    # interior (dotted, open) where defined
    for cid in CASE_PLAN:
        sel = {k: v for k, v in by.items() if k[0] == cid and k[3] == "h"}
        if not sel:
            continue
        tmax = max(float(k[2]) for k in sel)
        fig, axs = plt.subplots(1, 3, figsize=(13, 4))
        L = case_by_id(cid).L
        for ax, norm in zip(axs, ("L1", "L2", "Linf")):
            first = None
            for scheme, ls in (("o1", "-o"), ("o2", "--s")):
                for mask, st in (("all", ls), ("interior", ":" + ls[-1])):
                    dd = next((v for k, v in sel.items() if k[1] == scheme
                               and float(k[2]) == tmax and k[4] == mask
                               and k[5] == norm), None)
                    if not dd or not any(v > 0 for v in dd.values()):
                        continue
                    nxs = sorted(dd)
                    h = np.array([L / n for n in nxs])
                    e = np.array([dd[n] for n in nxs])
                    ax.loglog(h, e, st, mfc="none" if mask == "interior" else None,
                              label=f"{scheme} {mask}")
                    if first is None and mask == "all":
                        first = (h, e)
            if first is not None:
                h, e = first
                for sl, st in ((1, "k:"), (2, "k-.")):
                    ax.loglog(h, e[0] * (h / h[0]) ** sl, st, lw=0.8,
                              label=f"slope {sl}")
            ax.set_title(f"{cid}\n{norm} of depth h, t={tmax:g} s", fontsize=9)
            ax.set_xlabel("h = dx (m)")
            ax.set_ylabel(f"{norm}(h), absolute")
            ax.grid(True, which="both", alpha=0.3)
        axs[0].legend(fontsize=7)
        fig.tight_layout()
        fig.savefig(REPORT_DIR / f"loglog_{cid}.png", dpi=110)
        plt.close(fig)

    # Sampson shoreline error over time (tau = 0 limit only)
    srows = _read_all("sampson-canal-2d/*/shoreline.csv")
    if srows:
        shdr = list(srows[0].keys())
        _write_csv(REPORT_DIR / "sampson_shoreline_error_vs_time.csv", shdr,
                   [[r[k] for k in shdr] for r in srows])
        fig, axs = plt.subplots(2, 2, figsize=(13, 7), sharex=True)
        for ci, (lab, kl, kr) in enumerate(
                (("0.1 m contour (primary)", "err_left_m", "err_right_m"),
                 ("1 mm contour (film)", "film_err_left_m", "film_err_right_m"))):
            for si, scheme in enumerate(("o1", "o2")):
                ax = axs[ci, si]
                for nx in sorted({int(r["nx"]) for r in srows}):
                    rr = [r for r in srows if r["scheme"] == scheme
                          and int(r["nx"]) == nx]
                    if not rr:
                        continue
                    t = np.array([float(r["t_s"]) for r in rr])
                    dx = float(rr[0]["dx_m"])
                    ax.plot(t, [float(r[kl]) for r in rr], "-",
                            label=f"left dx={dx:g}")
                    ax.plot(t, [float(r[kr]) for r in rr], "--",
                            label=f"right dx={dx:g}")
                ax.axhline(0, color="k", lw=0.5)
                ax.set_title(f"{scheme}: {lab}, tau=0 limit", fontsize=9)
                ax.grid(True, alpha=0.3)
                ax.set_ylabel("shoreline error (m)")
        axs[1, 0].set_xlabel("t (s)")
        axs[1, 1].set_xlabel("t (s)")
        axs[0, 0].legend(fontsize=6, ncol=2)
        fig.tight_layout()
        fig.savefig(REPORT_DIR / "sampson_shoreline_error_vs_time.png", dpi=110)
        plt.close(fig)
    print(f"analysis written to {REPORT_DIR}")


def main(argv: list[str]) -> int:
    import argparse
    ap = argparse.ArgumentParser(prog="convergence-2d")
    ap.add_argument("action", choices=("run", "analyze"))
    ap.add_argument("--cases", default=None)
    ap.add_argument("--schemes", default=None)
    ap.add_argument("--levels", default=None,
                    help="1-based level indices, e.g. 1,2")
    ap.add_argument("--max-est-s", type=float, default=1800.0)
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args(argv)
    if a.action == "analyze":
        analyze()
        return 0
    return run(a.cases, a.schemes.split(",") if a.schemes else None,
               [int(x) for x in a.levels.split(",")] if a.levels else None,
               a.max_est_s, a.force)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
