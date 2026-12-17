"""Score the sheffield.py runs against the measurements; write CSVs and plots.

Reads --run-dir/<stage>/<run>/{meta.json,result.json} and the corpus reference
tables. Writes into --output (default suites/coupling/reports/y2_sheffield/):

  runs.csv                      every run of every stage, as recorded
  martins_depths.csv            one row per run x gauge (model, measured, band)
  martins_summary.csv           one row per run (agreement count, errors, steadiness)
  martins_paper_metrics.csv     the paper's L2 per gauge and mean absolute difference
  exchange.csv                  one row per Rubinato / Co-UDlabs run
  unsteady.csv                  one row per replayed Rubinato unsteady test
  unsteady_series_T<n>.csv      measured and modelled exchange and depth, 1 s values
  *.png                         plots (needs matplotlib)

The rules are those of scoring_rules.md. Nothing is filtered: a run that is
missing or failed appears with its status.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
RUNS = REPO_ROOT / "results" / "coupling" / "y2_sheffield"
OUT = Path(__file__).resolve().parent / "reports" / "y2_sheffield"
MARTINS_REF = REPO_ROOT / "corpus/martins-2017/martins-2017-flume-t01/reference/steady_tests.csv"
RUBINATO_REF = REPO_ROOT / "corpus/rubinato-2017/rubinato-2017-flume-steady-s1/reference/table2_steady_exchange.csv"
COUDLABS_REF = REPO_ROOT / "corpus/coudlabs-uos-001/coudlabs-uos-001-ng-nsf-14/reference/no_grate_tests.csv"
UNSTEADY_REF = REPO_ROOT / "corpus/rubinato-2017/rubinato-2017-flume-unsteady-measured/reference"
OFFSET_MM = 3.7          # raw surface transducer minus Table 2 h_s in the Rubinato data (hypothesis for Martins)
SHAFT_AREA_M2, RIM_MM = 0.04523893421, 478.0
GAUGES = ["P0", "P1", "P2", "P3", "P4", "P5"]
CALIBRATION_MM = 0.109
STEADY_Q_PCT, STEADY_DEPTH_MM, CONTINUITY_PCT = 2.0, 0.2, 2.0
# Martins et al. (2017) Table 1: relative L2 per gauge and mean absolute difference (m)
PAPER = {"RNS": [0.144, 0.068, 0.518, 0.212, 0.076, 0.014, 0.0013],
         "RS": [0.130, 0.043, 0.101, 0.192, 0.158, 0.057, 0.0008],
         "HNS": [0.072, 0.049, 0.407, 0.190, 0.132, 0.015, 0.0011],
         "HS": [0.066, 0.044, 0.139, 0.188, 0.135, 0.167, 0.0010]}


def read_csv(path):
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write_csv(path, rows):
    if not rows:
        return
    fields = list(dict.fromkeys(k for r in rows for k in r))
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def load_runs(run_dir: Path):
    runs = []
    for stage in sorted(p for p in run_dir.iterdir() if p.is_dir()):
        log = {r["run"]: r for r in read_csv(stage / "runs.csv")} if (stage / "runs.csv").exists() else {}
        for work in sorted(p for p in stage.iterdir() if p.is_dir()):
            meta = json.loads((work / "meta.json").read_text(encoding="utf-8"))
            res = json.loads((work / "result.json").read_text(encoding="utf-8")) if (work / "result.json").exists() else None
            runs.append(dict(stage=stage.name, name=work.name, dir=work, meta=meta, res=res, log=log.get(work.name, {})))
    return runs


def steadiness(res, gauges):
    q, qp = res["q_to_surface_lps"], res["q_to_surface_prev_lps"]
    dq = 100 * abs(q - qp) / max(abs(q), 1e-9)
    dd = max((1000 * abs(res["depth_m"][g] - res["depth_prev_m"][g]) for g in gauges), default=0.0)
    return dq, dd


def score_martins(runs, out):
    ref = {int(r["test"]): r for r in read_csv(MARTINS_REF)}
    depth_rows, summary = [], []
    for run in runs:
        m = run["meta"]
        if m.get("set") != "martins":
            continue
        base = dict(stage=run["stage"], run=run["name"], test=m["test"], h_m=m["h_m"], variant=m["variant"])
        if run["res"] is None:
            summary.append(dict(base, status=run["log"].get("status", "missing"), note=run["log"].get("note", "")))
            continue
        res, t = run["res"], ref[m["test"]]
        dq, dd = steadiness(res, GAUGES)
        agree, agree_shift, abs_err = 0, 0, []
        for g in GAUGES:
            model = 1000 * res["depth_m"][g]
            mean = float(t[g + "_mean_mm"])
            lo, hi = float(t[g + "_q25_mm"]) - CALIBRATION_MM, float(t[g + "_q75_mm"]) + CALIBRATION_MM
            ok = lo <= model <= hi
            agree += ok
            ok_shift = lo - OFFSET_MM <= model <= hi - OFFSET_MM
            agree_shift += ok_shift
            abs_err.append(abs(model - mean))
            depth_rows.append(dict(base, gauge=g, model_mm=f"{model:.3f}", measured_mean_mm=f"{mean:.3f}",
                                   band_lo_mm=f"{lo:.3f}", band_hi_mm=f"{hi:.3f}",
                                   measured_sd_mm=t[g + "_sd_mm"], diff_mm=f"{model - mean:+.3f}",
                                   inside_band=int(ok), inside_band_if_measured_minus_3p7mm=int(ok_shift),
                                   drift_mm=f"{1000 * (res['depth_m'][g] - res['depth_prev_m'][g]):+.3f}"))
        qe = float(t["qe_lps"])
        summary.append(dict(base, status="ok", gauges_inside_band=agree,
                            gauges_inside_band_if_measured_minus_3p7mm=agree_shift, mean_abs_diff_mm=f"{sum(abs_err) / 6:.3f}",
                            max_abs_diff_mm=f"{max(abs_err):.3f}",
                            qe_imposed_lps=f"{qe:.4f}", q_exchange_lps=f"{res['q_to_surface_lps']:.4f}",
                            exchange_minus_imposed_pct=f"{100 * (res['q_to_surface_lps'] / qe - 1):+.3f}",
                            exchange_drift_pct=f"{dq:.3f}", max_gauge_drift_mm=f"{dd:.3f}",
                            steady=int(dq <= STEADY_Q_PCT and dd <= STEADY_DEPTH_MM),
                            continuity_pct=f"{res['continuity_pct']:.4f}",
                            continuity_ok=int(abs(res["continuity_pct"]) <= CONTINUITY_PCT),
                            wall_s=f"{res['wall_s']:.1f}", cells=res["cells"]))
    write_csv(out / "martins_depths.csv", depth_rows)
    write_csv(out / "martins_summary.csv", summary)

    # The paper's metrics for every (stage, h, variant) that has all ten tests.
    groups = {}
    for r in depth_rows:
        groups.setdefault((r["stage"], r["h_m"], r["variant"]), []).append(r)
    paper_rows = [dict(model=k, source="Martins et al. 2017 Table 1", n_tests=10,
                       **{g: v[i] for i, g in enumerate(GAUGES)}, mean_abs_diff_mm=1000 * v[6])
                  for k, v in PAPER.items()]
    for (stage, h, variant), rows in sorted(groups.items()):
        tests = {r["test"] for r in rows}
        row = dict(model=f"openswmm {variant} h={h}", source=stage, n_tests=len(tests))
        for g in GAUGES:
            gr = [r for r in rows if r["gauge"] == g]
            num = sum((float(r["model_mm"]) - float(r["measured_mean_mm"])) ** 2 for r in gr)
            den = sum(float(r["measured_mean_mm"]) ** 2 for r in gr)
            row[g] = f"{math.sqrt(num / den):.3f}"
        row["mean_abs_diff_mm"] = f"{sum(abs(float(r['diff_mm'])) for r in rows) / len(rows):.3f}"
        paper_rows.append(row)
    write_csv(out / "martins_paper_metrics.csv", paper_rows)
    return depth_rows, summary


def score_exchange(runs, out):
    table2, counts = {}, {}
    for r in read_csv(RUBINATO_REF):
        counts[r["scenario"]] = counts.get(r["scenario"], 0) + 1
        table2[f"rubinato-{r['scenario']}_{counts[r['scenario']]:02d}"] = r
    coud = {r["test"]: r for r in read_csv(COUDLABS_REF)}
    raw = {f"rubinato-{r['scenario']}_{int(r['test']):02d}": r for r in read_csv(UNSTEADY_REF / "steady_measured_means.csv")}
    rows = []
    for run in runs:
        m = run["meta"]
        if m.get("set") not in ("rubinato", "rubinato-sens", "rubinato-trace", "coudlabs"):
            continue
        base = dict(stage=run["stage"], run=run["name"], set=m["set"], case=m["case"], scenario=m["scenario"],
                    h_m=m["h_m"], law=m["law"] + ("+area" if m.get("map_area") else "") + ("+noequalize" if m.get("no_equalize") else ""),
                    routing_step_s=m["routing_step"], datum=m.get("datum", ""))
        if m["set"] == "coudlabs":
            t = coud[m["test"]]
            measured = float(t["qe_lps"])
            band = 2 * 0.025 * math.hypot(float(t["q3_lps"]), float(t["q4_lps"]))
            hs_ref, hs_raw = t["h_surface_mm"], ""
            sign = 1
        else:
            t = table2[m["case"]]
            measured = float(t["q_e_lps"])
            band = float(t["xi_f_lps"]) + 0.02 * measured
            hs_ref = f"{1000 * float(t['h_s_m']):.1f}" if t["h_s_m"] else ""
            hs_raw = raw[m["case"]]["h_s_mm"]
            sign = 1 if m["scenario"] in ("S3", "S4") else -1     # Table 2 gives magnitudes
        base.update(q_measured_lps=f"{measured:.4f}", band_lps=f"{band:.4f}", h_p_imposed_m=f"{m['h_p_m']:.4f}")
        if run["res"] is None:
            rows.append(dict(base, status=run["log"].get("status", "missing"), note=run["log"].get("note", "")))
            continue
        res = run["res"]
        q = sign * res["q_to_surface_lps"]            # magnitude in the measured direction
        dq, _ = steadiness(res, [])
        # scoring_rules.md change 4b: surface depth against the published and the raw value
        depth2 = dict(surface_depth_band_mm="", depth_inside_band_published="", depth_inside_band_raw="", depth_verdict="")
        if hs_ref and hs_raw:
            hs_model = 1000 * res["depth_m"]["surface"]
            hs_band = float(raw[m["case"]]["h_s_sd_mm"]) + CALIBRATION_MM
            a, b = abs(hs_model - float(hs_ref)) <= hs_band, abs(hs_model - float(hs_raw)) <= hs_band
            depth2 = dict(surface_depth_band_mm=f"{hs_band:.3f}", depth_inside_band_published=int(a),
                          depth_inside_band_raw=int(b),
                          depth_verdict="inside both" if a and b else "outside both" if not (a or b) else "unsettled")
        rows.append(dict(base, status="ok", q_model_lps=f"{q:.4f}", diff_lps=f"{q - measured:+.4f}",
                         bias_pct=f"{100 * (q / measured - 1):+.1f}",
                         direction_ok=int(q > 0), inside_band=int(abs(q - measured) <= band),
                         exchange_drift_pct=f"{dq:.3f}", steady=int(dq <= STEADY_Q_PCT),
                         continuity_pct=f"{res['continuity_pct']:.4f}",
                         continuity_ok=int(abs(res["continuity_pct"]) <= CONTINUITY_PCT),
                         surface_depth_model_mm=f"{1000 * res['depth_m']['surface']:.2f}",
                         surface_depth_measured_mm=hs_ref, surface_depth_raw_mean_mm=hs_raw, **depth2, wall_s=f"{res['wall_s']:.1f}", cells=res["cells"]))
    write_csv(out / "exchange.csv", rows)
    return rows


def score_convergence(depth_rows, exchange_rows, out):
    """scoring_rules.md change 4c: a result counts only if halving the cell size and halving
    the routing step each move it by no more than the measured band."""
    def check(value, finer, band):
        if finer is None:
            return "", "", ""
        return f"{finer:.4f}", f"{finer - value:+.4f}", int(abs(finer - value) <= band)

    def verdict(settled, inside):
        return ("pass" if settled and inside else "inside band, not settled" if inside
                else "outside band, settled" if settled else "outside band, not settled")

    rows = []
    ex = {}
    for r in exchange_rows:
        if r.get("status") == "ok" and r["set"] == "rubinato-sens" and r["law"] == "WEIR_ORIFICE":
            ex[(r["case"], round(float(r["h_m"]), 4), round(float(r["routing_step_s"]), 4))] = r
    for (case, h, dt), r in sorted(ex.items()):
        q, band = float(r["q_model_lps"]), float(r["band_lps"])
        fm, fs = ex.get((case, round(h / 2, 4), dt)), ex.get((case, h, round(dt / 2, 4)))
        vm, cm, okm = check(q, float(fm["q_model_lps"]) if fm else None, band)
        vs, cs, oks = check(q, float(fs["q_model_lps"]) if fs else None, band)
        settled = okm == 1 and oks == 1
        rows.append(dict(quantity="exchange_lps", config="WEIR_ORIFICE", case=case, gauge="", h_m=h, routing_step_s=dt,
                         value=f"{q:.4f}", measured=r["q_measured_lps"], band=f"{band:.4f}",
                         value_half_cell=vm, change_half_cell=cm, mesh_stable=okm,
                         value_half_step=vs, change_half_step=cs, step_stable=oks,
                         settled=int(settled), inside_band=r["inside_band"],
                         verdict=verdict(settled, r["inside_band"] == 1)))
    dp = {}
    for r in depth_rows:
        if r["stage"] in ("martins", "amend4"):
            dp[(r["variant"], r["test"], r["gauge"], round(float(r["h_m"]), 4))] = r
        elif r["stage"] == "martins-sens" and r["variant"] in ("dt0100", "dt0050"):
            dp[(r["variant"], r["test"], r["gauge"], round(float(r["h_m"]), 4))] = r
    for (variant, test, gauge, h), r in sorted(dp.items()):
        if variant == "dt0050":
            continue
        d, band = float(r["model_mm"]), (float(r["band_hi_mm"]) - float(r["band_lo_mm"])) / 2
        fm = dp.get((variant, test, gauge, round(h / 2, 4)))
        fs = dp.get(("dt0050", test, gauge, h)) if variant == "dt0100" else None
        vm, cm, okm = check(d, float(fm["model_mm"]) if fm else None, band)
        vs, cs, oks = check(d, float(fs["model_mm"]) if fs else None, band)
        settled = okm == 1 and oks == 1
        rows.append(dict(quantity="depth_mm", config=variant, case=f"martins-t{test:02d}", gauge=gauge, h_m=h,
                         routing_step_s=0.1 if variant == "dt0100" else 0.5,
                         value=f"{d:.4f}", measured=r["measured_mean_mm"], band=f"{band:.4f}",
                         value_half_cell=vm, change_half_cell=cm, mesh_stable=okm,
                         value_half_step=vs, change_half_step=cs, step_stable=oks,
                         settled=int(settled), inside_band=r["inside_band"],
                         verdict=verdict(settled, r["inside_band"] == 1)))
    write_csv(out / "convergence.csv", rows)
    return rows


def spill_cap_check(exchange_rows, out):
    """Trace of the routing-step dependence: at steady surcharge the exchange per routing step
    equals the pond the node holds above its rim, A (x - band/2) for x = h_p - crest above
    the band (the engine's smooth ramp below it), with A the shaft area (MIN_SURFAREA) and
    band the engine's default 0.05 m rim band (CHAMBER pond mode)."""
    area, crest, band = math.pi * 0.24 ** 2 / 4, 0.478, 0.05
    rows = []
    for r in exchange_rows:
        if r.get("status") == "ok" and r["set"] == "rubinato" and r["scenario"] in ("S3", "S4"):
            dt, x = float(r["routing_step_s"]), float(r["h_p_imposed_m"]) - crest
            pond = area * (x - band / 2) if x >= band else area * band * (x / band) ** 3 * (1 - 0.5 * x / band)
            cap = 1000 * pond / dt
            q = float(r["q_model_lps"])
            rows.append(dict(case=r["case"], routing_step_s=dt, h_p_m=r["h_p_imposed_m"], q_model_lps=r["q_model_lps"],
                             pond_volume_per_step_lps=f"{cap:.4f}", model_over_cap=f"{q / cap:.4f}",
                             q_measured_lps=r["q_measured_lps"]))
    write_csv(out / "spill_cap_check.csv", rows)


def score_field(runs, out):
    """Synthetic field-scale manhole (no measurement): spill and manhole head against the routing step."""
    rows = []
    for run in runs:
        m, res = run["meta"], run["res"]
        if m.get("set") != "field" or res is None:
            continue
        rim = m["rim_m"]
        rows.append(dict(scenario=m["scenario"], pond_mode=m["pond"], h_m=m.get("h_m", 2.0),
                         routing_step_s=m["routing_step"], spill_lps=f"{res['q_to_surface_lps']:.2f}",
                         spill_prev_window_lps=f"{res['q_to_surface_prev_lps']:.2f}",
                         spill_volume_m3=f"{res['net_to_surface_m3']:.2f}",
                         manhole_head_above_rim_m=f"{res['node_depth_m']['MH'] - rim:.3f}",
                         manhole_head_above_rim_max_m=f"{res['node_depth_max_m']['MH'] - rim:.3f}",
                         inlet_tank_depth_m=f"{res['node_depth_m']['IN']:.2f}",
                         surface_depth_mm=f"{1000 * res['depth_m']['surface']:.1f}",
                         continuity_pct=f"{res['continuity_pct']:.2f}", cells=res["cells"], wall_s=f"{res['wall_s']:.1f}"))
    rows.sort(key=lambda r: (r["scenario"], r["pond_mode"], -float(r["h_m"]), -float(r["routing_step_s"])))
    write_csv(out / "field_step.csv", rows)


def smooth(x, k=5):
    half = k // 2
    return [sum(x[max(0, i - half):i + half + 1]) / len(x[max(0, i - half):i + half + 1]) for i in range(len(x))]


def crossings(t, q, level):
    above = [ti for ti, qi in zip(t, q) if qi >= level]
    return (above[0], above[-1]) if above else (float("nan"), float("nan"))


def score_unsteady(runs, out):
    rows, series_out = [], {}
    for run in runs:
        m = run["meta"]
        if m.get("set") != "rubinato-unsteady":
            continue
        base = dict(run=run["name"], test=m["test"], h_m=m["h_m"], routing_step_s=m["routing_step"])
        if run["res"] is None:
            rows.append(dict(base, status=run["log"].get("status", "missing"), note=run["log"].get("note", "")))
            continue
        ref = read_csv(UNSTEADY_REF / f"unsteady_T{m['test']}.csv")
        with (run["dir"] / "result.series.csv").open(newline="", encoding="utf-8") as f:
            sim = [(float(r["time_s"]), float(r["net_to_surface_m3"]), float(r["surface"])) for r in csv.DictReader(f)]
        spin = m["spinup_s"]

        def volume(at):
            return min(sim, key=lambda x: abs(x[0] - at))[1]

        t = [float(r["t_s"]) for r in ref]
        q_meas = [float(r["qe_lps"]) for r in ref]
        hp = [float(r["h_p_mm"]) for r in ref]
        q_mod = [1000 * (volume(spin + ti + 0.5) - volume(spin + ti - 0.5)) for ti in t]
        hs_mod = []
        for ti in t:
            block = [x[2] for x in sim if spin + ti - 0.5 < x[0] <= spin + ti + 0.5]
            block = block or [min(sim, key=lambda x: abs(x[0] - spin - ti))[2]]     # run ends on a whole second
            hs_mod.append(1000 * sum(block) / len(block))
        hs_meas = [float(r["h_s_mm"]) for r in ref]
        # shaft filling below the rim, an estimate of what Q3 - Q4 contains besides exchange
        fill = [SHAFT_AREA_M2 * (hp[min(i + 1, len(hp) - 1)] - hp[max(i - 1, 0)]) / 2 if hp[i] < RIM_MM else 0.0
                for i in range(len(hp))]          # mm * m2 per s = l/s
        qs_meas, qs_mod, fill_s = smooth(q_meas), smooth(q_mod), smooth(fill)
        peak_meas, peak_mod = max(qs_meas), max(qs_mod)
        up_meas, down_meas = crossings(t, qs_meas, peak_meas / 2)
        up_mod, down_mod = crossings(t, qs_mod, peak_meas / 2)
        vol = lambda q, sign: sum(max(sign * x, 0) for x in q)          # litres, 1 s values
        rms = math.sqrt(sum((a - b) ** 2 for a, b in zip(qs_mod, qs_meas)) / len(t))
        q3_peak, q4_at = max((float(r["q3_lps"]), float(r["q4_lps"])) for r in ref)
        rows.append(dict(base, status="ok",
                         peak_measured_lps=f"{peak_meas:.3f}", peak_model_lps=f"{peak_mod:.3f}",
                         peak_bias_pct=f"{100 * (peak_mod / peak_meas - 1):+.1f}",
                         meter_guide_at_peak_lps=f"{0.025 * math.hypot(q3_peak, q4_at):.3f}",
                         rise_half_peak_measured_s=up_meas, rise_half_peak_model_s=up_mod,
                         fall_half_peak_measured_s=down_meas, fall_half_peak_model_s=down_mod,
                         surcharge_volume_measured_l=f"{vol(q_meas, 1):.1f}", surcharge_volume_model_l=f"{vol(q_mod, 1):.1f}",
                         surcharge_volume_bias_pct=f"{100 * (vol(q_mod, 1) / vol(q_meas, 1) - 1):+.1f}",
                         drainage_volume_measured_l=f"{vol(q_meas, -1):.1f}", drainage_volume_model_l=f"{vol(q_mod, -1):.1f}",
                         rms_diff_lps=f"{rms:.3f}",
                         shaft_filling_max_lps=f"{max(abs(x) for x in fill_s):.3f}",
                         surface_depth_rms_diff_mm=f"{math.sqrt(sum((a - b) ** 2 for a, b in zip(hs_mod, hs_meas)) / len(t)):.2f}",
                         surface_depth_mean_diff_mm=f"{sum(a - b for a, b in zip(hs_mod, hs_meas)) / len(t):+.2f}",
                         continuity_pct=f"{run['res']['continuity_pct']:.4f}", wall_s=f"{run['res']['wall_s']:.1f}"))
        if m["variant"] == "h0200-dt0500":
            series_out[m["test"]] = (t, qs_meas, qs_mod, fill_s, hs_meas, hs_mod, hp)
            write_csv(out / f"unsteady_series_T{m['test']}.csv",
                      [dict(t_s=a, qe_measured_lps=f"{b:.4f}", qe_model_lps=f"{c:.4f}", qe_measured_5s_lps=f"{d:.4f}",
                            qe_model_5s_lps=f"{e:.4f}", shaft_filling_estimate_lps=f"{g:.4f}",
                            h_s_measured_mm=f"{h:.3f}", h_s_model_mm=f"{i:.3f}", h_p_imposed_mm=f"{j:.3f}")
                       for a, b, c, d, e, g, h, i, j in zip(t, q_meas, q_mod, qs_meas, qs_mod, fill_s, hs_meas, hs_mod, hp)])
    write_csv(out / "unsteady.csv", rows)
    return rows, series_out


def plots(depth_rows, exchange_rows, out, unsteady=None):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("matplotlib missing: no plots")
        return
    ref = {int(r["test"]): r for r in read_csv(MARTINS_REF)}
    qe = [float(ref[t]["qe_lps"]) for t in range(1, 11)]
    base = [r for r in depth_rows if r["stage"] == "martins" and r["variant"] == "base"]
    if base:
        fig, axes = plt.subplots(2, 3, figsize=(13, 7), sharex=True)
        for ax, g in zip(axes.flat, GAUGES):
            mean = [float(ref[t][g + "_mean_mm"]) for t in range(1, 11)]
            lo = [float(ref[t][g + "_q25_mm"]) for t in range(1, 11)]
            hi = [float(ref[t][g + "_q75_mm"]) for t in range(1, 11)]
            ax.fill_between(qe, lo, hi, color="0.8", label="measured quartiles")
            ax.plot(qe, mean, "ko-", ms=4, label="measured mean")
            for h, style in ((0.1, "C0:"), (0.05, "C0--"), (0.025, "C0-")):
                rows = sorted((r for r in base if r["gauge"] == g and float(r["h_m"]) == h), key=lambda r: r["test"])
                if rows:
                    ax.plot([qe[r["test"] - 1] for r in rows], [float(r["model_mm"]) for r in rows], style,
                            marker="s", ms=3, label=f"model, {h*100:g} cm cells")
            ax.set_title(g)
            ax.set_ylim(bottom=0)
        for ax in axes[1]:
            ax.set_xlabel("surcharge Qe (l/s)")
        for ax in axes[:, 0]:
            ax.set_ylabel("depth (mm)")
        axes[0, 0].legend(fontsize=7)
        fig.suptitle("Martins et al. (2017): depth at the six gauges, baseline configuration")
        fig.tight_layout()
        fig.savefig(out / "martins_depths_baseline.png", dpi=130)
        plt.close(fig)
    sens = [r for r in depth_rows if r["stage"] == "martins-sens"]
    if sens:
        variants = sorted({r["variant"] for r in sens})
        tests = sorted({r["test"] for r in sens})
        fig, axes = plt.subplots(1, len(tests), figsize=(5 * len(tests), 5), sharey=True)
        for ax, t in zip(axes, tests):
            ref_rows = {r["gauge"]: r for r in base if r["test"] == t and float(r["h_m"]) == 0.05}
            names = ["base"] + variants
            for k, g in enumerate(GAUGES):
                vals = [float(ref_rows[g]["diff_mm"]) if g in ref_rows else float("nan")]
                for v in variants:
                    hit = [r for r in sens if r["test"] == t and r["variant"] == v and r["gauge"] == g]
                    vals.append(float(hit[0]["diff_mm"]) if hit else float("nan"))
                ax.plot(vals, range(len(names)), "o", label=g)
            ax.axvline(0, color="k", lw=0.5)
            ax.set_yticks(range(len(names)))
            ax.set_yticklabels(names, fontsize=7)
            ax.set_title(f"test {t} (Qe {qe[t-1]:.2f} l/s)")
            ax.set_xlabel("model minus measured (mm)")
        axes[0].legend(fontsize=7)
        fig.suptitle("Martins: sensitivities at 5 cm cells (each dot one gauge)")
        fig.tight_layout()
        fig.savefig(out / "martins_sensitivities.png", dpi=130)
        plt.close(fig)
    ok = [r for r in exchange_rows if r.get("status") == "ok"]
    for stage, label, suffix in (("rubinato", "corpus routing step 0.5 s", ""),
                                 ("posthoc-dt01", "routing step 0.1 s (added after the first results)", "_dt01")):
        rub = [r for r in ok if r["set"] == "rubinato" and r["stage"] == stage]
        if rub:
            fig, ax = plt.subplots(figsize=(6, 6))
            for s, c in zip(("S1", "S2", "S3", "S4"), ("C0", "C1", "C2", "C3")):
                rr = [r for r in rub if r["scenario"] == s]
                ax.errorbar([float(r["q_measured_lps"]) for r in rr], [float(r["q_model_lps"]) for r in rr],
                            xerr=[float(r["band_lps"]) for r in rr], fmt="o", color=c, ms=4, label=s)
            lim = max(float(r["q_measured_lps"]) for r in rub) * 2.2
            ax.plot([0, lim], [0, lim], "k--", lw=0.8)
            ax.set_xlabel("measured exchange (l/s)")
            ax.set_ylabel("model exchange (l/s)")
            ax.set_title("Rubinato Table 2, 0.2 m cells, " + label, fontsize=9)
            ax.legend()
            fig.tight_layout()
            fig.savefig(out / f"rubinato_exchange{suffix}.png", dpi=130)
            plt.close(fig)
    sens = [r for r in ok if r["set"] == "rubinato-sens" and float(r["routing_step_s"]) == 0.5]
    if sens:
        cases = sorted({r["case"] for r in sens})
        fig, axes = plt.subplots(1, len(cases), figsize=(4.2 * len(cases), 4))
        for ax, case in zip(axes, cases):
            for law in sorted({r["law"] for r in sens}):
                rr = sorted((r for r in sens if r["case"] == case and r["law"] == law), key=lambda r: -float(r["h_m"]))
                ax.plot([float(r["h_m"]) for r in rr], [float(r["q_model_lps"]) for r in rr], "o-", label=law)
            m = [r for r in sens if r["case"] == case][0]
            ax.axhline(float(m["q_measured_lps"]), color="k", ls="--", lw=0.8, label="measured")
            ax.set_xscale("log")
            ax.invert_xaxis()
            ax.set_xlabel("cell size (m)")
            ax.set_ylabel("exchange (l/s)")
            ax.set_title(case)
        axes[0].legend(fontsize=7)
        fig.tight_layout()
        fig.savefig(out / "rubinato_mesh_law.png", dpi=130)
        plt.close(fig)
    if unsteady:
        fig, axes = plt.subplots(3, 3, figsize=(14, 10), sharex=True, sharey=True)
        for ax, n in zip(axes.flat, sorted(unsteady)):
            t, qm, qs, fill, *_ , hp = unsteady[n]
            ax.plot(t, qm, "k-", lw=1, label="measured Q3 - Q4")
            ax.plot(t, [a - b for a, b in zip(qm, fill)], color="0.6", lw=0.8, label="measured less shaft filling (estimate)")
            ax.plot(t, qs, "C3-", lw=1, label="model exchange")
            ax.axhline(0, color="k", lw=0.4)
            ax.set_title(f"T{n}")
        for ax in axes[2]:
            ax.set_xlabel("time (s)")
        for ax in axes[:, 0]:
            ax.set_ylabel("to surface (l/s)")
        axes[0, 0].legend(fontsize=7)
        fig.suptitle("Rubinato et al. (2017) unsteady tests replayed from measured sewer inflow and head (5 s means)")
        fig.tight_layout()
        fig.savefig(out / "rubinato_unsteady.png", dpi=130)
        plt.close(fig)
    for stage, label, suffix in (("coudlabs", "routing step 0.5 s", ""),
                                 ("posthoc-dt01", "routing step 0.1 s (added after the first results)", "_dt01")):
        cl = [r for r in ok if r["set"] == "coudlabs" and r["stage"] == stage]
        if cl:
            fig, axes = plt.subplots(1, 2, figsize=(11, 5), sharey=True)
            for ax, datum in zip(axes, ("asgiven", "minusradius")):
                for s, c in (("S4", "C3"), ("S3", "C2")):
                    rr = [r for r in cl if r["datum"] == datum and r["scenario"] == s]
                    ax.errorbar([float(r["q_measured_lps"]) for r in rr], [float(r["q_model_lps"]) for r in rr],
                                xerr=[float(r["band_lps"]) for r in rr], fmt="o", color=c, ms=4,
                                label="no surface flow" if s == "S4" else "with surface flow")
                ax.plot([0, 12], [0, 12], "k--", lw=0.8)
                ax.set_xlabel("measured exchange (l/s)")
                ax.set_title("heads as given" if datum == "asgiven" else "heads lowered 37.5 mm (hypothesis)")
            axes[0].set_ylabel("model exchange (l/s)")
            axes[0].legend()
            fig.suptitle("Co-UDlabs no-grate tests, measured pipe head imposed at the manhole, " + label)
            fig.tight_layout()
            fig.savefig(out / f"coudlabs_exchange{suffix}.png", dpi=130)
            plt.close(fig)

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run-dir", type=Path, default=RUNS)
    ap.add_argument("--output", type=Path, default=OUT)
    args = ap.parse_args(argv)
    args.output.mkdir(parents=True, exist_ok=True)
    runs = load_runs(args.run_dir)
    write_csv(args.output / "runs.csv", [dict(stage=r["stage"], **r["log"]) for r in runs if r["log"]])
    depth_rows, _ = score_martins(runs, args.output)
    exchange_rows = score_exchange(runs, args.output)
    score_convergence(depth_rows, exchange_rows, args.output)
    spill_cap_check(exchange_rows, args.output)
    score_field(runs, args.output)
    _, unsteady = score_unsteady(runs, args.output)
    plots(depth_rows, exchange_rows, args.output, unsteady)
    print(len(runs), "runs read")


if __name__ == "__main__":
    sys.exit(main())
