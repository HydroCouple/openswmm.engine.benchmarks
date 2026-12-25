#!/usr/bin/env python3
"""Resolution study behind ENGINE_RUN_REPORT.md: how the measured error moves
with routing step, conduit count, cell size, parcel cap and scalar scheme.

These runs explain the suite's cells; they are not cells and carry no gate.
Each row is graded by the same graders and against the same reference
columns as the cell it explains, with one input changed.

    OPENSWMM_EXE=<engine> python -m suites.analytical.reactions.suite --study

writes ``results/analytical_reactions/study.json`` and ``study.md``.
"""
from __future__ import annotations

import json
from pathlib import Path

from . import engine_runs as E


def _find(case: str, label: str) -> dict:
    return next(v for v in E.CASE_VARIANTS[case] if v["label"] == label)


def _with(case: str, label: str, tag: str, **changes) -> tuple[str, dict]:
    v = dict(_find(case, label))
    v.update(changes)
    v["label"] = f"{label} [{tag}]"
    return case, v


#: (study title, what is varied, [(case, variant), ...])
STUDIES = [
    ("chain-plug-flow, LEGACY, 20 conduits: routing step",
     "the split step (mix, then react) leaves one routing step of extra reaction "
     "per conduit, so the error is first order in the step",
     [_with("chain-plug-flow", "LEGACY/20-conduits", f"step {s:g} s", routing_step_s=s)
      for s in (1.0, 2.5, 5.0, 10.0)]),
    ("chain-plug-flow, LEGACY, one conduit: routing step",
     "the same split step against the conduit's 2000 s residence time",
     [_with("chain-plug-flow", "LEGACY", f"step {s:g} s", routing_step_s=s)
      for s in (1.0, 5.0, 30.0)]),
    ("chain-plug-flow, EULERIAN_ARD: cell size",
     "numerical diffusion of the mesh; 4 cells is the default for one conduit",
     [_with("chain-plug-flow", "EULERIAN_ARD", "4 cells (default)"),
      _with("chain-plug-flow", "EULERIAN_ARD", "TARGET_DX 100 m", target_dx_m=100.0),
      _with("chain-plug-flow", "EULERIAN_ARD", "TARGET_DX 50 m", target_dx_m=50.0),
      _with("chain-plug-flow", "EULERIAN_ARD", "TARGET_DX 25 m", target_dx_m=25.0),
      _with("chain-plug-flow", "EULERIAN_ARD", "TARGET_DX 10 m", target_dx_m=10.0)]),
    ("chain-plug-flow, EULERIAN_ARD at TARGET_DX 50 m: scalar scheme",
     "the steady outlet's range and the A + B + C error under each scheme",
     [_with("chain-plug-flow", "EULERIAN_ARD", "MUSCL MINMOD (default)", target_dx_m=50.0),
      _with("chain-plug-flow", "EULERIAN_ARD", "MUSCL VANLEER", target_dx_m=50.0,
            ard_options=("LIMITER VANLEER",)),
      _with("chain-plug-flow", "EULERIAN_ARD", "MUSCL SUPERBEE", target_dx_m=50.0,
            ard_options=("LIMITER SUPERBEE",)),
      _with("chain-plug-flow", "EULERIAN_ARD", "QUICKEST_ULTIMATE", target_dx_m=50.0,
            ard_options=("SCALAR_SCHEME QUICKEST_ULTIMATE",)),
      _with("chain-plug-flow", "EULERIAN_ARD", "UPWIND", target_dx_m=50.0,
            ard_options=("SCALAR_SCHEME UPWIND",))]),
    ("chain-plug-flow, LAGRANGIAN: parcels needed against the cap",
     "a 2000 s travel time needs travel time / routing step parcels; the cap is "
     "MAX_SEGMENTS_PER_LINK (default 100)",
     [_with("chain-plug-flow", "LAGRANGIAN", "step 5 s, cap 100: 400 needed"),
      _with("chain-plug-flow", "LAGRANGIAN", "step 5 s, cap 300: 400 needed",
            options=("MAX_SEGMENTS_PER_LINK 300",)),
      _with("chain-plug-flow", "LAGRANGIAN", "step 5 s, cap 500: 400 needed",
            options=("MAX_SEGMENTS_PER_LINK 500",)),
      _with("chain-plug-flow", "LAGRANGIAN", "step 20 s, cap 100: 100 needed",
            routing_step_s=20.0),
      _with("chain-plug-flow", "LAGRANGIAN", "step 30 s, cap 100: 67 needed",
            routing_step_s=30.0)]),
    ("water-age-conduit, LEGACY, 20 conduits: routing step",
     "each junction passes on its upstream conduit's age plus one routing step, "
     "so the outlet reads high by conduits x step",
     [_with("water-age-conduit", "LEGACY/20-conduits/fresh-inflow", f"step {s:g} s",
            routing_step_s=s) for s in (1.0, 2.5, 5.0)]),
    ("water-age-conduit, LEGACY, 4 conduits: routing step",
     "the same, four junctions",
     [_with("water-age-conduit", "LEGACY/fresh-inflow", f"step {s:g} s", routing_step_s=s)
      for s in (1.0, 5.0, 30.0)]),
    ("water-age-conduit, EULERIAN_ARD, inflow age 1 h: cell size",
     "the 1 h jump behind the initial water is smeared over more than the two "
     "cells the metric leaves ungraded",
     [_with("water-age-conduit", "EULERIAN_ARD/aged-inflow", "4 cells per conduit (62.5 m)"),
      _with("water-age-conduit", "EULERIAN_ARD/aged-inflow", "TARGET_DX 25 m", target_dx_m=25.0),
      _with("water-age-conduit", "EULERIAN_ARD/aged-inflow", "TARGET_DX 12.5 m",
            target_dx_m=12.5),
      _with("water-age-conduit", "EULERIAN_ARD/aged-inflow", "TARGET_DX 5 m", target_dx_m=5.0)]),
    ("water-age-tank, LEGACY, standing water: routing step",
     "the mixing update is first order in the step",
     [_with("water-age-tank", "LEGACY/standing-water", f"step {s:g} s", routing_step_s=s)
      for s in (5.0, 30.0, 60.0)]),
]

_KEEP = ("verdict", "max_abs_error", "tolerance", "max_mass_sum_error", "max_outlet_range",
         "steady_error", "points_graded", "points_near_front_not_graded",
         "max_error_near_front", "routing_step_s", "note")


def run(exe: Path, results_dir: Path) -> list[dict]:
    out = []
    for title, what, entries in STUDIES:
        rows = []
        for case, v in entries:
            cell = E.run_cell(exe, Path(results_dir) / "study", case, v)
            rows.append({"variant": v["label"], "case": case,
                         **{k: cell[k] for k in _KEEP if k in cell}})
        out.append({"study": title, "varied": what, "rows": rows})
    return out


def _g(x) -> str:
    return "" if x is None else f"{x:.3g}" if isinstance(x, float) else str(x)


def markdown(study: list[dict]) -> str:
    L = ["# Resolution study, analytical/reactions", ""]
    for s in study:
        cols = [k for k in _KEEP if any(k in r for r in s["rows"]) and k != "routing_step_s"]
        L += [f"## {s['study']}", "", s["varied"][0].upper() + s["varied"][1:] + ".", "",
              "| variant | " + " | ".join(cols) + " |", "|---|" + "---|" * len(cols)]
        L += [f"| {r['variant']} | " + " | ".join(_g(r.get(k)) for k in cols) + " |"
              for r in s["rows"]]
        L.append("")
    return "\n".join(L)


def write(exe: Path, results_dir: Path) -> list[Path]:
    results_dir = Path(results_dir)
    results_dir.mkdir(parents=True, exist_ok=True)
    study = run(exe, results_dir)
    paths = [results_dir / "study.json", results_dir / "study.md"]
    paths[0].write_text(json.dumps(study, indent=2, default=str), encoding="utf-8")
    paths[1].write_text(markdown(study), encoding="utf-8")
    return paths

