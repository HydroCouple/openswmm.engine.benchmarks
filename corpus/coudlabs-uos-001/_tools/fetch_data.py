#!/usr/bin/env python3
"""Fetch Co-UDlabs UOS_001 (Zenodo 10.5281/zenodo.10683906, CC BY 4.0).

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

FILES = [('combination.xlsx', 'https://zenodo.org/api/records/10683906/files/combination.xlsx/content', '9646d26faf5c0e90e81a20c5c582a412a5c404d5a35f32b80ef8eca0c1bad937'),]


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
