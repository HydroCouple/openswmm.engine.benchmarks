#!/usr/bin/env python3
"""Download the A Coruña facility dataset (Zenodo 7941067, CC BY 4.0) and verify it.

Sañudo, E., Cea, L., Puertas, J., Naves, J., Anta, J. (2023). Experimental dataset on a
large-scale urban drainage physical facility. Zenodo. doi:10.5281/zenodo.7941067

Files are written to DEST (default results/coupling/y3_coruna/sources, which git ignores),
checked against the SHA-256 values below and the archives unpacked into DEST/x. A file that
is already present with the right checksum is not downloaded again. 08_Multimedia.zip
(52 MB of photographs and video) is not needed and not fetched.

usage: python suites/coupling/coruna/fetch_data.py [DEST]
"""
from __future__ import annotations

import hashlib
import sys
import urllib.request
import zipfile
from pathlib import Path

RECORD = "https://zenodo.org/api/records/7941067/files/{}/content"
FILES = {
    "00_Readme.pdf": "38ab9c558757071a6a4fe55afae576813ad36cc461353cd589f60a9432d3827a",
    "01_Physical_model_description.pdf": "3c8dd79cbf2abfb28fa87ffda9f23388249f054c63f8c135a480f9518b97bf19",
    "02_Geometries.zip": "efc8394f6389a0de17361076d0ca0afb9458364739bc4baebc527f21bef1ed0d",
    "03_Rain_intensity_maps.zip": "09d479d85d53acb0c18b32778313f84b6bef3e1760f4c03de06051cbc1af3eeb",
    "04_Digital_Elevation_Models.zip": "bb62325021656ecfd5024c78e4a411075467e859d198b5f5cc4e67c67f3f4b3f",
    "05_Experimental_procedure.pdf": "3839eda4a4be066adccc518a641bde1ef27c5e5a382f314ee460a6460298e245",
    "06_Hydraulic_tests_database.zip": "fcd25ed7de5e0f37516dcca0e5815cdd2de63628fb728ef4a6c4d120a88e9750",
    "07_Supplementary_material.zip": "47010fa98196075bf8e571f075edb160e6f96039e5303c46cd6511e5c5cebe7e",
}
DEFAULT_DEST = Path(__file__).resolve().parents[3] / "results" / "coupling" / "y3_coruna" / "sources"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    dest = Path(argv[0]).resolve() if argv else DEFAULT_DEST
    (dest / "x").mkdir(parents=True, exist_ok=True)
    for name, want in FILES.items():
        path = dest / name
        if not (path.exists() and sha256(path) == want):
            print("downloading", name, flush=True)
            request = urllib.request.Request(RECORD.format(name), headers={"User-Agent": "benchmark-fetch/1.0"})
            with urllib.request.urlopen(request, timeout=300) as response, path.open("wb") as f:
                for block in iter(lambda: response.read(1 << 20), b""):
                    f.write(block)
        got = sha256(path)
        if got != want:
            print(f"CHECKSUM MISMATCH {name}: {got}", file=sys.stderr)
            return 1
        if name.endswith(".zip"):
            with zipfile.ZipFile(path) as z:
                for member in z.namelist():
                    if member.startswith(("/", "..")) or ".." in Path(member).parts:
                        print(f"unsafe archive member {member}", file=sys.stderr)
                        return 1
                z.extractall(dest / "x")
    print("ok:", dest)
    return 0


if __name__ == "__main__":
    sys.exit(main())
