#!/usr/bin/env python3
"""Engine input decks for the reactions suite, written from the case registry.

Every function returns ``{file name: text}`` for one engine run: an ``.inp``
and the component files it names (``.rxn`` reactions, ``.age`` water-age
sources, ``.ard`` Eulerian transport options). The text depends only on the
arguments and on the parameters in ``cases.py``, so the same call always
gives the same bytes.

Units: ``FLOW_UNITS CMS`` (metres, m3/s). Rates are per second
(``RATE_UNITS SEC``). Water-age sources are in hours, as the engine reads
them.

Two models carry the four cases:

``channel``   a rectangular open channel in steady uniform flow under
              ``FLOW_ROUTING DYNWAVE``: the bed slope is the friction slope
              of Manning's equation at the case's velocity, every junction
              starts at the uniform depth, every conduit at the uniform
              flow, and the outfall holds the uniform depth. It is split
              into N equal conduits.
``pool``      a storage node and a level conduit against a fixed outfall
              stage: no flow, so transport does nothing (reversible case);
              or a storage node of constant volume fed by a constant inflow
              and drained at the same rate by an outlet link (age in a tank).
"""
from __future__ import annotations

from . import cases as C

SOLVERS = C.SOLVERS
INTEGRATORS = C.INTEGRATORS

REACTIONS_ID = "org.hydrocouple.openswmm.reactions"
AGE_ID = "org.hydrocouple.openswmm.waterage"
ARD_ID = "org.hydrocouple.openswmm.transport.ard"

# ── the uniform channel ─────────────────────────────────────────────────────
CHANNEL_WIDTH_M = 2.0
CHANNEL_DEPTH_M = 1.0
CHANNEL_MANNING_N = 0.013
#: Routing step of the channel decks. The cases state none; 5 s keeps the
#: dynamic-wave Courant number below one for the 50 m conduits of the
#: 20-conduit variants (celerity 3.1 m/s plus 0.5 m/s of flow).
CHANNEL_ROUTING_STEP_S = 5.0
#: Cells per conduit of the Eulerian engine when no TARGET_DX is given
#: ([OPTIONS] FV_MIN_CELLS default).
ARD_DEFAULT_CELLS = 4

# ── chain-plug-flow ─────────────────────────────────────────────────────────
#: 18 residence times of the one-tank model, whose slowest transient decays
#: as exp(-t / tau): exp(-18) = 1.5e-8.
CHAIN_END_S = 36000.0
CHAIN_REPORT_S = 100.0

# ── reversible-equilibrium-stiff ────────────────────────────────────────────
REVERSIBLE_STEPS = max(C.RV_STEPS)
POOL_AREA_M2 = 100.0
POOL_DEPTH_M = 1.5

# ── water-age-tank ──────────────────────────────────────────────────────────
TANK_VOLUME_M3 = 720.0
TANK_FLOW_CMS = TANK_VOLUME_M3 / (C.AT_TAU_H * C.HOUR)
#: "One routing step of up to a minute" is what the case's tolerance allows.
TANK_ROUTING_STEP_S = 60.0
TANK_REPORT_S = 1800.0
TANK_END_S = 12.0 * C.HOUR

# ── water-age-conduit ───────────────────────────────────────────────────────
AGE_CONDUIT_REPORT_S = 250.0
AGE_CONDUIT_END_S = max(C.AC_TIMES)


def _clock(seconds: float) -> str:
    s = int(round(seconds))
    assert abs(s - seconds) < 1e-9, seconds
    return f"{s // 3600:02d}:{s % 3600 // 60:02d}:{s % 60:02d}"


def _num(x: float) -> str:
    return f"{x:.12g}"


def channel_geometry(length: float, velocity: float) -> dict:
    """Slope, flow and section of the uniform channel for a length and velocity."""
    area = CHANNEL_WIDTH_M * CHANNEL_DEPTH_M
    radius = area / (CHANNEL_WIDTH_M + 2.0 * CHANNEL_DEPTH_M)
    slope = (velocity * CHANNEL_MANNING_N / radius ** (2.0 / 3.0)) ** 2
    return {"length_m": length, "velocity_m_per_s": velocity, "area_m2": area,
            "flow_cms": velocity * area, "slope": slope,
            "depth_m": CHANNEL_DEPTH_M, "width_m": CHANNEL_WIDTH_M}


def _options(solver: str, end_s: float, routing_step_s: float, report_s: float,
             extra: tuple = ()) -> list[str]:
    assert solver in SOLVERS, solver
    return ["[OPTIONS]", "FLOW_UNITS CMS", "FLOW_ROUTING DYNWAVE",
            f"QUALITY_SOLVER {solver}", *extra, "VARIABLE_STEP 0",
            "START_DATE 01/01/2026", "START_TIME 00:00:00",
            "END_DATE 01/01/2026", f"END_TIME {_clock(end_s)}",
            f"ROUTING_STEP {_num(routing_step_s)}",
            f"REPORT_STEP {_clock(report_s)}", ""]


_REPORT = ["[REPORT]", "INPUT NO", "CONTINUITY YES", "NODES ALL", "LINKS ALL", ""]


def channel_nodes(n: int) -> list[str]:
    """Node names from the inlet (N0) to the outfall (N<n>)."""
    return [f"N{i}" for i in range(n + 1)]


def _channel_inp(title: str, n: int, solver: str, length: float, velocity: float,
                 end_s: float, report_s: float, routing_step_s: float,
                 options: tuple = (), inflows: tuple = (), components: tuple = ()) -> str:
    g = channel_geometry(length, velocity)
    dx = length / n
    bed = [g["slope"] * (length - i * dx) for i in range(n + 1)]
    L = ["[TITLE]", title, "",
         *_options(solver, end_s, routing_step_s, report_s, options),
         "[JUNCTIONS]", ";;Name Elev MaxDepth InitDepth SurDepth Aponded"]
    L += [f"N{i} {_num(bed[i])} 3 {_num(g['depth_m'])} 0 0" for i in range(n)]
    L += ["", "[OUTFALLS]", ";;Name Elev Type Stage Gated",
          f"N{n} {_num(bed[n])} FIXED {_num(bed[n] + g['depth_m'])} NO", "",
          "[CONDUITS]", ";;Name From To Length Roughness InOffset OutOffset InitFlow"]
    L += [f"C{i + 1} N{i} N{i + 1} {_num(dx)} {_num(CHANNEL_MANNING_N)} 0 0 "
          f"{_num(g['flow_cms'])}" for i in range(n)]
    L += ["", "[XSECTIONS]", ";;Link Shape Geom1 Geom2 Geom3 Geom4"]
    L += [f"C{i + 1} RECT_OPEN 3 {_num(g['width_m'])} 0 0" for i in range(n)]
    L += ["", "[INFLOWS]", ";;Node Constituent TimeSeries Type Mfactor Sfactor Baseline",
          f'N0 FLOW "" FLOW 1.0 1.0 {_num(g["flow_cms"])}', *inflows, ""]
    if components:
        L += ["[PROCESS_COMPONENTS]", *components, ""]
    return "\n".join(L + _REPORT)


def _ard_file(target_dx_m: float | None, extra: tuple = ()) -> str:
    L = ["[TRANSPORT_OPTIONS]", "DISPERSION OFF"]
    if target_dx_m:
        L.append(f"TARGET_DX {_num(target_dx_m)}")
    return "\n".join([*L, *extra]) + "\n"


def chain_deck(k1_tau: float, k2_tau: float, solver: str, n_conduits: int = 1,
               target_dx_m: float | None = None,
               routing_step_s: float = CHANNEL_ROUTING_STEP_S,
               options: tuple = (), ard_options: tuple = ()) -> dict:
    """chain-plug-flow: A -> B -> C in the uniform channel, inlet A = 1."""
    k1, k2 = k1_tau / C.CH_TAU, k2_tau / C.CH_TAU
    components = [f'{REACTIONS_ID} config="chain.rxn"']
    files = {}
    if solver == "EULERIAN_ARD":
        components.append(f'{ARD_ID} config="chain.ard"')
        files["chain.ard"] = _ard_file(target_dx_m, ard_options)
    else:
        assert target_dx_m is None and not ard_options, "the .ard file belongs to EULERIAN_ARD"
    files["chain.inp"] = _channel_inp(
        f"chain-plug-flow: k1 tau = {_num(k1_tau)}, k2 tau = {_num(k2_tau)}, "
        f"{n_conduits} conduit(s), {solver}",
        n_conduits, solver, C.CH_L, C.CH_U, CHAIN_END_S, CHAIN_REPORT_S,
        routing_step_s, options=options,
        inflows=('N0 A "" CONCEN 1.0 1.0 1.0',), components=tuple(components))
    files["chain.rxn"] = "\n".join([
        "[REACTION_OPTIONS]", "SOLVER RK5", "COUPLING FULL", "RATE_UNITS SEC", "",
        "[REACTION_SPECIES]", "BULK A MG", "BULK B MG", "BULK C MG", "",
        "[REACTION_COEFFICIENTS]", f"PARAMETER k1 {k1:.17g}", f"PARAMETER k2 {k2:.17g}", "",
        "[REACTION_PIPES]", "RATE A -k1*A", "RATE B k1*A - k2*B", "RATE C k2*B", ""])
    return files


def reversible_deck(rate_times_step: float, integrator: str, solver: str,
                    form: str = "rate") -> dict:
    """reversible-equilibrium-stiff: A <-> B in still water (tank and pipe)."""
    assert form in ("rate", "equil"), form
    rate = rate_times_step / C.RV_DT
    kf, kr = rate * C.RV_K / (1.0 + C.RV_K), rate / (1.0 + C.RV_K)
    inp = ["[TITLE]",
           f"reversible-equilibrium-stiff: rate x step = {_num(rate_times_step)}, "
           f"{integrator if form == 'rate' else 'EQUIL form'}, {solver}", "",
           *_options(solver, REVERSIBLE_STEPS * C.RV_DT, C.RV_DT, C.RV_DT),
           "[STORAGE]", ";;Name Elev MaxDepth InitDepth Shape Coeff Expon Const Ponded Fevap",
           f"Tank 0 3 {_num(POOL_DEPTH_M)} FUNCTIONAL 0 0 {_num(POOL_AREA_M2)} 0 0", "",
           "[OUTFALLS]", f"Outlet 0 FIXED {_num(POOL_DEPTH_M)} NO", "",
           "[CONDUITS]", "Pipe Tank Outlet 100 0.013 0 0 0", "",
           "[XSECTIONS]", "Pipe CIRCULAR 1 0 0 0", "",
           "[PROCESS_COMPONENTS]", f'{REACTIONS_ID} config="reversible.rxn"', "",
           *_REPORT]
    head = ["[REACTION_OPTIONS]", f"SOLVER {integrator}", "COUPLING FULL", "RATE_UNITS SEC", ""]
    coeff = ["[REACTION_COEFFICIENTS]", f"PARAMETER kf {kf:.17g}", f"PARAMETER kr {kr:.17g}", ""]
    if form == "rate":
        laws = ["RATE A -kf*A + kr*B", "RATE B kf*A - kr*B", ""]
        rxn = head + ["[REACTION_SPECIES]", "BULK A MG", "BULK B MG", ""] + coeff
        seed = [f"GLOBAL A {_num(C.RV_A0)}", f"GLOBAL B {_num(C.RV_B0)}", ""]
    else:
        laws = ["EQUIL A kf*A - kr*(TOT - A)", "FORMULA B TOT - A", ""]
        rxn = head + ["[REACTION_SPECIES]", "BULK A MG", "BULK B MG", "BULK TOT MG", ""] + coeff
        seed = [f"GLOBAL A {_num(C.RV_A0)}", f"GLOBAL B {_num(C.RV_B0)}",
                f"GLOBAL TOT {_num(C.RV_A0 + C.RV_B0)}", ""]
    rxn += ["[REACTION_PIPES]", *laws, "[REACTION_TANKS]", *laws, "[REACTION_QUALITY]", *seed]
    return {"reversible.inp": "\n".join(inp), "reversible.rxn": "\n".join(rxn)}


def _age_file(inflow_age_h: float, initial_age_h: float) -> str:
    return "\n".join(["[WATER_AGE_SOURCES]", ";;Source Scope Hours",
                      f"EXTERNAL_INFLOW GLOBAL {_num(inflow_age_h)}",
                      f"INITIAL_STATE GLOBAL {_num(initial_age_h)}", ""])


def age_tank_deck(inflow_age_h: float, initial_age_h: float, solver: str,
                  routing_step_s: float = TANK_ROUTING_STEP_S,
                  end_s: float = TANK_END_S) -> dict:
    """water-age-tank: a storage node of constant volume, V / Q = 2 h."""
    inp = ["[TITLE]",
           f"water-age-tank: inflow age {_num(inflow_age_h)} h, initial age "
           f"{_num(initial_age_h)} h, {solver}", "",
           *_options(solver, end_s, routing_step_s, TANK_REPORT_S, ("WATER_AGE ON",)),
           "[STORAGE]", ";;Name Elev MaxDepth InitDepth Shape Coeff Expon Const Ponded Fevap",
           f"Tank 0 3 1 FUNCTIONAL 0 0 {_num(TANK_VOLUME_M3)} 0 0", "",
           "[OUTFALLS]", "Out 0 FREE NO", "",
           "[OUTLETS]", ";;Name From To Offset Type Coeff Expon Gated",
           f"Drain Tank Out 0 FUNCTIONAL/DEPTH {_num(TANK_FLOW_CMS)} 0 NO", "",
           "[INFLOWS]", f'Tank FLOW "" FLOW 1.0 1.0 {_num(TANK_FLOW_CMS)}', "",
           "[PROCESS_COMPONENTS]", f'{AGE_ID} config="tank.age"', "", *_REPORT]
    return {"tank.inp": "\n".join(inp), "tank.age": _age_file(inflow_age_h, initial_age_h)}


def age_conduit_deck(inflow_age_h: float, solver: str, n_conduits: int = 4,
                     target_dx_m: float | None = None,
                     routing_step_s: float = CHANNEL_ROUTING_STEP_S,
                     options: tuple = (), ard_options: tuple = ()) -> dict:
    """water-age-conduit: age along the uniform channel, initial age zero."""
    components = [f'{AGE_ID} config="conduit.age"']
    files = {"conduit.age": _age_file(inflow_age_h, 0.0)}
    if solver == "EULERIAN_ARD":
        components.append(f'{ARD_ID} config="conduit.ard"')
        files["conduit.ard"] = _ard_file(target_dx_m, ard_options)
    else:
        assert target_dx_m is None and not ard_options, "the .ard file belongs to EULERIAN_ARD"
    files["conduit.inp"] = _channel_inp(
        f"water-age-conduit: inflow age {_num(inflow_age_h)} h, {n_conduits} conduits, {solver}",
        n_conduits, solver, C.AC_L, C.AC_U, AGE_CONDUIT_END_S, AGE_CONDUIT_REPORT_S,
        routing_step_s, options=("WATER_AGE ON", *options), components=tuple(components))
    return files


def write(folder, files: dict) -> None:
    """Write one deck's files into ``folder`` (created if absent)."""
    from pathlib import Path
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    for name, text in files.items():
        with open(folder / name, "w", newline="\n", encoding="utf-8") as fh:
            fh.write(text)
