"""Scoring for the A Coruña facility runs: metrics, bands and the convergence rule.

The rules are those of reports/y3_coruna/scoring_rules.md. This module reads a run folder
(written by run.py) and the reduced measurements (reference/, written by reduce.py) and
returns plain rows; report.py turns them into the CSVs, plots and tables.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REF = HERE / "reference"
FLOW_ELEMENTS = {  # measured column: model column
    "Inlet_1": "x_IN1", "Inlet_2": "x_IN2", "Inlet_3": "x_IN3", "Inlet_4": "x_IN4", "Outfall": "q_P1_5",
    "Roof_1": "r_ROOF1", "Roof_2": "r_ROOF2", "Roof_3": "r_ROOF3", "Roof_4": "r_ROOF4"}
STEADY_ELEMENTS = {"Inlet_5": "x_IN5", "In_Manhole_1": "x_MH_1", "In_Manhole_2": "x_MH_2",
                   "In_Manhole_3": "x_MH_3", "In_Manhole_4": "x_MH_4"}
GAUGES = [f"d_gauge_{i:02d}" for i in range(1, 10)]
STEADY_WINDOW = (300, 340)          # s of the measured clock
ROOF_CUT_S = 240                    # T1-T3 roof series were recorded under a shorter rain
DEPTH_BAND_M = 0.00013


def _table(path: Path) -> dict:
    with path.open(encoding="utf-8") as f:
        rows = list(csv.reader(f))
    cols = list(zip(*rows[1:]))
    return {h: np.array([float(x) if x != "" else np.nan for x in c]) for h, c in zip(rows[0], cols)}


def reference(test: str) -> dict:
    return _table(REF / f"{test}.csv")


def steady_reference() -> dict:
    with (REF / "steady.csv").open(encoding="utf-8") as f:
        return {r["test"]: {k[:-4]: float(v) for k, v in r.items() if k != "test"} for r in csv.DictReader(f)}


def zero_offsets() -> dict:
    with (REF / "zero_offset.csv").open(encoding="utf-8") as f:
        return {(r["test"], r["channel"]): (float(r["mean_0_100s_lps"]), float(r["drift_between_halves_lps"]))
                for r in csv.DictReader(f)}


def load_run(folder: Path) -> dict:
    info = json.loads((folder / "info.json").read_text(encoding="utf-8"))
    result = json.loads((folder / "result.json").read_text(encoding="utf-8"))
    s = _table(folder / "result.series.csv")
    i0 = int(round(info["t0"]))
    window = {k: v[i0:i0 + 600] for k, v in s.items()}            # the measured clock, 1 s blocks
    return dict(info=info, result=result, series=window, full=s)


def offset_term(test: str, channel: str, zero: dict) -> float:
    mean, drift = zero.get((test, channel), (0.0, 0.0))
    return abs(mean) if int(test[1:]) <= 6 else drift


def flow_band(value: float, test: str, channel: str, zero: dict) -> float:
    return 0.004 + 0.01 * abs(value) + offset_term(test, channel, zero)


def metrics(obs: np.ndarray, sim: np.ndarray) -> dict:
    ok = ~np.isnan(obs)
    o, s = obs[ok], sim[ok]
    t = np.arange(1, len(obs) + 1)[ok]
    if len(o) < 10:
        return {}
    nse = 1 - ((s - o) ** 2).sum() / ((o - o.mean()) ** 2).sum()
    r = np.corrcoef(o, s)[0, 1] if o.std() > 0 and s.std() > 0 else np.nan
    kge = 1 - np.sqrt((r - 1) ** 2 + (s.std() / o.std() - 1) ** 2 + (s.mean() / o.mean() - 1) ** 2) if o.mean() != 0 else np.nan
    return dict(nse=float(nse), kge=float(kge), mae=float(np.abs(s - o).mean()),
                peak_obs=float(o.max()), peak_sim=float(s.max()), peak_time_obs=float(t[o.argmax()]),
                peak_time_sim=float(t[s.argmax()]), vol_obs=float(o.sum()), vol_sim=float(s.sum()), n=int(len(o)))


def score_run(folder: Path) -> dict:
    """All scores of one run. Flows l/s, volumes litres, depths m."""
    run = load_run(folder)
    test = run["info"]["test"]
    ref, zero, S = reference(test), zero_offsets(), run["series"]
    flows, depths, steady = [], [], []
    for channel, col in FLOW_ELEMENTS.items():
        obs, sim = ref[channel + "_lps"].copy(), S[col]
        if channel.startswith("Roof") and test in ("T01", "T02", "T03"):
            obs[ROOF_CUT_S:] = np.nan
        m = metrics(obs, sim)
        if not m:
            continue
        off = offset_term(test, channel, zero)
        band_peak = flow_band(m["peak_obs"], test, channel, zero)
        band_vol = 0.01 * abs(m["vol_obs"]) + off * m["n"]
        m.update(test=test, element=channel, band_peak=band_peak, band_vol=band_vol,
                 peak_err=m["peak_sim"] - m["peak_obs"], vol_err=m["vol_sim"] - m["vol_obs"],
                 peak_time_err=m["peak_time_sim"] - m["peak_time_obs"])
        m["peak_in_band"] = abs(m["peak_err"]) <= band_peak
        m["vol_in_band"] = abs(m["vol_err"]) <= band_vol
        m["time_in_band"] = abs(m["peak_time_err"]) <= 2
        flows.append(m)
    for g in GAUGES:
        obs, sim = ref[g + "_m"], S[g]
        base = slice(60, 110)
        rise_o, rise_s = obs - np.nanmean(obs[base]), sim - sim[base].mean()
        depths.append(dict(test=test, gauge=g, mae=float(np.nanmean(np.abs(sim - obs))),
                           mae_rise=float(np.nanmean(np.abs(rise_s - rise_o))),
                           max_obs=float(np.nanmax(obs)), max_sim=float(sim.max()),
                           init_obs=float(np.nanmean(obs[base])), init_sim=float(sim[base].mean())))
    a, b = STEADY_WINDOW
    sr = steady_reference().get(test, {})
    for channel, col in STEADY_ELEMENTS.items():
        sim = float(S[col][a:b].mean())
        row = dict(test=test, element=channel, sim=sim)
        if channel in sr:
            row.update(obs=sr[channel], band=0.004 + 0.01 * sr[channel], err=sim - sr[channel])
            row["in_band"] = abs(row["err"]) <= row["band"]
        steady.append(row)
    if sr:
        row = dict(test=test, element="Manholes_sum", sim=sum(r["sim"] for r in steady if "Manhole" in r["element"]),
                   obs=sum(v for k, v in sr.items() if "Manhole" in k))
        row.update(band=0.004 + 0.01 * row["obs"], err=row["sim"] - row["obs"])
        row["in_band"] = abs(row["err"]) <= row["band"]
        steady.append(row)
    # whole-facility water balance over the whole simulation (litres)
    info, res, F = run["info"], run["result"], run["full"]
    roofs = sum(F[c].sum() for c in F if c.startswith("r_"))
    inflow = 0.0
    if int(test[1:]) > 6:
        inflow = 2 * info["build"].get("sd_lps", 1.0) * info["end"]
    balance = dict(test=test, rain_street=1000 * res["rain_on_street_m3"], roofs=float(roofs), surface_inflow=inflow,
                   to_sewer=1000 * sum(res["to_sewer_m3"].values()), outfall=float(F["q_P1_5"].sum()),
                   surface_left=1000 * res["final_surface_storage_m3"],
                   routing_pct=res["continuity_pct"]["routing"], surface_pct=res["continuity_pct"]["surface2d"],
                   runoff_pct=res["continuity_pct"]["runoff"],
                   max_step_spill_l=1000 * max(res["max_step_spill_m3"].values()),
                   outfall_at_window_start=float(run["series"]["q_P1_5"][:100].mean()))
    return dict(run=folder.name, test=test, info=info, result=res, flows=flows, depths=depths, steady=steady,
                balance=balance, series=S)


def cancellation(flows: list[dict]) -> dict:
    """Do the inlet errors cancel? Signed against absolute sums over inlets 1 to 4."""
    inl = [f for f in flows if f["element"].startswith("Inlet")]
    out = next(f for f in flows if f["element"] == "Outfall")
    return dict(test=out["test"], inlet_nse_mean=float(np.mean([f["nse"] for f in inl])), outfall_nse=out["nse"],
                inlet_kge_mean=float(np.mean([f["kge"] for f in inl])), outfall_kge=out["kge"],
                inlet_abs_vol_err_pct=float(np.mean([abs(f["vol_err"]) / abs(f["vol_obs"]) * 100 for f in inl])),
                outfall_vol_err_pct=out["vol_err"] / abs(out["vol_obs"]) * 100,
                inlet_abs_peak_err_pct=float(np.mean([abs(f["peak_err"]) / f["peak_obs"] * 100 for f in inl])),
                outfall_peak_err_pct=out["peak_err"] / out["peak_obs"] * 100,
                inlet_signed_sum_l=float(sum(f["vol_err"] for f in inl)),
                inlet_abs_sum_l=float(sum(abs(f["vol_err"]) for f in inl)),
                inlet_mae_sum=float(sum(f["mae"] for f in inl)), outfall_mae=out["mae"])


def settled(base: dict, half_cell: dict | None, half_step: dict | None, key: str, band: float) -> str:
    """'settled', 'not settled (cells|step|both)' or 'not shown'."""
    if half_cell is None or half_step is None:
        missing = [n for n, r in (("cells", half_cell), ("step", half_step)) if r is None]
        moved = [n for n, r in (("cells", half_cell), ("step", half_step)) if r is not None and abs(r[key] - base[key]) > band]
        return "not settled (" + ", ".join(moved) + ")" if moved else "not shown (" + ", ".join(missing) + ")"
    moved = [n for n, r in (("cells", half_cell), ("step", half_step)) if abs(r[key] - base[key]) > band]
    return "settled" if not moved else "not settled (" + ", ".join(moved) + ")"
