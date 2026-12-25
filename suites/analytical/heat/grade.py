#!/usr/bin/env python3
"""Graders of the heat cases: engine series against the committed references.

Each grader takes plain arrays (so the tests can feed it synthetic output),
reads the case's ``reference.csv`` and proposed tolerances, and returns a
dict with the measured errors, the limits and a verdict. Nothing here runs an
engine or reads an engine file.

The engine writes water temperature for nodes and links, and ground-layer
temperature on the mesh. It does not write the temperature of a conduit's bed
zone anywhere a command-line run can reach (the state is held only in the
checkpoint archive), so the two bed cases are graded as follows:

    two-body   the water temperature is graded. The bed temperature implied
               by the water's own heat balance is reported, not graded.
    daily      the bed response is inferred from the heat balance of the
               water in a reach with steady through-flow, and that inferred
               response is graded. The cell says so.
"""
from __future__ import annotations

import csv
import math
from pathlib import Path

import numpy as np

from . import cases as C
from . import references as R

HOUR = 3600.0
RHO_C = R.WATER_DENSITY * R.WATER_SPECIFIC_HEAT


def reference_rows(case_id: str, cases_dir: Path | None = None) -> list[dict]:
    """The rows of a case's committed ``reference.csv``; numbers as floats."""
    path = Path(cases_dir or C.CASES_DIR) / case_id / "reference.csv"
    with open(path, newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(line for line in fh if not line.startswith("#")))
    out = []
    for row in rows:
        rec = {}
        for k, v in row.items():
            try:
                rec[k] = float(v)
            except ValueError:
                rec[k] = v
        out.append(rec)
    return out


def tolerance(case_id: str) -> dict:
    """The proposed limits of a case, from the registry (never changed here)."""
    case = next(c for c in C.CASES if c.id == case_id)
    return {k: v for k, v in case.tolerance.items() if k != "basis"}


def _at(times, values, t, atol: float = 1.0e-6):
    """The value reported at time ``t`` (same unit as ``times``)."""
    i = int(np.argmin(np.abs(times - t)))
    if abs(times[i] - t) > atol:
        raise ValueError(f"no report at t = {t:g}")
    return float(values[i])


def _finite(*arrays) -> None:
    for a in arrays:
        if not np.all(np.isfinite(a)):
            raise ValueError("non-finite value in the engine series")


def harmonic(t_s, y, omega: float = R.OMEGA_DAY):
    """Least-squares mean and phasor p of y = mean + Im(p exp(i omega t)).

    |p| is the amplitude; a signal that lags another has the smaller phase.
    Also returns the root-mean-square residual of the fit.
    """
    t_s, y = np.asarray(t_s, float), np.asarray(y, float)
    a = np.column_stack([np.ones_like(t_s), np.sin(omega * t_s), np.cos(omega * t_s)])
    coef = np.linalg.lstsq(a, y, rcond=None)[0]
    resid = float(np.sqrt(np.mean((y - a @ coef) ** 2)))
    return float(coef[0]), complex(coef[1], coef[2]), resid


def _whole_days(t_s, period: float = R.DAY):
    """Mask of the last whole number of periods in an evenly reported series."""
    t_s = np.asarray(t_s, float)
    step = float(np.median(np.diff(t_s)))
    n = int(math.floor((t_s[-1] - t_s[0] + step) / period + 1.0e-9))
    if n < 1:
        raise ValueError("the series does not cover one whole day")
    return t_s > t_s[-1] - n * period + 0.5 * step


def _verdict(checks: dict) -> str:
    return "PASS" if all(checks.values()) else "FAIL"


# ── 1. pond ─────────────────────────────────────────────────────────────────
POND_ID = "pond-equilibrium-temperature"
POND_FIT_HOURS = (160.0, 240.0)       # the last third of the ten tabulated days


def grade_pond(t_h, temp_c, forcing: str) -> dict:
    """Final temperature, tabulated series and e-folding time of one pond run.

    ``t_h`` are hours since the start, hourly. The e-folding time is fitted
    to ln|T - T_final| over the last third of the ten tabulated days, with
    the run's own final temperature as the asymptote, so that an offset in
    the equilibrium does not leak into the rate.
    """
    t_h, temp_c = np.asarray(t_h, float), np.asarray(temp_c, float)
    _finite(t_h, temp_c)
    rows = [r for r in reference_rows(POND_ID) if r["forcing"] == forcing]
    if not rows:
        raise ValueError(f"no reference rows for forcing {forcing!r}")
    tol = tolerance(POND_ID)
    t_eq, tau_h = rows[0]["t_equilibrium_c"], rows[0]["time_constant_h"]
    if t_h[-1] < 10.0 * tau_h:
        raise ValueError(f"run of {t_h[-1]:g} h is shorter than ten time constants "
                         f"({10.0 * tau_h:.0f} h)")
    final = float(temp_c[-1])
    series = max(abs(_at(t_h, temp_c, r["t_h"]) - r["t_water_c"])
                 for r in rows if r["t_h"] > 0.0)
    win = (t_h >= POND_FIT_HOURS[0] - 1e-9) & (t_h <= POND_FIT_HOURS[1] + 1e-9)
    if win.sum() < 10:
        raise ValueError("too few reports in the fit window of the time constant")
    gap = np.abs(temp_c[win] - final)
    if np.all(gap > 0.0):
        tau_fit = float(-1.0 / np.polyfit(t_h[win], np.log(gap), 1)[0])
        tau_err = abs(tau_fit - tau_h) / tau_h
    else:
        # the water is already at its final value inside the window, where
        # the reference is still approaching: no rate to fit, and a failure
        tau_fit = tau_err = None
    out = {"equilibrium_c": final, "equilibrium_abs_err_c": abs(final - t_eq),
           "series_max_abs_err_c": series, "time_constant_h": tau_fit,
           "time_constant_frac_err": tau_err, "tolerance": tol}
    out["verdict"] = _verdict({
        "eq": out["equilibrium_abs_err_c"] <= tol["equilibrium_abs_c"],
        "series": series <= tol["series_abs_c"],
        "tau": tau_err is not None and tau_err <= tol["time_constant_frac"]})
    return out


# ── 2. two-body relaxation ──────────────────────────────────────────────────
TWO_BODY_ID = "bed-two-body-relaxation"


def _two_body_rows(v_hyp: float) -> list[dict]:
    rows = [r for r in reference_rows(TWO_BODY_ID)
            if math.isclose(r["v_hyp_m_per_s"], v_hyp, rel_tol=1e-9, abs_tol=1e-15)]
    if not rows:
        raise ValueError(f"no reference rows for v_hyp = {v_hyp:g}")
    return rows


def grade_two_body(t_h, t_water_c, v_hyp: float, hydraulic_radius: float | None = None) -> dict:
    """Water temperature of the still reach against ``t_water_c``.

    The bed temperature is not an engine output. With ``hydraulic_radius``
    (volume over bed contact area, from the run's own reported volume and
    depth) the bed temperature implied by the water's heat balance,

        T_b = T_w + (rho c_p R / G_wb) dT_w/dt,

    is compared with ``t_bed_c`` and reported under ``implied_bed_*``. It is
    a diagnostic and does not enter the verdict: it is the water series seen
    through the equation under test, not a second observation.
    """
    t_h, t_water_c = np.asarray(t_h, float), np.asarray(t_water_c, float)
    _finite(t_h, t_water_c)
    rows = _two_body_rows(v_hyp)
    tol = tolerance(TWO_BODY_ID)
    err = max(abs(_at(t_h, t_water_c, r["t_h"]) - r["t_water_c"])
              for r in rows if r["t_h"] > 0.0)
    out = {"water_max_abs_err_c": err, "bed_max_abs_err_c": None,
           "energy_closure_frac": None, "tolerance": tol,
           "verdict": "PASS" if err <= tol["temperature_abs_c"] else "FAIL"}
    if hydraulic_radius:
        g_wb = R.bed_conductances(R.BED_THICKNESS, v_hyp)[0]
        scale = RHO_C * hydraulic_radius / g_wb
        step_h = float(np.median(np.diff(t_h)))
        worst = 0.0
        for r in rows:
            if r["t_h"] < step_h or r["t_h"] > t_h[-1] - step_h:
                continue
            rate = (_at(t_h, t_water_c, r["t_h"] + step_h)
                    - _at(t_h, t_water_c, r["t_h"] - step_h)) / (2.0 * step_h * HOUR)
            implied = _at(t_h, t_water_c, r["t_h"]) + scale * rate
            worst = max(worst, abs(implied - r["t_bed_c"]))
        out["implied_bed_max_abs_err_c"] = worst
    return out


# ── 3. bed under a daily cycle ──────────────────────────────────────────────
DAILY_ID = "bed-daily-signal"
#: A variant is graded only when the heat balance of the water, with the bed
#: switched off, closes to within this share of the amplitude-ratio limit.
DAILY_RESOLUTION_SHARE = 0.5


def _daily_row(y_bed: float, v_hyp: float) -> dict:
    for r in reference_rows(DAILY_ID):
        if (math.isclose(r["bed_thickness_m"], y_bed, rel_tol=1e-9)
                and math.isclose(r["v_hyp_m_per_s"], v_hyp, rel_tol=1e-9, abs_tol=1e-15)):
            return r
    raise ValueError(f"no reference row for bed {y_bed:g} m, v_hyp {v_hyp:g}")


def water_balance(t_s, t_up_c, t_water_c, flow, volume, bed_area) -> dict:
    """Heat the water of a mixed reach gives up, from what the engine reports.

    For one mixed body of volume V fed at flow Q with water at T_up,

        rho c_p V dT_w/dt = rho c_p Q (T_up - T_w) - A_bed q

    so the flux q from water to bed follows from the two reported
    temperatures. Per unit bed area, with phasors over whole days:

        q_hat = F (p_up - p_w) - i omega C p_w,   F = rho c_p Q / A_bed,
                                                  C = rho c_p V / A_bed
        q_mean = F (mean_up - mean_w)
    """
    t_s = np.asarray(t_s, float)
    t_up_c, t_water_c = np.asarray(t_up_c, float), np.asarray(t_water_c, float)
    _finite(t_s, t_up_c, t_water_c)
    keep = _whole_days(t_s)
    m_up, p_up, r_up = harmonic(t_s[keep], t_up_c[keep])
    m_w, p_w, r_w = harmonic(t_s[keep], t_water_c[keep])
    f = RHO_C * flow / bed_area
    cap = RHO_C * volume / bed_area
    q_hat = f * (p_up - p_w) - 1j * R.OMEGA_DAY * cap * p_w
    return {"mean_up": m_up, "p_up": p_up, "resid_up": r_up,
            "mean_w": m_w, "p_w": p_w, "resid_w": r_w,
            "q_hat": q_hat, "q_mean": f * (m_up - m_w),
            "flux_amplitude_per_degc": abs(q_hat) / abs(p_w)}


def grade_daily(t_s, t_up_c, t_water_c, flow, volume, bed_area, y_bed: float,
                v_hyp: float, control_flux_per_degc: float | None) -> dict:
    """Bed amplitude ratio, lag and mean, inferred from the water's heat balance.

    The inferred bed temperature is T_b = T_w - q / G_wb with q from
    ``water_balance`` and G_wb from the reference table. The mean is compared
    at the simulated water mean: the table's mean is for a water mean of
    ``cases.DS_TM``, and (T_bm - T_gr) / (T_m - T_gr) is the same at any mean.

    ``control_flux_per_degc`` is ``flux_amplitude_per_degc`` of the same reach
    run with the bed off, where the true flux is zero: what the inference
    cannot resolve. Divided by G_wb and by the reference amplitude ratio it
    is the resolution of the amplitude ratio; a variant whose resolution is
    worse than ``DAILY_RESOLUTION_SHARE`` of the limit, or that has no
    control, is not graded (verdict SKIP).
    """
    ref = _daily_row(y_bed, v_hyp)
    tol = tolerance(DAILY_ID)
    b = water_balance(t_s, t_up_c, t_water_c, flow, volume, bed_area)
    g_wb = ref["g_wb_w_per_m2_k"]
    p_w, p_b = b["p_w"], b["p_w"] - b["q_hat"] / g_wb
    ratio = abs(p_b) / abs(p_w)
    lag_h = math.remainder(np.angle(p_w) - np.angle(p_b), 2.0 * math.pi) / R.OMEGA_DAY / HOUR
    mean_b = b["mean_w"] - b["q_mean"] / g_wb
    mean_ref = C.BED_TGR + ((ref["mean_bed_temperature_c"] - C.BED_TGR)
                            / (C.DS_TM - C.BED_TGR) * (b["mean_w"] - C.BED_TGR))
    out = {
        "water_mean_c": b["mean_w"], "water_amplitude_c": abs(p_w),
        "water_fit_residual_c": b["resid_w"],
        "inflow_mean_c": b["mean_up"], "inflow_amplitude_c": abs(b["p_up"]),
        "inflow_fit_residual_c": b["resid_up"],
        "flux_amplitude_w_per_m2_per_c": b["flux_amplitude_per_degc"],
        "flux_amplitude_frac_err": abs(b["flux_amplitude_per_degc"]
                                       - ref["flux_amplitude_w_per_m2_per_c"])
        / ref["flux_amplitude_w_per_m2_per_c"],
        "amplitude_ratio": ratio,
        "amplitude_ratio_frac_err": abs(ratio - ref["amplitude_ratio"]) / ref["amplitude_ratio"],
        "lag_h": lag_h, "lag_abs_err_h": abs(lag_h - ref["lag_h"]),
        "mean_bed_c": mean_b, "mean_bed_abs_err_c": abs(mean_b - mean_ref),
        "tolerance": tol,
    }
    if control_flux_per_degc is None:
        out.update(verdict="SKIP", resolution_frac=None,
                   note="no control run: the resolution of the inference is unknown")
        return out
    out["control_flux_w_per_m2_per_c"] = control_flux_per_degc
    out["resolution_frac"] = control_flux_per_degc / g_wb / ref["amplitude_ratio"]
    if out["resolution_frac"] > DAILY_RESOLUTION_SHARE * tol["amplitude_ratio_frac"]:
        out["verdict"] = "SKIP"
        out["note"] = ("the water's heat balance does not resolve this bed's "
                       "response to the proposed limit")
        return out
    out["verdict"] = _verdict({
        "ratio": out["amplitude_ratio_frac_err"] <= tol["amplitude_ratio_frac"],
        "lag": out["lag_abs_err_h"] <= tol["lag_h"],
        "mean": out["mean_bed_abs_err_c"] <= tol["mean_temperature_abs_c"]})
    return out


# ── 4. ground column ────────────────────────────────────────────────────────
GROUND_ID = "ground-column-daily-signal"
GROUND_MIN_RATIO = 0.05


def grade_ground(t_s, depth_m, temp_c, alpha: float) -> dict:
    """Amplitude ratio and lag at the tabulated depths, and the damping depth.

    ``temp_c`` is [time, layer] at the layer centres ``depth_m``; ``t_s`` is
    seconds from a midnight, so that the surface is ``cases.GC_TM`` +
    ``cases.GC_DT`` sin(omega t). The surface amplitude is the prescribed one.
    A tabulated depth lies between two layer centres; ln(amplitude) and lag
    are linear in depth for the wave, so both are interpolated linearly.
    """
    t_s, depth_m = np.asarray(t_s, float), np.asarray(depth_m, float)
    temp_c = np.asarray(temp_c, float)
    _finite(t_s, depth_m, temp_c)
    rows = [r for r in reference_rows(GROUND_ID)
            if math.isclose(r["diffusivity_m2_per_s"], alpha, rel_tol=1e-9)]
    if not rows:
        raise ValueError(f"no reference rows for diffusivity {alpha:g}")
    tol = tolerance(GROUND_ID)
    keep = _whole_days(t_s)
    amp, phase = [], []
    for j in range(len(depth_m)):
        _mean, p, _resid = harmonic(t_s[keep], temp_c[keep, j])
        amp.append(abs(p))
        phase.append(np.angle(p))
    ratio = np.array(amp) / C.GC_DT
    lag_h = -np.unwrap(np.array(phase)) / R.OMEGA_DAY / HOUR
    worst_ratio = worst_lag = 0.0
    graded = 0
    for r in rows:
        z = r["z_m"]
        if z <= 0.0 or r["amplitude_ratio"] <= GROUND_MIN_RATIO:
            continue
        if not depth_m[0] <= z <= depth_m[-1]:
            raise ValueError(f"no layers around the tabulated depth {z:g} m")
        got_ratio = math.exp(float(np.interp(z, depth_m, np.log(ratio))))
        got_lag = float(np.interp(z, depth_m, lag_h))
        worst_ratio = max(worst_ratio, abs(got_ratio - r["amplitude_ratio"]) / r["amplitude_ratio"])
        worst_lag = max(worst_lag, abs(got_lag - r["lag_h"]))
        graded += 1
    d_ref = rows[0]["damping_depth_m"]
    fit = np.exp(-depth_m / d_ref) > GROUND_MIN_RATIO
    slope = float(np.polyfit(depth_m[fit], np.log(ratio[fit]), 1)[0])
    # an amplitude that does not fall with depth has no damping depth
    d_fit = -1.0 / slope if slope < 0.0 else None
    d_err = abs(d_fit - d_ref) / d_ref if d_fit else None
    out = {"amplitude_ratio_max_frac_err": worst_ratio, "lag_max_abs_err_h": worst_lag,
           "damping_depth_m": d_fit, "damping_depth_frac_err": d_err,
           "depths_graded": graded, "tolerance": tol}
    out["verdict"] = _verdict({
        "ratio": worst_ratio <= tol["amplitude_ratio_frac"],
        "lag": worst_lag <= tol["lag_h"],
        "depth": d_err is not None and d_err <= tol["damping_depth_frac"]})
    return out
