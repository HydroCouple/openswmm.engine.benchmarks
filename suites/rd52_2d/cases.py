"""Inputs and references of the two RD-52 cases whose data have to be fetched: run-up and Malpasset."""
from __future__ import annotations

import csv
import hashlib
import struct
import urllib.request
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
_ANUGA = ("https://raw.githubusercontent.com/anuga-community/anuga_core/5e918a80fce056aa97ddb28a16fa826d648a5a15/"
          "validation_tests/analytical_exact/landslide_tsunami/DATA/")
_TELEMAC = ("https://raw.githubusercontent.com/ogoe/OpenTelemac/0e7a83278e8d9c8b9bf7390a2e9e113432ec0c5f/"
            "examples/telemac2d/malpasset/")
#: Fetched, never stored: the first five files carry no clear licence and the mesh is distributed under the GPL.
FILES = {
    "initial_condition.txt": (_ANUGA, "65c8524be3b496276817e672e7e58e1d7d92da3fe87d062c261012c22e06264d"),
    "Shoreline.csv": (_ANUGA, "36c230bbadc497e7ae8b1dc5b7646fc0ddc8a13db59ad46facc4cf7ced06e391"),
    "t160.csv": (_ANUGA, "c1c8ce19bb48dc78b714ac2a6ab51ba6f1eee15bf49ad829462177e7d2676734"),
    "t175.csv": (_ANUGA, "4fbd1ae33f4b26b85b5c229c907b2d79fea64c01009d0068fb0dae8c39cc6cda"),
    "t220.csv": (_ANUGA, "bb54025babd8ae519cf21c4021940ea5f04e59265931bd4565b3bce9a7622723"),
    "geo_malpasset-small.slf": (_TELEMAC, "15ae22bfdd7cc220aa8cb589c9d273e3d3c2a71c99b43c3ae89113ed9fa46eae"),
}
NEEDS = {"run-up": [f for f in FILES if not f.endswith(".slf")], "malpasset": ["geo_malpasset-small.slf"]}


def fetch(case, folder: Path) -> None:
    """Put the files of a case in `folder`, downloading what is missing; refuse any other content."""
    folder.mkdir(parents=True, exist_ok=True)
    for name in NEEDS[case]:
        path, (url, digest) = folder / name, FILES[name]
        if not path.exists():
            with urllib.request.urlopen(url + name, timeout=60) as r:
                data = r.read(8 << 20)
            if hashlib.sha256(data).hexdigest() != digest:
                raise ValueError(f"{name}: downloaded content is not the expected file")
            path.write_bytes(data)
        elif hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f"{path}: not the expected file")


def head(title, t_end, report, opts) -> str:
    hms = lambda s: f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}"
    o2 = {"INTEGRATOR": "EXPLICIT", "BACKEND": "CPU", "REPORT_2D": "NO", "OUTPUT_FILE": "surface.h5",
          "OUTPUT_PRECISION": "FLOAT64", "RAINFALL_MODE": "NONE", "MOMENTUM_EQUATION": "FULL_SWE", **opts}
    return f"""[TITLE]
;; {title}

[OPTIONS]
FLOW_UNITS CMS
INFILTRATION HORTON
FLOW_ROUTING DYNWAVE
LINK_OFFSETS DEPTH
SKIP_STEADY_STATE NO
THREADS 1
START_DATE 01/01/2026
START_TIME 00:00:00
REPORT_START_DATE 01/01/2026
REPORT_START_TIME 00:00:00
END_DATE 01/01/2026
END_TIME {hms(t_end)}
REPORT_STEP {hms(report)}
WET_STEP {hms(report)}
DRY_STEP {hms(report)}
ROUTING_STEP 1

[JUNCTIONS]
JD1 0 10 0 0 0

[OUTFALLS]
OD1 0 FREE NO

[CONDUITS]
CD1 JD1 OD1 100 0.01 0 0 0

[XSECTIONS]
CD1 CIRCULAR 1.0 0 0 0 1

[COORDINATES]
JD1 -5000 -5000
OD1 -5100 -5000

[2D_OPTIONS]
""" + "\n".join(f"{k} {v}" for k, v in o2.items()) + "\n\n[2D_VERTICES]\n;; UNITS: SI (m)\n"


# ── 4.2.7 run-up on a frictionless 1:10 slope; x is positive offshore ───────
TIMES = (160, 175, 220)
WET = 0.05      # m; depth that marks the shoreline
#: Rows of cells. With one row the second-order slope fit has no neighbours across and falls back to first order.
ROWS = 3


def table(path, skip=1):
    return np.array([[float(v) for v in ln.replace(",", " ").split()]
                     for ln in path.read_text(encoding="utf-8").splitlines()[skip:] if ln.strip()]).T


def initial(folder):
    lines = (folder / "initial_condition.txt").read_text(encoding="utf-8").splitlines()
    return table(folder / "initial_condition.txt", next(i for i, s in enumerate(lines) if s.startswith("x (m)")) + 1)


def runup_grid():
    """3 m cells for x < 300 m, growing by 5 % a cell to 10 m, as RD-52 describes."""
    xs = [300.0]
    while xs[-1] > -400:
        xs.append(xs[-1] - 3)
    xs, d = xs[::-1], 3.0
    while xs[-1] < 50000:
        d = min(d * 1.05, 10)
        xs.append(xs[-1] + d)
    return np.array(xs)


def runup_input(folder, opts):
    X, (x0, e0) = runup_grid(), initial(folder)
    n, c = X.size - 1, (X[1:] + X[:-1]) / 2
    h = np.maximum(np.where(c >= 0, np.interp(c, x0, e0), e0[0]) + c / 10, 0)
    rows = [f"{x:.9g} {10 * j} {-x / 10:.9g}" for j in range(ROWS + 1) for x in X] + ["", "[2D_QUADS]"]
    rows += [f"{j * (n + 1) + i} {j * (n + 1) + i + 1} {(j + 1) * (n + 1) + i + 1} {(j + 1) * (n + 1) + i} 1e-08 {h[i]:.12g}"
             for j in range(ROWS) for i in range(n)]
    return head("RD-52 4.2.7 long-wave run-up on a planar slope", 360, 1, opts) + "\n".join(rows) + "\n"


# ── 4.4.1 Malpasset dam break ───────────────────────────────────────────────
def selafin(path):
    """Nodes, triangles and variables of a big-endian single-precision SELAFIN geometry."""
    b, p, rec = path.read_bytes(), 0, []
    while p + 8 <= len(b):                       # this copy ends with one stray byte
        n = struct.unpack(">i", b[p:p + 4])[0]
        rec.append(b[p + 4:p + 4 + n])
        p += 8 + n
    nv = struct.unpack(">2i", rec[1])[0]
    k = 3 + nv + (struct.unpack(">10i", rec[2 + nv])[9] == 1)
    ne, _, ndp = struct.unpack(">4i", rec[k])[:3]
    f = lambda i: np.frombuffer(rec[i], ">f4").astype(float)
    tri = np.frombuffer(rec[k + 1], ">i4").reshape(ne, ndp).astype(int) - 1
    return f(k + 3), f(k + 4), tri, {rec[2 + i][:16].decode("latin-1").strip(): f(k + 6 + i) for i in range(nv)}


def malpasset_mesh(folder):
    """x, y, z at nodes, triangles, initial depth and area of each cell. Wet cells have two or more wet nodes."""
    x, y, t, v = selafin(folder / "geo_malpasset-small.slf")
    a, b, c = t.T
    A = .5 * ((x[b] - x[a]) * (y[c] - y[a]) - (x[c] - x[a]) * (y[b] - y[a]))
    t = np.where((A < 0)[:, None], t[:, [0, 2, 1]], t)
    d, z = v["WATER DEPTH"], v["BOTTOM"]
    eta = np.where(d > 0, v["FREE SURFACE"], -1e9)[t].max(1)
    h = np.where((d[t] > 0).sum(1) >= 2, np.maximum(eta - z[t].mean(1), 0), 0)
    return x, y, z, t, h, abs(A)


def malpasset_input(folder, opts, n):
    x, y, z, t, h, _ = malpasset_mesh(folder)
    rows = [f"{a:.9g} {b:.9g} {c:.9g}" for a, b, c in zip(x, y, z)] + ["", "[2D_TRIANGLES]"]
    rows += [f"{a} {b} {c} {n:g} {d:.9g}" for (a, b, c), d in zip(t, h)]
    return head(f"RD-52 4.4.1 Malpasset dam break, n {n:g}", 4000, 5, opts) + "\n".join(rows) + "\n"


def measured():
    with open(HERE / "malpasset_measured.csv", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def locate(x, y, t, px, py) -> int:
    """The triangle that holds a point."""
    g = np.full(len(t), np.inf)
    for i, j in ((0, 1), (1, 2), (2, 0)):
        u, v = t[:, i], t[:, j]
        g = np.minimum(g, (x[v] - x[u]) * (py - y[u]) - (y[v] - y[u]) * (px - x[u]))
    return int(g.argmax())
