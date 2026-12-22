#!/usr/bin/env python3
"""Reduce the measured block tests (Zenodo 7941067, CC BY 4.0) to 1 s block means.

Reads experimental_database.db (5 Hz) and writes, next to this file:
  reference/T01.csv .. T12.csv  time_s (block end), inlet 1-4, outfall and roof flows in l/s,
                                gauge depths in m; an empty field where the database has no value
  reference/steady.csv          the single steady values of T1-T3: grate (inlet 5) and manholes, l/s
  reference/zero_offset.csv     mean and drift of every flow channel over 0-100 s (used for the bands)
The database labels its flow columns m3/s; the numbers are l/s (see data_inventory.md) and are
written here unchanged. Nothing is smoothed, shifted or filled.

usage: python suites/coupling/coruna/reduce.py [SOURCES_X_DIR]
"""
from __future__ import annotations

import csv
import sqlite3
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
FLOWS = ["Inlet_1", "Inlet_2", "Inlet_3", "Inlet_4", "Outfall", "Roof_1", "Roof_2", "Roof_3", "Roof_4"]
STEADY = ["Inlet_5", "In_Manhole_1", "In_Manhole_2", "In_Manhole_3", "In_Manhole_4"]
GAUGES = [f"d_gauge_{i:02d}" for i in range(1, 10)]


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    src = Path(argv[0]) if argv else HERE.parents[2] / "results" / "coupling" / "y3_coruna" / "sources" / "x"
    db = sqlite3.connect(f"file:{src / 'experimental_database.db'}?mode=ro", uri=True)
    out = HERE / "reference"
    out.mkdir(exist_ok=True)
    steady, zero = [], []
    for table, in db.execute("select name from sqlite_master where type='table' and name like 'T%' order by name"):
        test = table[:3]
        cols = [r[1] for r in db.execute(f'pragma table_info("{table}")')]
        a = np.array(db.execute(f'select * from "{table}"').fetchall(), dtype=float)
        t = a[:, 0]
        if not (len(t) == 3001 and abs(t[1] - t[0] - 0.2) < 1e-9):
            raise SystemExit(f"{table}: unexpected time base")
        col = lambda prefix: a[:, next(i for i, c in enumerate(cols) if c.startswith(prefix + "[") or c.startswith(prefix + "_mh["))]
        block = lambda v: np.array([np.nan if np.isnan(v[1 + 5 * k:6 + 5 * k]).any() else v[1 + 5 * k:6 + 5 * k].mean() for k in range(600)])
        series = {n: block(col(n)) for n in FLOWS + GAUGES}
        with (out / f"{test}.csv").open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["time_s"] + [n + "_lps" for n in FLOWS] + [n + "_m" for n in GAUGES])
            for k in range(600):
                w.writerow([k + 1] + ["" if np.isnan(series[n][k]) else f"{series[n][k]:.6g}" for n in FLOWS + GAUGES])
        if any(c.startswith("In_Manhole_1") for c in cols):
            vals = {n: col(n) for n in STEADY}
            if any(np.nanmax(v) - np.nanmin(v) > 1e-12 for v in vals.values()):
                raise SystemExit(f"{table}: a steady column is not constant")
            steady.append([test] + [f"{vals[n][0]:.6g}" for n in STEADY])
        for n in FLOWS:
            v = col(n)
            if np.isnan(v[:501]).all():
                continue
            zero.append([test, n, f"{np.nanmean(v[:501]):.6g}", f"{abs(np.nanmean(v[:251]) - np.nanmean(v[251:501])):.6g}"])
    with (out / "steady.csv").open("w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows([["test"] + [n + "_lps" for n in STEADY]] + steady)
    with (out / "zero_offset.csv").open("w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows([["test", "channel", "mean_0_100s_lps", "drift_between_halves_lps"]] + zero)
    print("wrote", len(list(out.glob("T*.csv"))), "tests to", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
