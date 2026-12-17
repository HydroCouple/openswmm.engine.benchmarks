#!/usr/bin/env python3
"""Build flume decks for the Martins et al. (2017) surcharging-manhole tests.

Ten steady tests on the Sheffield rig: surface inflow Q1 = 5.69 l/s, sewer
surcharge Qe = 2.1 to 5.2 l/s through the lidless 0.24 m manhole, heads at six
transducers P0..P5 around it. The decks are original work; the measurements
are in martins-2017-flume-t01/reference/steady_tests.csv (see reduce_reference.py).

What is taken from the paper, and what is not:

  * Floodplain 8.2 m x 4 m, slope 0.001, Manning n 0.011 (the paper's value,
    a literature average for the bed material, not a measurement).
  * Qe is imposed, as in the paper's own models: the manhole is a closed
    junction fed with Qe, so at steady state all of it spills. The exchange
    discharge is therefore NOT a prediction in these decks; only the surface
    depths are.
  * Upstream: Q1 over the 4 m edge, uniform, or the paper's 'skewed' variant
    (2/3 of Q1 over the 2 m on the lateral-inlet side, 1/3 over the rest).
  * Downstream: NORMAL_FLOW at the bed slope (the paper imposes uniform flow).
  * Start: uniform-flow depth for Q1 everywhere, manhole full to its rim.
  * Gauges, relative to the manhole centre: P2 0.210 m upstream, P3 0.210 m
    downstream, P0 and P1 0.195 and 0.395 m to the lateral-inlet side, P4 and
    P5 the same distances to the other side (text and Figure 4).
  * NOT in the paper as a number: where the manhole stands along the flume.
    MANHOLE_X_M is read off the perspective drawing (Figure 1), about 1.5 m
    below the inlet weir, good to perhaps +/- 0.4 m. It is a digitized
    estimate; the suite runs it as a sensitivity.

The mesh is uniform quadrilaterals of side h with a vertex on the manhole
centre; the junction is coupled to that vertex.
"""
from __future__ import annotations

import csv
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
COLLECTION = HERE.parent
G = 9.81
LENGTH_M, WIDTH_M, SLOPE = 8.2, 4.0, 0.001
MANNING_N = 0.011
Z_CREST_M, MANHOLE_D_M = 0.478, 0.24
MANHOLE_X_M = 1.5          # digitized from Figure 1, +/- 0.4 m
GAUGES = {"P0": (0.0, 0.195), "P1": (0.0, 0.395), "P2": (-0.210, 0.0),
          "P3": (0.210, 0.0), "P4": (0.0, -0.195), "P5": (0.0, -0.395)}  # (dx downstream, dy to inlet side)


def read_tests(path: Path = COLLECTION / "martins-2017-flume-t01/reference/steady_tests.csv") -> list[dict]:
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def uniform_depth(q1: float, n: float = MANNING_N) -> float:
    """Wide-channel Manning depth for the unit discharge q1 / width."""
    return (q1 / WIDTH_M * n / math.sqrt(SLOPE)) ** 0.6


def fmt(x: float) -> str:
    return f"{x:.10g}"


def deck(q1: float, qe: float, h: float = 0.1, *, n: float = MANNING_N, xm: float = MANHOLE_X_M,
         skewed: bool = False, law: str = "WEIR_ORIFICE", routing_step: float = 0.5,
         momentum: str = "FULL_SWE", order: int = 1, duration_s: int = 300,
         title: str = "") -> tuple[str, dict]:
    """The deck text and its probes {gauge: [[cell, weight], ...]} (bilinear in cell centres).

    q1, qe in m3/s; h, xm in m.
    """
    nx, ny = round(LENGTH_M / h), round(WIDTH_M / h)
    im, jm = round(xm / h), round(0.5 * WIDTH_M / h)
    if abs(nx * h - LENGTH_M) > 1e-9 or abs(im * h - xm) > 1e-9 or abs(2 * jm * h - WIDTH_M) > 1e-9:
        raise ValueError("h must divide the flume and put a vertex on the manhole centre")
    ym = jm * h
    h0 = uniform_depth(q1, n)
    vid = lambda i, j: j * (nx + 1) + i  # noqa: E731
    area = math.pi * MANHOLE_D_M ** 2 / 4
    hh, mm, ss = duration_s // 3600, duration_s // 60 % 60, duration_s % 60
    lines = ["[TITLE]", title or f"Martins et al. (2017) flume, Q1 {q1*1000:.3f} l/s, Qe {qe*1000:.3f} l/s, h {h:g} m", "",
             "[OPTIONS]", "FLOW_UNITS  CMS", "FLOW_ROUTING  DYNWAVE",
             "START_DATE  01/01/2026", "START_TIME  00:00:00", "END_DATE  01/01/2026",
             f"END_TIME  {hh:02d}:{mm:02d}:{ss:02d}", "REPORT_STEP  00:00:10", f"ROUTING_STEP  {fmt(routing_step)}",
             "HEAD_TOLERANCE  0.00001", f"MIN_SURFAREA  {fmt(area)}", "",
             "[REPORT]", "NODES ALL", "LINKS ALL", "",
             "[JUNCTIONS]", ";;Name  Elev  MaxDepth  InitDepth  SurDepth  Aponded",
             f"MH  0  {fmt(Z_CREST_M)}  {fmt(Z_CREST_M)}  0  0", "",
             "[OUTFALLS]", "OUT  0  FREE  NO", "",
             # The network needs an outfall; the pump to it is off for the whole run,
             # so the manhole's only way out is the surface.
             "[PUMPS]", ";;Name  From  To  Curve  Status", "PX  MH  OUT  PC  OFF", "",
             "[CURVES]", "PC  PUMP3  0  0", "PC  1  0.001", "",
             "[INFLOWS]", f"MH  FLOW  \"\"  FLOW  1.0  1.0  {fmt(qe)}", "",
             "[2D_OPTIONS]", f"MOMENTUM_EQUATION  {momentum}", f"RECONSTRUCTION_ORDER  {order}",
             "MAX_TIMESTEP  1", "DRY_DEPTH  0.0002", "REPORT_2D  NO",
             f"COUPLING_LAW  {law}", "COUPLING_HEAD  STENCIL_WET_MEAN", "COUPLING_POND_MODE  CHAMBER", "",
             "[2D_NODE_COUPLING]", ";;Node  Type  KEY=VALUE",
             f"MH  MANHOLE  D={fmt(MANHOLE_D_M)} COEFFS=RUBINATO2017 H_EPS=0.0033333", "",
             "[2D_VERTICES]", f";;X  Y  Z  (x from the inlet weir; bed = crest at the manhole, slope {fmt(SLOPE)})"]
    lines += [f"{fmt(i*h)} {fmt(j*h)} {fmt(Z_CREST_M + SLOPE*(xm - i*h))}"
              for j in range(ny + 1) for i in range(nx + 1)]
    lines += ["", "[2D_QUADS]", ";;V1  V2  V3  V4  MANNINGS_N  INIT_DEPTH"]
    bc = []
    for j in range(ny):
        for i in range(nx):
            lines.append(f"{vid(i, j)} {vid(i+1, j)} {vid(i+1, j+1)} {vid(i, j+1)} {fmt(n)} {fmt(h0)}")
            cell = j * nx + i
            # edge 0 joins V2-V3 (x = i+1), edge 2 joins V4-V1 (x = i)
            if i == 0:
                share = 1.0 if not skewed else (4 / 3 if (j + 0.5) * h > ym else 2 / 3)
                bc.append(f"{cell} 2 SPECIFIED_FLOW {fmt(-q1 / WIDTH_M * share)}")
            if i == nx - 1:
                bc.append(f"{cell} 0 NORMAL_FLOW {fmt(SLOPE)}")
    lines += ["", "[2D_BOUNDARY_CONDITIONS]", ";;CELL  EDGE  TYPE  PARAM_1"] + bc
    lines += ["", "[2D_VERTEX_NODE_MAP]", ";;VERTEX  NODE", f"{vid(im, jm)}  MH", "",
              "[COORDINATES]", f"MH {fmt(xm)} {fmt(ym)}", f"OUT {fmt(xm)} {fmt(ym - 1)}", ""]

    probes = {}
    for name, (dx, dy) in GAUGES.items():
        x, y = xm + dx, ym + dy
        fi, fj = x / h - 0.5, y / h - 0.5                  # position in cell-centre index space
        i0, j0 = math.floor(fi), math.floor(fj)
        tx, ty = fi - i0, fj - j0
        probes[name] = [[(j0 + b) * nx + (i0 + a), (tx if a else 1 - tx) * (ty if b else 1 - ty)]
                        for a in (0, 1) for b in (0, 1)]
    return "\n".join(lines), probes
