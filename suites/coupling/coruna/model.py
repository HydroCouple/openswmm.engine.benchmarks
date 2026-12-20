"""Build the A Coruña facility model (Sañudo et al. 2024) from the Zenodo dataset.

Everything geometric comes from the dataset files (see fetch_data.py): the 5 cm street DEM,
the rain maps, the outlines of surface_geometry_input_Iber.shp and the sewer table of the
facility description. Values that are NOT from the dataset or the paper are collected in
ASSUMPTIONS below and repeated in the report.

build(sources, test, h, ...) returns the deck text, the per-cell rain forcing and the
element-to-cell maps the worker and the report need. Nothing here runs the engine or reads
a measurement.
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np

# ── documented values ─────────────────────────────────────────────────────────────
N_STREET, N_ROOF, N_PIPE = 0.016, 0.025, 0.008          # paper, section 2.2.4
WET_DRY = 0.0001                                         # paper: 0.1 mm
# facility description, Table 3 (m)
NODES = {"PI_1": (-7.982, 0.477, 1.612, 0.0), "MH_1": (-5.766, 0.546, 1.596, 1.213),
         "MH_2": (-1.885, 0.522, 1.566, 1.195), "MH_3": (1.888, 0.534, 1.545, 1.185),
         "MH_4": (5.732, 0.522, 1.536, 1.162), "PI_2": (1.879, -3.383, 1.638, 0.0)}
OUTFALL = ("OUT", 8.143, 0.506, 1.519)
# name, from, to, length, diameter, in offset, out offset
PIPES = [("P1_1", "PI_1", "MH_1", 2.217, 0.240, 0.0, 0.0), ("P1_2", "MH_1", "MH_2", 3.882, 0.240, 0.0, 0.0),
         ("P1_3", "MH_2", "MH_3", 3.773, 0.240, 0.0, 0.0), ("P1_4", "MH_3", "MH_4", 3.845, 0.240, 0.0, 0.0),
         ("P1_5", "MH_4", "OUT", 2.411, 0.240, 0.0, 0.0), ("P2", "PI_2", "MH_3", 3.919, 0.194, 0.0, 0.082)]
# outlines, surface_geometry_input_Iber.shp (m): x0, x1, y0, y1
INLETS = {"IN1": (-6.014, -5.514, 1.035, 1.235, "MH_1"), "IN2": (-2.132, -1.632, 1.035, 1.235, "MH_2"),
          "IN3": (1.635, 2.135, 1.035, 1.235, "MH_3"), "IN4": (5.491, 5.991, 1.035, 1.235, "MH_4")}
GRATE = ("IN5", 7.306, 7.436, -1.250, 1.260, "MH_4")
MH_DIAMETER = 0.58                                       # paper: surface diameter of the lid
MH_INNER_AREA = math.pi * 0.76 ** 2 / 4                  # paper: 800 mm outer, 20 mm wall
ROOFS = {  # name: x0, x1, y0, y1 (ROOF layer), slope % (Table 1), manhole (Table 1)
    "ROOF1": (-7.468, -0.419, -3.002, -1.475, 16.0, "MH_1"), "ROOF2": (2.919, 7.519, -3.002, -1.475, 26.0, "MH_4"),
    "ROOF3": (0.083, 7.519, 1.475, 2.884, 37.0, "MH_3"), "ROOF4": (-7.468, 0.083, 1.475, 2.884, 51.0, "MH_2")}
# Any point but (0, 0): the engine reads a gage at exactly (0, 0) as not located, and with no located
# gage NEAREST_NEIGHBOUR falls back to the mean of every gage, the four roof gages included.
STREET_GAGE = (0.1, 0.1)
SD1 = (-7.495, -1.250, 1.260)                            # x of the edge, y0, y1
SD2 = (-3.100, 0.043, 2.543)                             # y of the edge, x0, x1
GAUGES = {"d_gauge_01": (-6.51, 1.2), "d_gauge_02": (-5.01, 1.2), "d_gauge_03": (-2.63, 1.2),
          "d_gauge_04": (-1.13, 1.2), "d_gauge_05": (1.14, 1.2), "d_gauge_06": (2.63, 1.2),
          "d_gauge_07": (4.99, 1.2), "d_gauge_08": (6.49, 1.2), "d_gauge_09": (1.29, -1.25)}
# hyetographs: (start s after rain onset, end, nominal mm/h); procedure document Figure 2
HYETOGRAPHS = {"H1": [(0, 240, 30)], "H2": [(0, 240, 50)], "H3": [(0, 240, 80)],
               "H4": [(0, 15, 30), (60, 75, 50), (120, 135, 80)],
               "H5": [(0, 15, 50), (60, 90, 50), (135, 180, 50)],
               "H6": [(0, 30, 30), (30, 60, 50), (60, 90, 80), (90, 120, 80), (120, 150, 50), (150, 180, 30)]}
TESTS = {f"T{i:02d}": (f"H{(i - 1) % 6 + 1}", i > 6) for i in range(1, 13)}   # hyetograph, runoff generators on
WARMUP_RAIN_S, WARMUP_DRY_S, RAIN_ONSET_S, WINDOW_S = 120.0, 300.0, 120.0, 600.0
T0 = WARMUP_RAIN_S + WARMUP_DRY_S                        # simulation time of the measured t = 0

ASSUMPTIONS = {
    "inlet_box_depth_m": 0.38,           # paper: drain box 0.46 x 0.16 x 0.38 m
    "inlet_box_area_m2": 0.46 * 0.16,    # the same box; used only with storage_nodes
    "grate_box_depth_m": 0.10,           # paper: 0.08 m; 0.10 here so the 90 mm pipe fits below the rim
    "connection_pipe_fall": 0.02,        # not documented
    "connection_pipe_n": N_PIPE,         # PVC; not documented separately
    "inlet_perimeter_m": 1.4, "inlet_area_m2": 0.10,             # 0.5 x 0.2 m, full rectangle
    "grate_perimeter_m": 5.26, "grate_area_m2": 0.325,           # 2.5 x 0.13 m, full rectangle
}


def read_asc(path: Path):
    head = {}
    with open(path, encoding="utf-8") as f:
        for _ in range(6):
            k, v = f.readline().split()
            head[k.upper()] = float(v)
        a = np.loadtxt(f)
    return head, a


class Raster:
    """ESRI ASCII grid, bilinear at points; cells are value-at-centre, row 0 is the north row."""

    def __init__(self, path: Path):
        h, a = read_asc(path)
        self.cs, self.x0, self.y0 = h["CELLSIZE"], h["XLLCORNER"], h["YLLCORNER"]
        self.a = np.flipud(a)                                  # row 0 = south
        self.valid = self.a != h["NODATA_VALUE"]

    def at(self, x, y):
        x, y = np.asarray(x, float), np.asarray(y, float)
        fx, fy = (x - self.x0) / self.cs - 0.5, (y - self.y0) / self.cs - 0.5
        ny, nx = self.a.shape
        i0 = np.clip(np.floor(fx).astype(int), 0, nx - 2)
        j0 = np.clip(np.floor(fy).astype(int), 0, ny - 2)
        tx, ty = np.clip(fx - i0, 0, 1), np.clip(fy - j0, 0, 1)
        num = np.zeros(x.shape)
        den = np.zeros(x.shape)
        for dj, wy in ((0, 1 - ty), (1, ty)):
            for di, wx in ((0, 1 - tx), (1, tx)):
                ok = self.valid[j0 + dj, i0 + di]
                w = wx * wy * ok
                num += w * np.where(ok, self.a[j0 + dj, i0 + di], 0.0)
                den += w
        if np.any(den <= 0):
            raise ValueError(f"{int((den <= 0).sum())} points fall outside the valid raster")
        return num / den


def _lines(breaks, lo, hi, h):
    """Grid lines from lo to hi: forced lines kept in priority order, ~h spacing between them."""
    kept = [lo, hi]
    for b in breaks:
        if lo < b < hi and all(abs(b - k) >= 0.6 * h for k in kept):
            kept.append(b)
    kept.sort()
    out = [kept[0]]
    for a, b in zip(kept, kept[1:]):
        n = max(1, round((b - a) / h))
        out += [a + (b - a) * k / n for k in range(1, n + 1)]
    return np.array(out)


def in_domain(x, y):
    main = (x > -7.495) & (x < 7.519) & (y > -1.475) & (y < 1.475) & ~((x < -7.305) & ((y < -1.25) | (y > 1.26)))
    side = (x > -0.419) & (x < 2.919) & (y > -2.932) & (y <= -1.475)
    stub = (x > 0.043) & (x < 2.543) & (y > -3.100) & (y <= -2.932)
    return main | side | stub


def mesh(sources: Path, h: float):
    dem = Raster(sources / "SURFACE.asc")
    xb = [GRATE[1], GRATE[2]] + [v for r in INLETS.values() for v in r[:2]] + [-7.305, -0.419, 2.919, 0.043, 2.543]
    yb = [1.035, 1.235, -1.475, 1.475, -2.932, -1.25, 1.26, -1.33, 1.34]
    xs, ys = _lines(xb, -7.495, 7.519, h), _lines(yb, -3.100, 1.475, h)
    cx, cy = np.meshgrid(0.5 * (xs[:-1] + xs[1:]), 0.5 * (ys[:-1] + ys[1:]))
    keep = in_domain(cx, cy)
    vid = -np.ones((len(ys), len(xs)), int)
    jj, ii = np.nonzero(keep)
    for dj, di in ((0, 0), (0, 1), (1, 1), (1, 0)):
        vid[jj + dj, ii + di] = 0
    vj, vi = np.nonzero(vid == 0)
    vid[vj, vi] = np.arange(len(vj))
    vx, vy = xs[vi], ys[vj]
    vz = dem.at(vx, vy)
    quads = np.stack([vid[jj, ii], vid[jj, ii + 1], vid[jj + 1, ii + 1], vid[jj + 1, ii]], 1)  # SW SE NE NW
    ccx, ccy = cx[jj, ii], cy[jj, ii]
    area = (xs[ii + 1] - xs[ii]) * (ys[jj + 1] - ys[jj])
    cz = vz[quads].mean(1)
    # boundary edges of the two runoff generators (engine edge numbering: 0 E, 1 N, 2 W, 3 S)
    west = np.nonzero((np.abs(xs[ii] - SD1[0]) < 1e-9) & (ccy > SD1[1]) & (ccy < SD1[2]))[0]
    south = np.nonzero((np.abs(ys[jj] - SD2[0]) < 1e-9) & (ccx > SD2[1]) & (ccx < SD2[2]))[0]
    return dict(vx=vx, vy=vy, vz=vz, quads=quads, cx=ccx, cy=ccy, area=area, cz=cz, sd1=west, sd2=south,
                sd1_len=float((ys[jj[west] + 1] - ys[jj[west]]).sum()), sd2_len=float((xs[ii[south] + 1] - xs[ii[south]]).sum()))


def elements(m, single_cell: bool = False):
    """Cells of each coupled element: centre inside the outline, or the one nearest its centre."""
    cx, cy = m["cx"], m["cy"]
    out = {}
    for name, (x0, x1, y0, y1, _) in INLETS.items():
        out[name] = ((x0 + x1) / 2, (y0 + y1) / 2, (cx > x0) & (cx < x1) & (cy > y0) & (cy < y1))
    out[GRATE[0]] = ((GRATE[1] + GRATE[2]) / 2, (GRATE[3] + GRATE[4]) / 2,
                     (cx > GRATE[1]) & (cx < GRATE[2]) & (cy > GRATE[3]) & (cy < GRATE[4]))
    for name in ("MH_1", "MH_2", "MH_3", "MH_4"):
        x, y = NODES[name][:2]
        out[name] = (x, y, (cx - x) ** 2 + (cy - y) ** 2 < (MH_DIAMETER / 2) ** 2)
    cells = {}
    for name, (x, y, mask) in out.items():
        idx = np.nonzero(mask)[0]
        if single_cell or len(idx) == 0:
            idx = np.array([int(np.argmin((cx - x) ** 2 + (cy - y) ** 2))])
        cells[name] = idx
    return cells


def rain_fields(sources: Path, m):
    """Per-cell rain rate (m/s) for the three maps and the map mean over each roof (mm/h)."""
    cell, roof = {}, {}
    for mmh in (30, 50, 80):
        r = Raster(sources / f"rain_intensity_{mmh}mmh.asc")
        cell[mmh] = np.maximum(r.at(m["cx"], m["cy"]), 0.0) / 3.6e6
        roof[mmh] = {}
        for name, (x0, x1, y0, y1, _, _) in ROOFS.items():
            gx, gy = np.meshgrid(np.arange(x0 + 0.025, x1, 0.05), np.arange(max(y0, -3.0) + 0.025, min(y1, 3.0), 0.05))
            roof[mmh][name] = float(np.maximum(r.at(gx, gy), 0.0).mean())
    return cell, roof


def schedule(test: str):
    """[(sim start s, sim end s, map mm/h)] including the warm-up, sorted."""
    hyeto, _ = TESTS[test]
    return [(0.0, WARMUP_RAIN_S, 50)] + [(T0 + RAIN_ONSET_S + a, T0 + RAIN_ONSET_S + b, i) for a, b, i in HYETOGRAPHS[hyeto]]


def _clock(seconds: float) -> str:
    s = int(round(seconds))
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}"


def build(sources: Path, test: str, h: float, routing_step: float, lid_fraction: float = 1.0, *,
          law: str = "WEIR_ORIFICE", single_cell: bool = False, h_eps: float | None = None, pond: str | None = None,
          momentum: str = "FULL_SWE", dry_depth: float = WET_DRY, h_move: float = WET_DRY, gage_rain: bool = False,
          pipe_n: float = N_PIPE, sd_lps: float = 1.0, manholes: bool = True, storage_nodes: bool = False,
          threads: int = 3) -> dict:
    m = mesh(sources, h)
    cells = elements(m, single_cell)
    rain_cell, rain_roof = rain_fields(sources, m)
    sched = schedule(test)
    end = T0 + WINDOW_S
    L = []
    w = L.append
    w("[TITLE]")
    w(f"A Coruna urban drainage facility (Sanudo et al. 2024), test {test}, nominal cell {h} m")
    w("\n[OPTIONS]")
    for k, v in [("FLOW_UNITS", "LPS"), ("INFILTRATION", "HORTON"), ("FLOW_ROUTING", "DYNWAVE"), ("THREADS", threads),
                 ("START_DATE", "01/01/2026"), ("START_TIME", "00:00:00"), ("REPORT_START_DATE", "01/01/2026"),
                 ("REPORT_START_TIME", "00:00:00"), ("END_DATE", "01/01/2026"), ("END_TIME", _clock(end)),
                 ("REPORT_STEP", "00:01:00"), ("WET_STEP", "00:00:01"), ("DRY_STEP", "00:00:01"),
                 ("ROUTING_STEP", routing_step), ("VARIABLE_STEP", 0), ("MIN_SURFAREA", f"{MH_INNER_AREA:.5f}")]:
        w(f"{k}  {v}")
    w("\n[RAINGAGES]")
    gages = list(ROOFS) + (["STREET"] if gage_rain else [])
    for g in gages:
        w(f"G_{g}  INTENSITY  0:00:15  1.0  TIMESERIES  TS_{g}")
    street_mean = {mmh: float((rain_cell[mmh] * m["area"]).sum() / m["area"].sum() * 3.6e6) for mmh in rain_cell}
    w("\n[TIMESERIES]")
    for g in gages:
        for t in np.arange(0.0, end + 15, 15.0):
            mmh = next((i for a, b, i in sched if a - 1e-6 <= t < b - 1e-6), None)
            val = 0.0 if mmh is None else (street_mean[mmh] if g == "STREET" else rain_roof[mmh][g])
            w(f"TS_{g}  {_clock(t)}  {val:.4f}")
    w("\n[SUBCATCHMENTS]")
    for name, (x0, x1, y0, y1, slope, mh) in ROOFS.items():
        w(f"{name}  G_{name}  {mh}  {(x1 - x0) * (y1 - y0) / 1e4:.8f}  100  {x1 - x0:.3f}  {slope}  0")
    w("\n[SUBAREAS]")
    for name in ROOFS:
        w(f"{name}  {N_ROOF}  {N_ROOF}  0  0  100  OUTLET")
    w("\n[INFILTRATION]")
    for name in ROOFS:
        w(f"{name}  0  0  0  0  0")
    A = ASSUMPTIONS
    junctions, storage, conn = [], [], []

    def node(name, z, depth, plan_area):
        """A junction, or with storage_nodes a constant-area storage node that books the water standing in it."""
        if storage_nodes and plan_area:
            storage.append(f"{name}  {z}  {depth}  0  FUNCTIONAL  0  0  {plan_area:.5f}")
        else:
            junctions.append(f"{name}  {z}  {depth}  0  0  0")

    for name, (_, _, z, depth) in NODES.items():
        node(name, z, depth, MH_INNER_AREA if name.startswith("MH") else None)
    for name, idx in cells.items():
        if name.startswith("MH"):
            continue
        box = A["grate_box_depth_m"] if name == GRATE[0] else A["inlet_box_depth_m"]
        rim = float(m["cz"][idx].min())
        mh = GRATE[5] if name == GRATE[0] else INLETS[name][4]
        ex, ey = (float(m["cx"][idx].mean()), float(m["cy"][idx].mean()))
        length = max(0.5, math.hypot(ex - NODES[mh][0], ey - NODES[mh][1]))
        node(name, f"{rim - box:.4f}", box, A["grate_area_m2"] if name == GRATE[0] else A["inlet_box_area_m2"])
        conn.append((f"C_{name}", name, mh, length, rim - box - A["connection_pipe_fall"] * length - NODES[mh][2]))
    w("\n[JUNCTIONS]")
    L += junctions
    if storage:
        w("\n[STORAGE]")
        L += storage
    w("\n[OUTFALLS]")
    w(f"{OUTFALL[0]}  {OUTFALL[3]}  FREE  NO")
    w("\n[CONDUITS]")
    for name, a, b, length, _, off_in, off_out in PIPES:
        w(f"{name}  {a}  {b}  {length}  {pipe_n}  {off_in}  {off_out}  0")
    for name, a, b, length, off_out in conn:
        w(f"{name}  {a}  {b}  {length:.3f}  {A['connection_pipe_n']}  0  {off_out:.4f}  0")
    w("\n[XSECTIONS]")
    for name, *_, d, _, _ in PIPES:
        w(f"{name}  CIRCULAR  {d}  0  0  0  1")
    for name, *_ in conn:
        w(f"{name}  CIRCULAR  0.09  0  0  0  1")
    w("\n[REPORT]\nNODES ALL\nLINKS ALL\nSUBCATCHMENTS ALL")
    w("\n[2D_OPTIONS]")
    opts = [("MOMENTUM_EQUATION", momentum), ("MAX_TIMESTEP", 1), ("DRY_DEPTH", dry_depth), ("H_MOVE", h_move),
            ("RAINFALL_MODE", "NEAREST_NEIGHBOUR" if gage_rain else "NONE"), ("EVAPORATION", "NO"), ("REPORT_2D", "NO"),
            ("COUPLING_LAW", law)] + ([("COUPLING_POND_MODE", pond)] if pond else [])
    for k, v in opts:
        w(f"{k}  {v}")
    w("\n[2D_NODE_COUPLING]")
    eps = f" H_EPS={h_eps:.7f}" if h_eps else ""
    for name, idx in cells.items():
        n = len(idx)
        if name.startswith("MH"):
            if not manholes:
                w(f"{name}  NONE")
                continue
            w(f"{name}  MANHOLE  D={MH_DIAMETER} LID_OPEN_FRACTION={min(1.0, lid_fraction / n):.8f} CREST=MESH_BED{eps}")
        else:
            key = "grate" if name == GRATE[0] else "inlet"
            w(f"{name}  GRATE  AREA={A[key + '_area_m2']} PERIMETER={A[key + '_perimeter_m']} "
              f"LID_OPEN_FRACTION={1.0 / n:.8f} CREST=MESH_BED{eps}")
    w("PI_1  NONE\nPI_2  NONE\nOUT  NONE")
    w("\n[2D_VERTICES]\n;; UNITS: SI (m)")
    L += [f"{x:.5f} {y:.5f} {z:.5f}" for x, y, z in zip(m["vx"], m["vy"], m["vz"])]
    w("\n[2D_QUADS]")
    L += [f"{a} {b} {c} {d} {N_STREET}" for a, b, c, d in m["quads"]]
    w("\n[2D_TRIANGLE_NODE_MAP]")
    for name, idx in cells.items():
        if name.startswith("MH") and not manholes:
            continue
        # ORIFICE reads its area from the map row: the element's area (lid fraction applied) shared over its cells
        a_tot = (math.pi * MH_DIAMETER ** 2 / 4 * lid_fraction if name.startswith("MH")
                 else A["grate_area_m2"] if name == GRATE[0] else A["inlet_area_m2"])
        tail = f"  0.65  {a_tot / len(idx):.8f}" if law == "ORIFICE" else ""
        L += [f"{c}  {name}{tail}" for c in idx]
    if TESTS[test][1]:
        w("\n[2D_BOUNDARY_CONDITIONS]")
        L += [f"{c} 2 SPECIFIED_FLOW {-sd_lps / m['sd1_len']:.6f}" for c in m["sd1"]]
        L += [f"{c} 3 SPECIFIED_FLOW {-sd_lps / m['sd2_len']:.6f}" for c in m["sd2"]]
    w("\n[COORDINATES]")
    for name, (x, y, *_ ) in NODES.items():
        w(f"{name} {x} {y}")
    w(f"{OUTFALL[0]} {OUTFALL[1]} {OUTFALL[2]}")
    for name, idx in cells.items():
        if not name.startswith("MH"):
            w(f"{name} {m['cx'][idx].mean():.3f} {m['cy'][idx].mean():.3f}")
    if gage_rain:
        w(f"\n[SYMBOLS]\nG_STREET {STREET_GAGE[0]} {STREET_GAGE[1]}")        # the only located gage, so every cell takes it
    w("\n[POLYGONS]")
    for name, (x0, x1, y0, y1, *_ ) in ROOFS.items():
        for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
            w(f"{name} {x} {y}")
    w("")
    probes = {g: int(np.argmin((m["cx"] - x) ** 2 + (m["cy"] - y) ** 2)) for g, (x, y) in GAUGES.items()}
    forcing = dict(schedule=[] if gage_rain else sched, maps={str(k): v.tolist() for k, v in rain_cell.items()})
    info = dict(test=test, h=h, cells=int(len(m["cx"])), street_area_m2=float(m["area"].sum()),
                street_rain_mmh=street_mean, roof_rain_mmh=rain_roof,
                roof_area_m2={n: (r[1] - r[0]) * (r[3] - r[2]) for n, r in ROOFS.items()},
                element_cells={k: v.tolist() for k, v in cells.items()}, probes=probes,
                cell_area_m2=m["area"].tolist(),
                sd_edge_len_m=[m["sd1_len"], m["sd2_len"]], t0=T0, end=end, schedule=sched,
                min_cell_m=float(np.sqrt(m["area"].min())), links=[p[0] for p in PIPES] + [c[0] for c in conn],
                rim_minus_bed_m={n: float(NODES[n][2] + NODES[n][3] - m["cz"][cells[n]].mean()) for n in cells if n.startswith("MH")})
    return dict(deck="\n".join(L), forcing=forcing, info=info)
