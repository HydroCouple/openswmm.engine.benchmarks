"""University of Kansas bridge flume (RD-52 section 4.3.9): geometry, inputs and measured levels.

Dimensions: RD-52, September 2020 edition, Tables 4-36 and 4-37 and Figures 4-86 to 4-93,
at the report's 20:1 scale, in feet. Nothing is measured off a plot except the streamwise
pier spacing (9 ft), which no text gives. Table 4-36 prints the right pier station as
126.16 ft; Figure 4-89 shows 15.32 ft between the piers, which is used here.
"""
from __future__ import annotations

import csv
from pathlib import Path

import numpy as np

FT = 0.3048
CFS = FT ** 3
CENTRE = 240.0                      # bridge centre, ft from the inlet and from the outlet
T_END, REPORT, WINDOW = 900, 20, 600    # s; graded levels are means over the last WINDOW seconds
L, B, ZB, ZTOP, N = 480.0, 126.68, 13.48, 25.15, 0.0233
Y_TOE_L, Y_BED_L, Y_BED_R, Y_TOE_R = 51.5, 55.165, 71.515, 75.18
PIER, PIER_DX = 1.042, 4.5          # diameter; half the streamwise spacing (read from Figure 4-98)


def _measured():
    rows = list(csv.reader((Path(__file__).parent / "measured.csv").open(encoding="utf-8")))
    flow = dict(zip(range(1, 10), map(float, rows[1][1:])))
    data = np.array([[float(v) for v in r] for r in rows[2:]])
    return data[:, 0], flow, {r: data[:, r] for r in range(1, 10)}


#: Piezometer stations (ft from the outlet), discharge by run (cfs), measured level by run (ft)
STN, Q, LAB = _measured()


def bed(y):
    return np.interp(y, [0, Y_TOE_L, Y_BED_L, Y_BED_R, Y_TOE_R, B], [ZB, ZB, 0, 0, ZB, ZB])


def terrain(x, y, xc):
    """Channel plus two spill-through abutments with rounded toes (Fig. 4-93)."""
    s = np.maximum(np.abs(x - xc) - 9.58 / 2, 0) / ((21.25 - 9.58) / 2)
    e = np.maximum(np.minimum(y, B - y) - 38.73, 0) / 6.27
    up = 1 - np.hypot(s, e)
    return np.where(up > 0, np.maximum(bed(y), ZB + (ZTOP - ZB) * up), bed(y))


def lines(breaks, sizes):
    out = [breaks[0]]
    for a, b, h in zip(breaks[:-1], breaks[1:], sizes):
        n = max(1, int(round((b - a) / h)))
        out += list(a + (b - a) * np.arange(1, n + 1) / n)
    return np.array(out)


def mesh(xc, h):
    p, q = PIER_DX - PIER / 2, PIER_DX + PIER / 2
    X = lines([0, xc - 90, xc - 40, xc - 10.625, xc - q, xc - p, xc + p, xc + q, xc + 10.625,
               xc + 40, xc + 90, L], np.array([4, 2, 1, 1, 1.1, 1, 1.1, 1, 1, 2, 4]) * h)
    half = [0, 30, 38.73, 45, Y_TOE_L, Y_BED_L, Y_BED_L + PIER, B / 2]
    Yh = lines(half, np.array([2.5, 1.5, 1, 1.3, 1.22, 1.1, 1.1]) * h)
    return X, np.concatenate([Yh, (B - Yh)[::-1][1:]])


def hms(s):
    return f"{int(s) // 3600}:{int(s) % 3600 // 60:02d}:{int(s) % 60:02d}"


def nid(i):
    return f"N{i:04d}"


def lid(i):
    return f"C{i:04d}"


def deck2d(run, opts, h=2.0, xc=CENTRE):
    X, Y, tail = *mesh(xc, h), LAB[run][-1]
    nx, ny = X.size - 1, Y.size - 1
    XX, YY = np.meshgrid(X, Y)
    Z = terrain(XX, YY, xc)
    cx, cy = (X[1:] + X[:-1]) / 2, (Y[1:] + Y[:-1]) / 2
    # upstream discharge spread by conveyance (d^5/3), at the measured upstream level
    d = np.maximum(LAB[run][0] - (Z[1:, 0] + Z[:-1, 0]) / 2, 0)
    w = np.diff(Y)
    qin = Q[run] * d ** (5 / 3) / (d ** (5 / 3) * w).sum()          # cfs/ft
    # start: level surfaces up- and downstream of the bridge
    eta = np.interp(cx, [xc - 15, xc + 15], [LAB[run][0], tail])
    nv = nx + 1
    pier = np.zeros((ny, nx), bool)
    for sx in (-1, 1):
        ix = np.abs(cx - (xc + sx * PIER_DX)) < PIER / 2
        for yc in (Y_BED_L + PIER / 2, Y_BED_R - PIER / 2):
            pier |= np.outer(np.abs(cy - yc) < PIER / 2, ix)
    cells, bcs, c = [], [], 0
    for j in range(ny):
        for i in range(nx):
            if pier[j, i]:
                continue                                            # a pier is a hole in the mesh
            v = [j * nv + i, j * nv + i + 1, (j + 1) * nv + i + 1, (j + 1) * nv + i]
            zc = (Z[j, i] + Z[j, i + 1] + Z[j + 1, i + 1] + Z[j + 1, i]) / 4
            cells.append(f"{v[0]} {v[1]} {v[2]} {v[3]} {N} {max(0, eta[i] - zc) * FT:.9g}")
            if i == 0:
                bcs.append(f"{c} 2 SPECIFIED_FLOW {-qin[j] * FT * FT:.9g}")
            if i == nx - 1:
                bcs.append(f"{c} 0 SPECIFIED_STAGE {tail * FT:.9g}")
            c += 1
    o2 = {"INTEGRATOR": "EXPLICIT", "BACKEND": "CPU", "REPORT_2D": "NO", "OUTPUT_FILE": "surface.h5",
          "OUTPUT_PRECISION": "FLOAT64", "RAINFALL_MODE": "NONE", **opts}
    head = f"""[TITLE]
;; RD-52 4.3.9 bridge flume, run {run}: {Q[run]} cfs, 20:1 scale, mesh factor {h:g}, bridge at station {L - xc:g} ft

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
END_TIME {hms(T_END)}
REPORT_STEP {hms(REPORT)}
WET_STEP {hms(REPORT)}
DRY_STEP {hms(REPORT)}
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
JD1 -20 -20
OD1 -40 -20

[2D_OPTIONS]
""" + "\n".join(f"{k} {v}" for k, v in o2.items())
    V = [f"{XX[j, i] * FT:.9g} {YY[j, i] * FT:.9g} {Z[j, i] * FT:.9g}" for j in range(ny + 1) for i in range(nv)]
    return "\n".join([head, "", "[2D_VERTICES]", ";; UNITS: SI (m)"] + V + ["", "[2D_QUADS]"] + cells
                     + ["", "[2D_BOUNDARY_CONDITIONS]"] + bcs + [""])


def deck1d(run, opts, bridge=True, xc=CENTRE):
    """Section B-B conduits of 10 ft; the two conduits at the bridge carry section A-A less the piers.
    No entrance or exit loss coefficient is set: SWMM has no bridge routine."""
    n, tail = 48, LAB[run][-1]
    x = np.arange(n + 1) * 10.0
    at = np.argsort(np.abs((x[1:] + x[:-1]) / 2 - xc))[:2]
    bb = [(ZTOP + 10, 0), (ZB, 0), (ZB, Y_TOE_L), (0, Y_BED_L), (0, Y_BED_R), (ZB, Y_TOE_R), (ZB, B), (ZTOP + 10, B)]
    p = PIER
    aa = [(ZTOP + 10, 38.73), (ZTOP, 38.73), (ZB, 45), (ZB, Y_TOE_L), (0, Y_BED_L + p), (0, Y_BED_R - p),
          (ZB, Y_TOE_R), (ZB, 81.68), (ZTOP, 87.95), (ZTOP + 10, 87.95)]
    o = {"FLOW_UNITS": "CFS", "FLOW_ROUTING": "DYNWAVE", "INFILTRATION": "HORTON", "LINK_OFFSETS": "DEPTH",
         "MIN_SLOPE": "0", "SKIP_STEADY_STATE": "NO", "START_DATE": "01/01/2026", "START_TIME": "00:00:00",
         "REPORT_START_DATE": "01/01/2026", "REPORT_START_TIME": "00:00:00", "END_DATE": "01/01/2026",
         "END_TIME": "1:00:00", "REPORT_STEP": "0:00:20", "WET_STEP": "0:01:00", "DRY_STEP": "0:01:00",
         "ROUTING_STEP": "0.1", "VARIABLE_STEP": "0.75", "LENGTHENING_STEP": "0", "INERTIAL_DAMPING": "PARTIAL",
         "NORMAL_FLOW_LIMITED": "BOTH", "MAX_TRIALS": "20", "HEAD_TOLERANCE": "0.0005", **opts}
    T = ["[TITLE]", f"RD-52 4.3.9 bridge flume, run {run}, 1D", "", "[OPTIONS]"] + [f"{k} {v}" for k, v in o.items()]
    T += ["", "[JUNCTIONS]"] + [f"{nid(i)} 0 35 {tail:.6g} 0 0" for i in range(n)]
    T += ["", "[OUTFALLS]", f"{nid(n)} 0 FIXED {tail:.6g} NO", "", "[CONDUITS]"]
    T += [f"{lid(i)} {nid(i)} {nid(i + 1)} 10 {N} 0 0 0 0" for i in range(n)]
    T += ["", "[XSECTIONS]"] + [f"{lid(i)} IRREGULAR {'AA' if bridge and i in at else 'BB'} 0 0 0 1" for i in range(n)]
    T += ["", "[TRANSECTS]"]
    for name, g in (("BB", bb), ("AA", aa)):
        T += [f"NC {N} {N} {N}", f"X1 {name} {len(g)} {g[0][1]} {g[-1][1]} 0 0 0 0 0 0"]
        T += ["GR " + " ".join(f"{z:g} {s:g}" for z, s in g[k:k + 5]) for k in range(0, len(g), 5)]
    T += ["", "[INFLOWS]", f'{nid(0)} FLOW "" FLOW 1.0 1.0 {Q[run]}', "", "[REPORT]", "CONTINUITY YES",
          "NODES ALL", "LINKS ALL", ""]
    return "\n".join(T) + "\n"


def backwater(run, n=480):
    """Standard-step profile from the outlet for the flume without the bridge: (distance up, level), ft.

    Composite section, one Manning n, horizontal bed; energy equation with the mean friction slope.
    """
    g = 32.2
    pts = [(ZTOP + 10, 0), (ZB, 0), (ZB, Y_TOE_L), (0, Y_BED_L), (0, Y_BED_R), (ZB, Y_TOE_R), (ZB, B), (ZTOP + 10, B)]

    def head(h):
        A = P = 0.0
        for (z0, s0), (z1, s1) in zip(pts[:-1], pts[1:]):
            lo, hi, w = min(z0, z1), max(z0, z1), abs(s1 - s0)
            if h > lo:
                f = 1.0 if h >= hi else (h - lo) / (hi - lo)
                P += f * np.hypot(w, z1 - z0)
                A += w * (h - (z0 + z1) / 2) if h >= hi else f * w * (h - lo) / 2
        return h + Q[run] ** 2 / (2 * g * A * A), (Q[run] * N / 1.486 / A) ** 2 * (P / A) ** (4 / 3)

    h = LAB[run][-1]
    out = [h]
    for _ in range(n):
        e, s = head(h)
        lo, hi = h, h + 1
        for _ in range(60):
            m = (lo + hi) / 2
            e2, s2 = head(m)
            lo, hi = (m, hi) if e2 - e < (s + s2) / 2 * L / n else (lo, m)
        h = lo
        out.append(h)
    return np.arange(n + 1) * L / n, np.array(out)
