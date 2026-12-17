#!/usr/bin/env python3
"""Fetch Martins et al. (2017) supplementary data (figshare 10.6084/m9.figshare.4738003.v1, CC BY 4.0).

The source files are not committed; only the reduced reference tables are.
Downloads each file into DEST, checks its SHA-256, and exports every sheet of
each .xlsx to DEST/csv/ with tools/xlsx_dump.py (standard library only), which
is what reduce_reference.py reads.

usage: fetch_data.py DEST
"""
import hashlib
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tools"))
import xlsx_dump

FILES = [('nurw_a_1279193_sm9406.xlsx', 'https://ndownloader.figshare.com/files/7738642', '43c0d3a9d8a60fac07effff974b2db6df8111d78420f047ab6087e53a8492710'),]


def main(dest):
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    for name, url, sha256 in FILES:
        path = dest / name
        if not path.exists():
            with urllib.request.urlopen(url) as r:
                path.write_bytes(r.read())
        got = hashlib.sha256(path.read_bytes()).hexdigest()
        if got != sha256:
            raise SystemExit(f"{name}: SHA-256 {got}, expected {sha256}")
        if name.endswith(".xlsx"):
            xlsx_dump.dump(str(path))
        print("ok", name)


if __name__ == "__main__":
    main(sys.argv[1])
