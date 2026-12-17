#!/usr/bin/env python3
"""Reduce the Martins et al. (2017) supplementary time series to per-test statistics.

Input: the ten 'Test N' sheets of nurw_a_1279193_sm9406.xlsx (figshare 4738003,
CC BY 4.0) exported to CSV, one file per sheet (see fetch_data.py). Columns:
Time [s], Q1, Q3, Q4 [l/s], P0..P5 [mm]; 2 Hz for about 300 s.

Output: martins-2017-flume-t01/reference/steady_tests.csv, one row per test. Nothing is filtered or
dropped. Qe = Q3 - Q4 and Q2 = Qe + Q1 (the paper's Equations 1 and 2) are
computed per sample and then averaged. Quartiles are the paper's own error
band for the heads (its Figure 4).

usage: reduce_reference.py CSV_DIR OUT_CSV
"""
import csv
import statistics as st
import sys
from pathlib import Path

GAUGES = ["P0", "P1", "P2", "P3", "P4", "P5"]


def main(csv_dir, out):
    rows = []
    for n in range(1, 11):
        with (Path(csv_dir) / f"nurw_a_1279193_sm9406__Test_{n}.csv").open(newline="", encoding="utf-8") as f:
            data = [r for r in csv.DictReader(f) if r["Time [s]"] != ""]
        col = lambda k: [float(r[k]) for r in data]  # noqa: E731
        q1, q3, q4 = col("Q1 [l/s]"), col("Q3 [l/s]"), col("Q4 [l/s]")
        qe = [a - b for a, b in zip(q3, q4)]
        row = {"test": n, "n_samples": len(data), "duration_s": float(data[-1]["Time [s]"])}
        for name, v in (("q1", q1), ("q3", q3), ("q4", q4), ("qe", qe)):
            row[name + "_lps"] = f"{st.fmean(v):.4f}"
            row[name + "_sd_lps"] = f"{st.stdev(v):.4f}"
        for g in GAUGES:
            v = col(g + " [mm]")
            q = st.quantiles(v, n=4, method="inclusive")
            row[g + "_mean_mm"] = f"{st.fmean(v):.3f}"
            row[g + "_sd_mm"] = f"{st.stdev(v):.3f}"
            row[g + "_q25_mm"] = f"{q[0]:.3f}"
            row[g + "_q75_mm"] = f"{q[2]:.3f}"
        rows.append(row)
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
