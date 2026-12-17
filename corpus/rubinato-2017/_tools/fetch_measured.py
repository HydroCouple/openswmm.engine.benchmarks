#!/usr/bin/env python3
"""Fetch the Rubinato et al. (2017) experimental datasets (Zenodo record 1434156, CC BY 4.0).

Downloads the five workbooks into DEST, checks each SHA-256, and exports every
sheet to CSV (DEST/csv/) with tools/xlsx_dump.py, under the names
reduce_measured.py expects.

usage: fetch_measured.py DEST
"""
import hashlib
import sys
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tools"))
import xlsx_dump

RECORD = "https://zenodo.org/api/records/1434156/files/"
STEM = ("Experimental calibration and validation of sewer_surface flow exchange equations "
        "in steady and unsteady flow conditions_Experimental datasets {}_Paper 2.xlsx")
FILES = {
    "Weir S1": "4a30972185f052c412c8fa2a5790ccebc7d2ae2b8a6508a31f3d05ed15bf1b47",
    "Sub S2": "f4d0219950d239ccf21ce48b405a4edb6bfb5957d6222426c9efb0e144b50644",
    "Orifice S3": "5c74859555892749d011d5c17f7cc4e3bf1110474eca9fff0feac339f574381d",
    "Orifice S4": "a1ef563054a9444dbd034e29b8db0349dd78895f0eff90e521d112347a5e178d",
    "Unsteady": "ef54b43a3d44b3a279b9d957432042b7370335214e0b572bf689126d6fdc417d",
}


def main(dest):
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    for name, sha in FILES.items():
        path = dest / f"rubinato2017_{name.replace(' ', '_')}.xlsx"
        if not path.exists():
            urllib.request.urlretrieve(RECORD + urllib.parse.quote(STEM.format(name)) + "/content", path)
        if hashlib.sha256(path.read_bytes()).hexdigest() != sha:
            raise SystemExit(f"checksum mismatch: {path}")
        xlsx_dump.dump(path)


if __name__ == "__main__":
    main(sys.argv[1])
