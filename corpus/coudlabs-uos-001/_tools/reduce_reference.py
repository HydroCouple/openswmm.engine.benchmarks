#!/usr/bin/env python3
"""Reduce Co-UDlabs UOS_001 'combination.xlsx' to one table of time-averaged tests.

Input: the sixteen sheets of combination.xlsx (Zenodo 10.5281/zenodo.10683906,
CC BY 4.0) exported to CSV, one file per sheet (see fetch_data.py). Each sheet
is one lid geometry (NG no grate, SD small diameter, G1..G6) with (SF) or
without (NSF) surface inflow; rows are steady tests, values are the authors'
time averages.

Output: reference/all_tests.csv (every non-empty row) and
reference/no_grate_tests.csv (the NG rows, the only geometry the engine's
lidless manhole represents). Qe = Q3 - Q4 is computed here.

Kept as given: heads in mm with the datum the source uses (the data report
does not state it). In the NSF sheets the source prints 0.1 for the surface
inflow and the surface depth in every row; those are placeholders, not
measurements, and are written as empty cells.

usage: reduce_reference.py CSV_DIR OUT_DIR
"""
import csv
import sys
from pathlib import Path

FIELDS = ["test", "geometry", "surface_flow", "q3_lps", "q4_lps", "qe_lps", "q1_lps", "q2_lps",
          "h_surface_mm", "h_pipe_up_mm", "h_pipe_down_mm"]


def num(x):
    return f"{float(x):.4f}"


def main(csv_dir, out_dir):
    rows = []
    for geometry in ("NG", "SD", "G1", "G2", "G3", "G4", "G5", "G6"):
        for sf in ("NSF", "SF"):
            with (Path(csv_dir) / f"combination__{geometry}_{sf}.csv").open(newline="", encoding="utf-8") as f:
                for r in csv.reader(f):
                    if len(r) < 4 or not r[1].startswith(geometry + "_") or r[2] == "":
                        continue          # headers, and tests the source lists with no values
                    if sf == "NSF":       # Q3 Q4 Q1 _ depth up down
                        q3, q4, up, down = r[2], r[3], r[7], r[8]
                        q1 = q2 = hs = ""
                    else:                 # Q3 Q4 Q1 Q2 _ depth up down
                        q3, q4, up, down = r[2], r[3], r[8], r[9]
                        q1, q2, hs = num(r[4]), num(r[5]), num(r[7])
                    rows.append(dict(test=r[1], geometry=geometry, surface_flow=sf, q3_lps=num(q3),
                                     q4_lps=num(q4), qe_lps=num(float(q3) - float(q4)), q1_lps=q1,
                                     q2_lps=q2, h_surface_mm=hs, h_pipe_up_mm=num(up), h_pipe_down_mm=num(down)))
    for name, keep in (("all_tests.csv", rows), ("no_grate_tests.csv", [r for r in rows if r["geometry"] == "NG"])):
        with (Path(out_dir) / name).open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=FIELDS)
            w.writeheader()
            w.writerows(keep)
    print(len(rows), "tests;", sum(r["geometry"] == "NG" for r in rows), "no-grate")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
