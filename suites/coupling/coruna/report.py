#!/usr/bin/env python3
"""Score every finished Y3 run and write the CSVs, plots and tables of reports/y3_coruna.

  python suites/coupling/coruna/report.py --step S --lid F

--step and --lid name the baseline chosen by the routing-step pilot and the lid calibration
(scoring_rules.md); the runs themselves are found under results/coupling/y3_coruna/*/.
Writes runs.csv, scores_flow.csv, scores_depth.csv, scores_steady.csv, balance.csv,
cancellation.csv, convergence.csv, variants.csv, tables.md and the PNG figures.
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import score  # noqa: E402

REPO_ROOT = HERE.parents[2]
RESULTS = REPO_ROOT / "results" / "coupling" / "y3_coruna"
OUT = HERE.parent / "reports" / "y3_coruna"
INK, BLUE, ORANGE, AQUA, GRID = "#191919", "#257de0", "#f47230", "#00b894", "#e3e3e3"
# Iber-SWMM mean absolute errors printed on the paper's Figures 7, 9 and 10 (labels, two decimals; not digitized curves)
IBER_MAE = {
    "Inlet_1": [0.00, 0.01, 0.01, 0.00, 0.00, 0.01, 0.06, 0.08, 0.07, 0.06, 0.04, 0.03],
    "Inlet_2": [0.01, 0.03, 0.04, 0.01, 0.01, 0.02, 0.08, 0.04, 0.04, 0.09, 0.08, 0.07],
    "Inlet_3": [0.01, 0.01, 0.01, 0.01, 0.01, 0.01, 0.07, 0.06, 0.05, 0.09, 0.09, 0.06],
    "Inlet_4": [0.01, 0.02, 0.02, 0.00, 0.01, 0.01, 0.04, 0.03, 0.03, 0.06, 0.07, 0.07],
    "Outfall": [0.04, 0.06, 0.09, 0.03, 0.05, 0.08, 0.12, 0.16, 0.24, 0.15, 0.17, 0.24]}
IBER_DEPTH_MAE_MM = {  # Figure 10, Set 1 (T1..T6)
    "d_gauge_03": [0.51, 0.69, 0.79, 0.38, 0.55, 0.57], "d_gauge_04": [1.12, 1.27, 1.34, 1.04, 1.22, 1.20],
    "d_gauge_05": [0.38, 0.61, 0.94, 0.42, 0.36, 0.65], "d_gauge_06": [0.50, 0.67, 0.75, 0.62, 0.51, 0.75],
    "d_gauge_07": [2.09, 1.93, 1.82, 1.87, 1.83, 1.90]}


def variant(build: dict) -> str:
    skip = {"test", "h", "routing_step", "lid_fraction"}
    return ";".join(f"{k}={v}" for k, v in sorted(build.items()) if k not in skip) or "baseline"


def gather():
    runs = {}
    for stage in sorted(p for p in RESULTS.iterdir() if p.is_dir() and p.name != "sources"):
        for folder in sorted(p for p in stage.iterdir() if (p / "result.json").exists()):
            s = score.score_run(folder)
            b = s["info"]["build"]
            key = (b["test"], b["h"], b["routing_step"], b["lid_fraction"], variant(b))
            s["stage"] = stage.name
            runs.setdefault(key, s)
    return runs


def write_csv(path: Path, rows: list[dict]):
    if not rows:
        return
    fields = list(dict.fromkeys(k for r in rows for k in r))
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for r in rows:
            w.writerow({k: (f"{v:.6g}" if isinstance(v, float) else v) for k, v in r.items()})


def md(rows: list[list], head: list[str]) -> str:
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]) + "\n"


def f(x, n=2):
    return "n/a" if x is None or (isinstance(x, float) and not np.isfinite(x)) else f"{x:.{n}f}"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--step", type=float, required=True)
    ap.add_argument("--lid", type=float, required=True)
    a = ap.parse_args(argv)
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size": 8, "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": "#666666",
                         "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "lines.linewidth": 1.4,
                         "savefig.dpi": 150, "figure.facecolor": "white"})
    runs = gather()
    OUT.mkdir(parents=True, exist_ok=True)
    tests = [f"T{i:02d}" for i in range(1, 13)]
    get = lambda t, h=0.05, dt=a.step, lid=a.lid, v="baseline": runs.get((t, h, dt, lid, v))
    T = []  # tables.md

    # ── run log ──
    log = []
    for stage in sorted(p for p in RESULTS.iterdir() if (p / "runs.csv").exists()):
        with (stage / "runs.csv").open(encoding="utf-8") as fh:
            log += [dict(stage=stage.name, **r) for r in csv.DictReader(fh)]
    write_csv(OUT / "runs.csv", log)
    ok = [r for r in log if r["status"] == "ok"]
    T.append(f"## Runs\n\n{len(log)} runs, {len(ok)} ok, {sum(float(r['wall_s']) for r in log) / 3600:.2f} h of wall time.\n")
    wall = {}
    for r in ok:
        h = r["run"].split("_h")[1].split("_")[0]
        wall.setdefault(h, []).append(float(r["wall_s"]))
    T.append(md([[h, len(v), f(min(v), 0), f(float(np.median(v)), 0), f(max(v), 0)] for h, v in sorted(wall.items())],
                ["Cell (m)", "Runs", "Min wall (s)", "Median", "Max"]))

    # ── every score, every run ──
    flow_rows, depth_rows, steady_rows, bal_rows = [], [], [], []
    for (t, h, dt, lid, v), s in sorted(runs.items()):
        tag = dict(run=s["run"], stage=s["stage"], test=t, cell_m=h, step_s=dt, lid=lid, variant=v)
        flow_rows += [dict(tag, **{k: x for k, x in r.items() if k != "test"}) for r in s["flows"]]
        depth_rows += [dict(tag, **{k: x for k, x in r.items() if k != "test"}) for r in s["depths"]]
        steady_rows += [dict(tag, **{k: x for k, x in r.items() if k != "test"}) for r in s["steady"]]
        bal_rows.append(dict(tag, **{k: x for k, x in s["balance"].items() if k != "test"}))
    write_csv(OUT / "scores_flow.csv", flow_rows)
    write_csv(OUT / "scores_depth.csv", depth_rows)
    write_csv(OUT / "scores_steady.csv", steady_rows)
    write_csv(OUT / "balance.csv", bal_rows)

    # ── baseline: per element, with the convergence rule ──
    conv_rows, canc_rows = [], []
    T.append("## Baseline scores (5 cm), with the convergence check\n")
    for elem in ["Outfall", "Inlet_1", "Inlet_2", "Inlet_3", "Inlet_4", "Roof_1", "Roof_2", "Roof_3", "Roof_4"]:
        rows = []
        for i, t in enumerate(tests):
            b, fine, half = get(t), get(t, h=0.025), get(t, dt=a.step / 2)
            if b is None:
                continue
            pick = lambda s: next((r for r in s["flows"] if r["element"] == elem), None) if s else None
            r, rf, rh = pick(b), pick(fine), pick(half)
            if r is None:
                continue
            sp = score.settled(r, rf, rh, "peak_sim", r["band_peak"])
            sv = score.settled(r, rf, rh, "vol_sim", r["band_vol"])
            conv_rows.append(dict(test=t, element=elem, peak_5cm=r["peak_sim"], peak_2p5cm=rf and rf["peak_sim"],
                                  peak_half_step=rh and rh["peak_sim"], band_peak=r["band_peak"], peak_status=sp,
                                  vol_5cm=r["vol_sim"], vol_2p5cm=rf and rf["vol_sim"], vol_half_step=rh and rh["vol_sim"],
                                  band_vol=r["band_vol"], vol_status=sv, peak_in_band=r["peak_in_band"], vol_in_band=r["vol_in_band"],
                                  passes=bool(r["peak_in_band"] and r["vol_in_band"] and sp == "settled" and sv == "settled")))
            iber = IBER_MAE.get(elem)
            rows.append([t, f(r["nse"]), f(r["kge"]), f(r["mae"], 3), f(iber[i], 2) if iber else "",
                         f"{r['peak_obs']:.3f}", f"{r['peak_sim']:.3f}", f"{100 * r['peak_err'] / r['peak_obs']:+.0f}",
                         "yes" if r["peak_in_band"] else "no", f"{r['peak_time_err']:+.0f}",
                         f"{100 * r['vol_err'] / abs(r['vol_obs']):+.0f}", "yes" if r["vol_in_band"] else "no", sp, sv])
        if rows:
            T.append(f"### {elem}\n\n" + md(rows, ["Test", "NSE", "KGE", "MAE (l/s)", "Iber-SWMM MAE", "Peak meas.", "Peak model",
                                                  "Peak err %", "Peak in band", "Peak time err (s)", "Volume err %",
                                                  "Volume in band", "Peak settled?", "Volume settled?"]))
    write_csv(OUT / "convergence.csv", conv_rows)
    n_pass = sum(r["passes"] for r in conv_rows)
    T.append(f"Element-tests passing (inside both bands and settled): {n_pass} of {len(conv_rows)}. "
             f"Inside both bands regardless of settling: {sum(r['peak_in_band'] and r['vol_in_band'] for r in conv_rows)}.\n")

    # ── element against outfall ──
    T.append("## Element level against outfall level\n")
    for h in (0.05, 0.025):
        rows = []
        for t in tests:
            s = get(t, h=h)
            if s is None:
                continue
            c = score.cancellation(s["flows"])
            canc_rows.append(dict(c, cell_m=h))
            rows.append([t, f(c["inlet_nse_mean"]), f(c["outfall_nse"]), f(c["inlet_kge_mean"]), f(c["outfall_kge"]),
                         f(c["inlet_abs_vol_err_pct"], 0), f(c["outfall_vol_err_pct"], 1), f(c["inlet_abs_peak_err_pct"], 0),
                         f(c["outfall_peak_err_pct"], 1), f(c["inlet_signed_sum_l"], 1), f(c["inlet_abs_sum_l"], 1)])
        if rows:
            T.append(f"Cells {h * 100:g} cm:\n\n" + md(rows, ["Test", "Inlets mean NSE", "Outfall NSE", "Inlets mean KGE", "Outfall KGE",
                                                              "Inlets mean abs. volume err %", "Outfall volume err %",
                                                              "Inlets mean abs. peak err %", "Outfall peak err %",
                                                              "Inlet volume errors, signed sum (l)", "Sum of absolute values (l)"]))
    write_csv(OUT / "cancellation.csv", canc_rows)

    # ── steady grate and manholes, T1-T3 ──
    T.append("## Grate and manholes, steady (T1 to T3)\n")
    rows = []
    for t in ("T01", "T02", "T03"):
        for h in (0.05, 0.025):
            s = get(t, h=h)
            if s:
                rows += [[t, f"{h * 100:g}", r["element"], f"{r['obs']:.4f}", f"{r['sim']:.4f}", f"{100 * r['err'] / r['obs']:+.0f}",
                          "yes" if r["in_band"] else "no"] for r in s["steady"] if "obs" in r]
    T.append(md(rows, ["Test", "Cells (cm)", "Element", "Measured (l/s)", "Model (l/s)", "Error %", "In band"]))

    # ── volume shares (paper Table 2) ──
    T.append("## Volume shares at steady state, T1 to T3 (paper Table 2)\n")
    paper = {"T01": ((36.6, 6.6, 13.6, 43.2), (36.4, 7.3, 13.5, 42.8)), "T02": ((38.3, 6.6, 13.2, 41.9), (36.6, 7.4, 14.6, 41.3)),
             "T03": ((37.6, 7.0, 12.9, 42.4), (36.5, 7.6, 13.7, 42.3))}
    rows = []
    for t in ("T01", "T02", "T03"):
        s = get(t)
        if not s:
            continue
        S, (w0, w1) = s["series"], score.STEADY_WINDOW
        parts = [sum(S[f"x_IN{k}"][w0:w1].mean() for k in range(1, 5)), S["x_IN5"][w0:w1].mean(),
                 sum(S[f"x_MH_{k}"][w0:w1].mean() for k in range(1, 5)), sum(S[f"r_ROOF{k}"][w0:w1].mean() for k in range(1, 5))]
        share = [100 * p / sum(parts) for p in parts]
        rows += [[t, "this model"] + [f(x, 1) for x in share], [t, "Iber-SWMM (paper)"] + list(paper[t][0]), [t, "measured (paper)"] + list(paper[t][1])]
    T.append(md(rows, ["Test", "Source", "Inlets %", "Grate %", "Manholes %", "Roofs %"]))

    # ── depths ──
    T.append("## Surface depth, mean absolute error (mm), 5 cm baseline\n")
    rows = []
    for g in score.GAUGES:
        row, row2 = [g + " as recorded"], [g + " rise only"]
        for t in tests:
            s = get(t)
            r = next((r for r in s["depths"] if r["gauge"] == g), None) if s else None
            row.append(f(1000 * r["mae"]) if r else "")
            row2.append(f(1000 * r["mae_rise"]) if r else "")
        rows += [row, row2]
        if g in IBER_DEPTH_MAE_MM:
            rows.append([g + " Iber-SWMM (paper Fig. 10)"] + IBER_DEPTH_MAE_MM[g] + [""] * 6)
    T.append(md(rows, ["Gauge"] + tests))

    # ── water balance ──
    T.append("## Water balance of the baseline runs (litres over the whole simulation)\n")
    rows = []
    for t in tests:
        s = get(t)
        if s:
            b = s["balance"]
            supplied = b["rain_street"] + b["roofs"] + b["surface_inflow"]
            rows.append([t, f(b["rain_street"], 0), f(b["roofs"], 0), f(b["surface_inflow"], 0), f(b["outfall"], 0), f(b["surface_left"], 1),
                         f(100 * (b["outfall"] + b["surface_left"] - supplied) / supplied, 2), f(b["routing_pct"], 3), f(b["surface_pct"], 3),
                         f(b["max_step_spill_l"], 4), f(b["outfall_at_window_start"], 3)])
    T.append(md(rows, ["Test", "Rain on street", "Roof runoff", "Surface inflow", "Outfall", "Left on surface", "Unaccounted %",
                       "1D routing error %", "2D error %", "Largest one-step spill (l)", "Outfall at window start (l/s)"]))

    # ── variants: step pilot, mesh series, sensitivities ──
    var_rows = []
    for (t, h, dt, lid, v), s in sorted(runs.items()):
        fl = {r["element"]: r for r in s["flows"]}
        st = {r["element"]: r for r in s["steady"]}
        S = s["series"]
        cap = lambda col: float(S[col].sum())
        var_rows.append(dict(test=t, cell_m=h, step_s=dt, lid=lid, variant=v, stage=s["stage"],
                             outfall_nse=fl["Outfall"]["nse"], outfall_peak=fl["Outfall"]["peak_sim"], outfall_vol=fl["Outfall"]["vol_sim"],
                             outfall_peak_time=fl["Outfall"]["peak_time_sim"],
                             **{f"inlet{k}_vol": cap(f"x_IN{k}") for k in range(1, 5)}, **{f"inlet{k}_peak": fl[f"Inlet_{k}"]["peak_sim"] for k in range(1, 5)},
                             **{f"inlet{k}_nse": fl[f"Inlet_{k}"]["nse"] for k in range(1, 5)},
                             grate_vol=cap("x_IN5"), manholes_vol=sum(cap(f"x_MH_{k}") for k in range(1, 5)),
                             manholes_steady=st["Manholes_sum"]["sim"] if "Manholes_sum" in st else float(sum(S[f"x_MH_{k}"][300:340].mean() for k in range(1, 5))),
                             grate_steady=float(S["x_IN5"][300:340].mean()),
                             depth_mae_mm=float(np.mean([1000 * r["mae"] for r in s["depths"]])),
                             routing_pct=s["balance"]["routing_pct"], surface_pct=s["balance"]["surface_pct"],
                             wall_s=s["result"]["wall_s"]))
    write_csv(OUT / "variants.csv", var_rows)
    T.append("## All variants of T2 and T4 (pilot, mesh series, sensitivities)\n")
    for t in ("T02", "T04"):
        rows = [[f"{r['cell_m'] * 100:g}", r["step_s"], r["lid"], r["variant"], f(r["outfall_nse"]), f(r["outfall_peak"], 3), f(r["outfall_vol"], 0),
                 *[f(r[f"inlet{k}_vol"], 1) for k in range(1, 5)], f(r["grate_vol"], 1), f(r["manholes_vol"], 1),
                 f(float(np.mean([r[f"inlet{k}_nse"] for k in range(1, 5)]))), f(r["depth_mae_mm"]), f(r["routing_pct"], 2), f(r["wall_s"], 0)]
                for r in var_rows if r["test"] == t]
        T.append(f"### {t}\n\n" + md(rows, ["Cells (cm)", "Step (s)", "Lid", "Variant", "Outfall NSE", "Outfall peak (l/s)", "Outfall vol (l)",
                                             "Inlet 1 vol (l)", "Inlet 2", "Inlet 3", "Inlet 4", "Grate vol", "Manholes vol", "Inlets mean NSE",
                                             "Depth MAE (mm)", "1D error %", "Wall (s)"]))
    (OUT / "tables.md").write_text("# Generated tables (suites/coupling/coruna/report.py)\n\n" + "\n".join(T), encoding="utf-8")

    # ── figures ──
    tt = np.arange(1, 601)
    for name, group in (("set1", tests[:6]), ("set2", tests[6:])):
        if not any(get(t) for t in group):
            continue
        elems = ["Inlet_1", "Inlet_2", "Inlet_3", "Inlet_4", "Outfall"]
        fig, ax = plt.subplots(5, 6, figsize=(13, 9.5), sharex=True, sharey="row")
        for j, t in enumerate(group):
            ref = score.reference(t)
            for i, e in enumerate(elems):
                x = ax[i, j]
                x.plot(tt, ref[e + "_lps"], color=INK, lw=1.0, ls=(0, (3, 2)), label="measured")
                for h, c, lab in ((0.05, BLUE, "model, 5 cm cells"), (0.025, ORANGE, "model, 2.5 cm cells")):
                    s = get(t, h=h)
                    if s:
                        x.plot(tt, s["series"][score.FLOW_ELEMENTS[e]], color=c, label=lab)
                if i == 0:
                    x.set_title(t)
                if j == 0:
                    x.set_ylabel(e.replace("_", " ") + " (l/s)")
                if i == 4:
                    x.set_xlabel("time (s)")
        h_, l_ = ax[0, 0].get_legend_handles_labels()
        fig.legend(h_, l_, loc="upper center", ncol=3, frameon=False, bbox_to_anchor=(0.5, 0.975))
        fig.suptitle(f"A Coruña facility, {'rain only' if name == 'set1' else 'rain plus 1 l/s at each runoff generator'}: "
                     "flow into each inlet and at the outfall", y=0.995, fontsize=10)
        fig.tight_layout(rect=(0, 0, 1, 0.95))
        fig.savefig(OUT / f"hydrographs_{name}.png")
        plt.close(fig)
        gs = ["d_gauge_03", "d_gauge_04", "d_gauge_05", "d_gauge_06", "d_gauge_07"]
        fig, ax = plt.subplots(5, 6, figsize=(13, 9.5), sharex=True, sharey=True)
        for j, t in enumerate(group):
            ref = score.reference(t)
            for i, g in enumerate(gs):
                x = ax[i, j]
                x.plot(tt, 1000 * ref[g + "_m"], color=INK, lw=1.0, ls=(0, (3, 2)), label="measured")
                for h, c, lab in ((0.05, BLUE, "model, 5 cm cells"), (0.025, ORANGE, "model, 2.5 cm cells")):
                    s = get(t, h=h)
                    if s:
                        x.plot(tt, 1000 * s["series"][g], color=c, label=lab)
                if i == 0:
                    x.set_title(t)
                if j == 0:
                    x.set_ylabel(f"gauge {g[-2:]} depth (mm)")
                if i == 4:
                    x.set_xlabel("time (s)")
        h_, l_ = ax[0, 0].get_legend_handles_labels()
        fig.legend(h_, l_, loc="upper center", ncol=3, frameon=False, bbox_to_anchor=(0.5, 0.975))
        fig.suptitle("A Coruña facility: surface depth at five gauges", y=0.995, fontsize=10)
        fig.tight_layout(rect=(0, 0, 1, 0.95))
        fig.savefig(OUT / f"depths_{name}.png")
        plt.close(fig)

    # capture by element against cell size and routing step (T2, T4)
    groups = [("Inlets 1-4", lambda r: sum(r[f"inlet{k}_vol"] for k in range(1, 5))), ("Grate", lambda r: r["grate_vol"]),
              ("Manholes", lambda r: r["manholes_vol"])]
    fig, ax = plt.subplots(2, 2, figsize=(9, 6.5))
    for i, t in enumerate(("T02", "T04")):
        for v, ls, mk in (("baseline", "-", "o"), ("single_cell=True", (0, (3, 2)), "s")):
            pts = sorted((r for r in var_rows if r["test"] == t and r["variant"] == v and r["step_s"] == a.step and r["lid"] == a.lid),
                         key=lambda r: r["cell_m"])
            for (lab, fn), c in zip(groups, (BLUE, ORANGE, AQUA)):
                if pts:
                    ax[i, 0].plot([100 * r["cell_m"] for r in pts], [fn(r) for r in pts], color=c, ls=ls, marker=mk, ms=5,
                                  label=f"{lab}, {'all cells in the outline' if v == 'baseline' else 'one cell'}")
        pts = sorted((r for r in var_rows if r["test"] == t and r["variant"] == "baseline" and r["cell_m"] == 0.05 and r["lid"] == 1.0),
                     key=lambda r: r["step_s"])
        for (lab, fn), c in zip(groups, (BLUE, ORANGE, AQUA)):
            if pts:
                ax[i, 1].plot([r["step_s"] for r in pts], [fn(r) for r in pts], color=c, marker="o", ms=5, label=lab)
        ax[i, 0].set_ylabel(f"{t}: volume into the sewer (l)")
        ax[i, 0].set_xlabel("cell size (cm)")
        ax[i, 1].set_xlabel("routing step (s), 5 cm cells, lid fully open")
        ax[i, 1].set_xscale("log", base=2)
    ax[0, 0].legend(frameon=False, fontsize=7)
    ax[0, 1].legend(frameon=False, fontsize=7)
    fig.suptitle("Does the water captured by each kind of element depend on the cell size or the routing step?", fontsize=10)
    fig.tight_layout()
    fig.savefig(OUT / "capture_mesh_step.png")
    plt.close(fig)

    # element against outfall
    c5 = [c for c in canc_rows if c["cell_m"] == 0.05]
    if c5:
        fig, ax = plt.subplots(1, 2, figsize=(10, 3.8))
        xs = np.arange(len(c5))
        ax[0].bar(xs - 0.2, [c["inlet_nse_mean"] for c in c5], 0.38, color=BLUE, label="mean of inlets 1-4")
        ax[0].bar(xs + 0.2, [c["outfall_nse"] for c in c5], 0.38, color=ORANGE, label="outfall")
        ax[0].set_ylabel("Nash-Sutcliffe efficiency (1 is perfect)")
        ax[0].set_ylim(min(-1.0, min(min(c["inlet_nse_mean"], c["outfall_nse"]) for c in c5)) if min(min(c["inlet_nse_mean"], c["outfall_nse"]) for c in c5) > -3 else -3, 1.05)
        ax[1].bar(xs - 0.2, [c["inlet_abs_sum_l"] for c in c5], 0.38, color=BLUE, label="sum of absolute inlet volume errors")
        ax[1].bar(xs + 0.2, [abs(c["inlet_signed_sum_l"]) for c in c5], 0.38, color=ORANGE, label="absolute value of their signed sum")
        ax[1].set_ylabel("litres")
        for x in ax:
            x.set_xticks(xs, [c["test"] for c in c5])
            x.legend(frameon=False, fontsize=7)
            x.grid(axis="x", visible=False)
        fig.suptitle("Element level against outfall level, 5 cm baseline", fontsize=10)
        fig.tight_layout()
        fig.savefig(OUT / "element_vs_outfall.png")
        plt.close(fig)
    print("scored", len(runs), "runs ->", OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
