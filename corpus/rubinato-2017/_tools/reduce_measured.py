#!/usr/bin/env python3
"""Reduce the Rubinato et al. (2017) raw series (Zenodo record 1434156, CC BY 4.0).

Input: the five workbooks of the record exported to CSV, one file per sheet
(see fetch_measured.py). 20 Hz series of Q1, Q3, Q4 (l/s), the sewer pressure
head 'PM UP' and the surface depth 'P7 = Hs' (mm), as the record gives them
("raw post calibration values", unfiltered).

Output, in rubinato-2017-flume-unsteady-measured/reference/:
  steady_measured_means.csv   one row per steady test: plain means and standard
                              deviations of every column, and Qe = Q3 - Q4
                              (S1 has no Q3 column: Qe = -Q4, flow into the sewer).
  unsteady_T<n>.csv           tests T1..T9 as 1 s block means (20 samples each;
                              a last partial block is dropped), with
                              qe_lps = Q3 - Q4, positive to the surface.
Nothing else is filtered, smoothed or removed.

usage: reduce_measured.py CSV_DIR
"""
import csv
import statistics as st
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "rubinato-2017-flume-unsteady-measured/reference"
STEADY = (("S1", "Weir_S1", 15), ("S2", "Sub_S2", 5), ("S3", "Orifice_S3", 8), ("S4", "Orifice_S4", 8))
KEYS = {"Q1": "q1", "Q3": "q3", "Q4": "q4", "PM": "h_p", "P7": "h_s"}


def read(path):
    with path.open(newline="", encoding="utf-8") as f:
        rows = list(csv.reader(f))
    names = [next(v for k, v in KEYS.items() if h.startswith(k)) if i else "t" for i, h in enumerate(rows[0])]
    data = [[float(x) for x in r] for r in rows[1:] if r and all(c != "" for c in r[:len(names)])]
    return names, data


def main(csv_dir):
    src = Path(csv_dir)
    steady = []
    for scenario, stem, count in STEADY:
        for n in range(1, count + 1):
            names, data = read(src / f"rubinato2017_{stem}__Test_{n}.csv")
            cols = dict(zip(names, zip(*data)))
            row = {"scenario": scenario, "test": n, "n_samples": len(data), "duration_s": f"{data[-1][0]:.2f}"}
            for k in ("q1", "q3", "q4", "h_p", "h_s"):
                unit = "lps" if k.startswith("q") else "mm"
                row[f"{k}_{unit}"] = f"{st.fmean(cols[k]):.4f}" if k in cols else ""
                row[f"{k}_sd_{unit}"] = f"{st.stdev(cols[k]):.4f}" if k in cols else ""
            qe = [a - b for a, b in zip(cols.get("q3", [0.0] * len(data)), cols["q4"])]
            row["qe_lps"], row["qe_sd_lps"] = f"{st.fmean(qe):.4f}", f"{st.stdev(qe):.4f}"
            steady.append(row)
    with (OUT / "steady_measured_means.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(steady[0]))
        w.writeheader()
        w.writerows(steady)
    for n in range(1, 10):
        names, data = read(src / f"rubinato2017_Unsteady__Test_{n}.csv")
        with (OUT / f"unsteady_T{n}.csv").open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["t_s", "q1_lps", "q3_lps", "q4_lps", "qe_lps", "h_p_mm", "h_s_mm"])
            for i in range(0, len(data) - 19, 20):
                block = dict(zip(names, (st.fmean(c) for c in zip(*data[i:i + 20]))))
                w.writerow([f"{data[i][0] + 0.5:.1f}", f"{block['q1']:.4f}", f"{block['q3']:.4f}", f"{block['q4']:.4f}",
                            f"{block['q3'] - block['q4']:.4f}", f"{block['h_p']:.3f}", f"{block['h_s']:.3f}"])


if __name__ == "__main__":
    main(sys.argv[1])
