"""Sheffield surcharging-manhole rig: measured steady tests beyond Rubinato Table 2.

Extends the coupling suite with three sets of steady runs, all scored against
measurements by sheffield_report.py (this module only runs and records):

  martins    Martins et al. (2017): surface depths at six gauges around the
             surcharging manhole, ten tests, three meshes, plus sensitivities.
  rubinato   Rubinato et al. (2017) Table 2: all 36 rows under the corpus
             decks' current rules, plus a law x mesh x routing-step matrix on
             one pre-declared row per scenario.
  unsteady   Rubinato et al. (2017) tests T1 to T9 replayed from the measured sewer
             inflow and sewer head (Zenodo 1434156); the exchange is predicted.
  coudlabs   Co-UDlabs UOS_001 (Zenodo 10683906): the no-grate tests, an
             independent set of (pipe head, exchange) pairs on the same rig.

Runs go one at a time. Each writes its deck, report, probe series and a JSON
summary under --output-dir/<stage>/<run>/, and a row in runs.csv (wall time,
threads, CPU, engine commit, counters). A run whose JSON exists is skipped, so
an interrupted matrix resumes. No tolerance is applied here and nothing is
tuned: every parameter is either the source's or is listed as a sensitivity.

usage:
  python suites/coupling/sheffield.py --stage pilot|martins|martins-sens|
      rubinato|rubinato-sens|rubinato-unsteady|coudlabs|posthoc-dt01|amend4|trace-equalize|field-step|all [--output-dir DIR] [--threads 3]
      [--wait-for-idle] [--max-load L]
"""
from __future__ import annotations

import argparse
import csv
import importlib.util
import json
import math
import os
import platform
import subprocess
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))
from harness import engines

HERE = Path(__file__).resolve().parent
RESULTS = REPO_ROOT / "results" / "coupling" / "y2_sheffield"
RUBINATO = REPO_ROOT / "corpus/rubinato-2017"
MARTINS = REPO_ROOT / "corpus/martins-2017"
COUDLABS = REPO_ROOT / "corpus/coudlabs-uos-001"

# One row per scenario for the sensitivity matrix, fixed before any run: the
# middle row of each scenario's block in Table 2 (1-based within the scenario).
RUBINATO_SENS_ROWS = {"S1": 8, "S2": 3, "S3": 4, "S4": 4}
MARTINS_SENS_TESTS = (1, 5, 10)          # lowest, middle and highest surcharge
PIPE_RADIUS_M = 0.0375


def load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def triangle_probe(deck: str, x: float, y: float) -> list:
    """The cell whose centroid is nearest (x, y) in an all-triangle deck, weight 1."""
    section, verts, best = None, [], (math.inf, None)
    cell = 0
    for line in deck.splitlines():
        if line.startswith("["):
            section = line.strip()
            continue
        if not line or line.startswith(";"):
            continue
        t = line.split()
        if section == "[2D_VERTICES]":
            verts.append((float(t[0]), float(t[1])))
        elif section == "[2D_TRIANGLES]":
            cx = sum(verts[int(v)][0] for v in t[:3]) / 3
            cy = sum(verts[int(v)][1] for v in t[:3]) / 3
            d = math.hypot(cx - x, cy - y)
            if d < best[0]:
                best = (d, cell)
            cell += 1
    return [[best[1], 1.0]]


def martins_runs(stage: str) -> list[dict]:
    m = load(MARTINS / "_tools/make_decks.py", "martins_decks")
    tests = m.read_tests()
    runs = []

    def add(test, h, tag="base", field=False, **kw):
        t = tests[test - 1]
        deck, probes = m.deck(float(t["q1_lps"]) / 1000, float(t["qe_lps"]) / 1000, h, **kw)
        runs.append(dict(name=f"martins-t{test:02d}-h{round(h*1000):04d}-{tag}", deck=deck, probes=probes,
                         field=field, meta=dict(set="martins", test=test, h_m=h, variant=tag, **kw)))

    if stage == "pilot":
        add(5, 0.1, field=True)
    if stage == "martins":
        for test in range(1, 11):
            for h in (0.1, 0.05, 0.025):
                add(test, h, field=True)
    if stage == "martins-sens":
        for test in MARTINS_SENS_TESTS:
            h = 0.05
            add(test, h, "skewed", skewed=True)
            add(test, h, "local-inertial", momentum="LOCAL_INERTIAL")
            add(test, h, "order2", order=2)
            add(test, h, "n0009", n=0.009)
            for xm in (1.0, 2.0, 4.1):
                add(test, h, f"xm{round(xm*10):02d}", xm=xm)
            add(test, h, "law-orifice", law="ORIFICE")
            add(test, h, "dt0100", routing_step=0.1)
            add(test, h, "dt0050", routing_step=0.05)
            add(test, h, "t600", duration_s=600)
    if stage == "amend4":                # scoring_rules.md change 4a: measured roughness as the baseline
        for test in range(1, 11):
            for h in (0.1, 0.05, 0.025):
                add(test, h, "n0009", n=0.009)
    return runs


def rubinato_case_runs(cases: list[tuple[str, dict]], variants: list[dict], set_name: str) -> list[dict]:
    r = load(RUBINATO / "_tools/make_decks.py", "rubinato_decks")
    ref = RUBINATO / "rubinato-2017-flume-steady-s1/reference"
    rig0 = r.read_rig(ref / "rig_geometry.yaml")
    runs = []
    for case_id, case in cases:
        for v in variants:
            rig = dict(rig0, mesh_size_boundary_m=v["h"])
            deck = r.steady_deck(case, rig, law=v["law"])
            if v["dt"] != 0.5:
                deck = deck.replace("ROUTING_STEP  0.5", f"ROUTING_STEP  {v['dt']:g}")
            if v.get("no_equalize"):     # trace run: the head-equalization cap switched off
                deck = deck.replace("COUPLING_LAW  WEIR_ORIFICE", "COUPLING_LAW  WEIR_ORIFICE\nCOUPLING_EQUALIZE  NO")
                assert "COUPLING_EQUALIZE  NO" in deck
            if v.get("map_area"):
                # ORIFICE reads its area from the map row (default 1.0 m2): give it the opening
                head, tail = deck.rsplit("[2D_VERTEX_NODE_MAP]", 1)
                lines = tail.split("\n")
                lines[2] = lines[2].rstrip() + f"  0.65  {r.fmt(math.pi*rig['manhole_diameter_m']**2/4)}"
                deck = head + "[2D_VERTEX_NODE_MAP]" + "\n".join(lines)
            xm, ym = 0.5 * rig["flume_length_m"], 0.5 * rig["flume_width_m"]
            probes = {"surface": triangle_probe(deck, xm - rig["p_surface_offset_m"], ym)}
            runs.append(dict(name=f"{case_id}-{v['tag']}", deck=deck, probes=probes, field=False,
                             meta=dict(set=set_name, case=case_id, scenario=case["scenario"],
                                       h_m=v["h"], law=v["law"], routing_step=v["dt"],
                                       map_area=bool(v.get("map_area")), variant=v["tag"],
                                       no_equalize=bool(v.get("no_equalize")),
                                       q1_lps=1000 * case["q1"], q3_lps=1000 * case["q3"],
                                       h_p_m=case["h_p"], **case.get("extra", {}))))
    return runs


def variant(h=0.2, law="WEIR_ORIFICE", dt=0.5, map_area=False) -> dict:
    tag = (f"h{round(h*1000):04d}-" + ("wo" if law == "WEIR_ORIFICE" else "or" + ("a" if map_area else ""))
           + f"-dt{round(dt*1000):04d}")
    return dict(h=h, law=law, dt=dt, map_area=map_area, tag=tag)


def rubinato_runs(stage: str, dt: float = 0.5) -> list[dict]:
    r = load(RUBINATO / "_tools/make_decks.py", "rubinato_decks")
    ref = RUBINATO / "rubinato-2017-flume-steady-s1/reference"
    rig = r.read_rig(ref / "rig_geometry.yaml")
    rows, counts, cases = r.read_table2(ref / "table2_steady_exchange.csv"), {}, []
    for row in rows:
        counts[row["scenario"]] = counts.get(row["scenario"], 0) + 1
        cases.append((f"rubinato-{row['scenario']}_{counts[row['scenario']]:02d}", r.case_from_row(row, rig)))
    if stage == "rubinato":
        return rubinato_case_runs(cases, [variant(0.2, "WEIR_ORIFICE", dt)], "rubinato")
    chosen = [c for c in cases if int(c[0].split("_")[1]) == RUBINATO_SENS_ROWS[c[1]["scenario"]]]
    variants = [variant(h, law, 0.5, a) for h in (0.2, 0.1, 0.05, 0.025)
                for law, a in (("WEIR_ORIFICE", False), ("ORIFICE", False), ("ORIFICE", True))]
    variants += [variant(h, "WEIR_ORIFICE", dt) for h in (0.2, 0.05) for dt in (0.1, 0.05)]
    if stage == "amend4":                # scoring_rules.md change 4c: runs the convergence check needs
        variants = [variant(0.2, "WEIR_ORIFICE", 0.25), variant(0.1, "WEIR_ORIFICE", 0.1), variant(0.1, "WEIR_ORIFICE", 0.05)]
    if stage == "trace-equalize":        # is the step dependence the COUPLING_EQUALIZE cap? (surcharge rows)
        chosen = [c for c in chosen if c[1]["scenario"] in ("S3", "S4")]
        variants = [dict(variant(0.2, "WEIR_ORIFICE", dt), no_equalize=True) for dt in (0.5, 0.25, 0.1)]
        for v in variants:
            v["tag"] += "-eqno"
        return rubinato_case_runs(chosen, variants, "rubinato-trace")
    return rubinato_case_runs(chosen, variants, "rubinato-sens")


def coudlabs_runs(dt: float = 0.5) -> list[dict]:
    """No-grate tests. The data report does not state the datum of the pipe heads, so each
    test is run twice: heads as given, and lowered by one pipe radius (a hypothesis)."""
    cases = []
    with (COUDLABS / "coudlabs-uos-001-ng-nsf-14/reference/no_grate_tests.csv").open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            for datum, shift in (("asgiven", 0.0), ("minusradius", PIPE_RADIUS_M)):
                h_p = float(row["h_pipe_up_mm"]) / 1000 - shift
                q1 = float(row["q1_lps"]) / 1000 if row["surface_flow"] == "SF" else 0.0
                h_s = float(row["h_surface_mm"]) / 1000 if row["surface_flow"] == "SF" else 0.0
                case = dict(scenario="S3" if q1 > 0 else "S4", q_e_lps=float(row["qe_lps"]), xi_f_lps=0.0,
                            h_s=h_s, h_p=h_p, q1=q1, q3=float(row["q3_lps"]) / 1000,
                            extra=dict(datum=datum, test=row["test"]))
                cases.append((f"coudlabs-{row['test']}-{datum}", case))
    return rubinato_case_runs(cases, [variant(0.2, "WEIR_ORIFICE", dt)], "coudlabs")


FIELD = dict(flume_length_m=40.0, flume_width_m=20.0, flume_slope=0.005, flume_manning_n=0.015,
             z_crest_m=2.0, mesh_size_boundary_m=2.0)        # a street patch; rim 2 m above the pipe invert


def field_runs() -> list[dict]:
    """Synthetic field-scale manhole (no measurement): does the spill depend on ROUTING_STEP?

    A 0.6 m sewer feeds a standard manhole (default MIN_SURFAREA, 0.6 m opening, default
    coefficients) at 0.4 m3/s. "free": a 0.3 m pipe downstream throttles the flow, so the
    manhole head is free to rise. "pinned": a fixed stage 0.3 m above the rim behind a short
    1 m pipe holds the head, as on the rig. Pond mode default (FOOTPRINT) and CHAMBER.
    """
    r = load(RUBINATO / "_tools/make_decks.py", "rubinato_decks")
    rim, runs = FIELD["z_crest_m"], []
    # every combination on 2 m cells; the default pond mode again on finer cells (its pond is
    # the surface footprint of the coupling point, which shrinks with the cells)
    matrix = [(s, p, 2.0, dt) for s in ("free", "pinned") for p in ("default", "chamber")
              for dt in (10, 5, 2, 1, 0.5, 0.25)]
    matrix += [("pinned", "default", h, dt) for h in (1.0, 0.5) for dt in (5, 2, 1, 0.5, 0.25)]
    for scenario, pond, h, dt in matrix:
        mesh, nodemap = r.flume(dict(FIELD, mesh_size_boundary_m=h), 0.0)
        for _ in (0,):
            for _ in (0,):
                pinned = scenario == "pinned"
                deck = "\n".join([
                    "[TITLE]", f"Synthetic field-scale manhole, {scenario} head, pond mode {pond}", "",
                    "[OPTIONS]", "FLOW_UNITS  CMS", "FLOW_ROUTING  DYNWAVE", "START_DATE  01/01/2026",
                    "START_TIME  00:00:00", "END_DATE  01/01/2026", "END_TIME  00:10:00",
                    "REPORT_STEP  00:00:10", f"ROUTING_STEP  {dt:g}", "", "[REPORT]", "NODES ALL", "LINKS ALL", "",
                    "[JUNCTIONS]", ";;Name  Elev  MaxDepth  InitDepth  SurDepth  Aponded",
                    f"MH  0  {rim:g}  {rim + 0.3 if pinned else 0:g}  0  0", "",
                    "[OUTFALLS]", f"OUT  0  FIXED  {rim + 0.3:g}  NO" if pinned else "OUT  -0.25  FREE  NO", "",
                    "[STORAGE]", "IN  0  8  0  FUNCTIONAL  0  0  2  0  0", "",
                    "[CONDUITS]", "C1  IN  MH  50  0.013  0  0  0",
                    "C2  MH  OUT  5  0.013  0  0  0" if pinned else "C2  MH  OUT  50  0.013  0  0  0", "",
                    "[XSECTIONS]", "C1  CIRCULAR  0.6  0  0  0  1",
                    f"C2  CIRCULAR  {1.0 if pinned else 0.3:g}  0  0  0  1", "",
                    "[INFLOWS]", 'IN  FLOW  ""  FLOW  1.0  1.0  0.4', "",
                    "[2D_OPTIONS]", "MAX_TIMESTEP  1", "REPORT_2D  NO", "COUPLING_LAW  WEIR_ORIFICE"]
                    + (["COUPLING_POND_MODE  CHAMBER"] if pond == "chamber" else [])
                    + ["", "[2D_NODE_COUPLING]", ";;Node  Type  KEY=VALUE", "MH  MANHOLE  D=0.6", "",
                       mesh, "", nodemap, "", "[COORDINATES]", "MH 20 10", "OUT 30 10", "IN 10 10", ""])
                probes = {"surface": triangle_probe(deck, 24.0, 10.0)}
                runs.append(dict(name=f"field-{scenario}-{pond}" + ("" if h == 2.0 else f"-h{round(h*1000):04d}")
                                 + f"-dt{round(dt*1000):05d}", deck=deck, probes=probes,
                                 field=False, nodes=True,
                                 meta=dict(set="field", scenario=scenario, pond=pond, h_m=h, routing_step=dt, rim_m=rim)))
    return runs


SPINUP_S = 120          # initial measured values held this long before the measured series starts


def unsteady_runs(variants=None) -> list[dict]:
    """Rubinato et al. (2017) unsteady tests T1..T9, driven by the measured series.

    Measured Q3(t) enters the sewer inlet and the measured sewer head h_p(t) is the outfall
    stage behind the generator's short stub pipe (the steady decks' arrangement, and the
    paper's own models are head-driven too). Q1 is the test mean (it is held constant in the
    rig). The exchange is the prediction. The first SPINUP_S seconds hold the first 10 s
    means so the dry surface reaches its steady state before the measured series begins.
    """
    r = load(RUBINATO / "_tools/make_decks.py", "rubinato_decks")
    rig0 = r.read_rig(RUBINATO / "rubinato-2017-flume-steady-s1/reference/rig_geometry.yaml")
    refdir = RUBINATO / "rubinato-2017-flume-unsteady-measured/reference"
    runs = []

    def clock(t):
        t = int(round(t))
        return f"{t // 3600:02d}:{t // 60 % 60:02d}:{t % 60:02d}"

    variants = variants or [(n, 0.2, 0.5) for n in range(1, 10)] + [(9, 0.1, 0.5), (9, 0.2, 0.1), (9, 0.2, 0.05)]
    for n, h, dt in variants:
        with (refdir / f"unsteady_T{n}.csv").open(newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        q1 = sum(float(x["q1_lps"]) for x in rows) / len(rows) / 1000
        q3_0 = sum(float(x["q3_lps"]) for x in rows[:10]) / 10 / 1000
        hp_0 = sum(float(x["h_p_mm"]) for x in rows[:10]) / 10 / 1000
        case = dict(scenario="S3", q_e_lps=0.0, xi_f_lps=0.0, h_s=0.0, h_p=9.999, q1=q1, q3=9.999)
        deck = r.steady_deck(case, dict(rig0, mesh_size_boundary_m=h),
                             title=f"Rubinato et al. (2017) flume, unsteady test T{n}, measured Q3 and sewer head")
        end = SPINUP_S + int(float(rows[-1]["t_s"]) + 0.5)
        swaps = (("END_TIME  00:05:00", f"END_TIME  {clock(end)}"),
                 ("ROUTING_STEP  0.5", f"ROUTING_STEP  {dt:g}"),
                 (f"MH  0  {r.fmt(rig0['z_crest_m'])}  9.999  0  0", f"MH  0  {r.fmt(rig0['z_crest_m'])}  {r.fmt(hp_0)}  0  0"),
                 ("OUT  0  FIXED  9.999  NO", "OUT  0  TIMESERIES  HP  NO"),
                 ('IN  FLOW  ""  FLOW  1.0  1.0  9.999', "IN  FLOW  Q3  FLOW  1.0  1.0"))
        for old, new_text in swaps:
            if deck.count(old) != 1:
                raise RuntimeError(f"deck line not found once: {old}")
            deck = deck.replace(old, new_text)
        series = ["[TIMESERIES]", ";;Name  Time  Value   (Q3 m3/s; HP m above the pipe invert)",
                  f"Q3  00:00:00  {r.fmt(q3_0)}", f"HP  00:00:00  {r.fmt(hp_0)}"]
        for x in rows:
            t = clock(SPINUP_S + float(x["t_s"]) - 0.5)
            series += [f"Q3  {t}  {r.fmt(float(x['q3_lps']) / 1000)}", f"HP  {t}  {r.fmt(float(x['h_p_mm']) / 1000)}"]
        deck = deck.replace("[2D_OPTIONS]", "\n".join(series) + "\n\n[2D_OPTIONS]", 1)
        xm, ym = 0.5 * rig0["flume_length_m"], 0.5 * rig0["flume_width_m"]
        probes = {"surface": triangle_probe(deck, xm - rig0["p_surface_offset_m"], ym)}
        tag = f"h{round(h*1000):04d}-dt{round(dt*1000):04d}"
        runs.append(dict(name=f"rubinato-unsteady-T{n}-{tag}", deck=deck, probes=probes, field=False,
                         meta=dict(set="rubinato-unsteady", test=n, h_m=h, routing_step=dt, variant=tag,
                                   spinup_s=SPINUP_S, q1_lps=1000 * q1)))
    return runs


def wait_for_idle(limit: float | None):
    """Hold while another engine process is running or (limit given) the 1-minute load is high.

    The load limit is applied before the first run only: afterwards the load is mostly this
    runner's own previous run, and only other engine processes are waited for.
    """
    while True:
        others = subprocess.run(["pgrep", "-f", "bin/Release/openswmm"], capture_output=True, text=True).stdout.split()
        load1 = os.getloadavg()[0]
        if not others and (limit is None or load1 < limit):
            return
        print(f"waiting: {len(others)} other engine process(es), load {load1:.1f}", flush=True)
        time.sleep(60)


def cpu_model() -> str:
    try:
        return subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"], capture_output=True,
                              text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return platform.processor()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--stage", required=True)
    ap.add_argument("--output-dir", type=Path, default=RESULTS)
    ap.add_argument("--threads", type=int, default=3)
    ap.add_argument("--library", type=Path)
    ap.add_argument("--max-wall", type=float, default=3600)
    ap.add_argument("--wait-for-idle", action="store_true")
    ap.add_argument("--max-load", type=float, default=4.0, help="1-minute load to wait below before the first run")
    args = ap.parse_args(argv)
    stages = (["martins", "martins-sens", "rubinato", "rubinato-sens", "rubinato-unsteady", "coudlabs", "posthoc-dt01"]
              if args.stage == "all" else [args.stage])
    library = args.library or next(iter(sorted(engines.BIN.glob("*openswmm.engine*.dylib"))
                                        + sorted(engines.BIN.glob("*openswmm.engine*.so"))), None)
    if library is None:
        print("engine shared library not found", file=sys.stderr)
        return 2
    env = engines.env(threads=args.threads, dylib_dirs=[str(Path(library).parent)])
    env["OPENSWMM_2D_BACKEND"] = "cpu"
    sha, cpu = engines.engine_sha(), cpu_model()
    failures = 0
    first = True
    for stage in stages:
        runs = (martins_runs(stage) if stage in ("pilot", "martins", "martins-sens") else
                rubinato_runs(stage) if stage in ("rubinato", "rubinato-sens", "trace-equalize") else
                rubinato_runs(stage) + martins_runs(stage) if stage == "amend4" else
                unsteady_runs() if stage == "rubinato-unsteady" else
                field_runs() if stage == "field-step" else
                # added after the first results (see scoring_rules.md): every row at a 0.1 s routing step
                rubinato_runs("rubinato", 0.1) + coudlabs_runs(0.1) + unsteady_runs([(n, 0.2, 0.1) for n in range(1, 9)])
                if stage == "posthoc-dt01" else coudlabs_runs())
        out = args.output_dir.resolve() / stage
        out.mkdir(parents=True, exist_ok=True)
        log_path = out / "runs.csv"
        fields = ["run", "status", "wall_s", "threads", "cpu_model", "engine_commit", "cells",
                  "marcher_steps", "face_evals", "duration_s", "continuity_pct", "loadavg_1m_before", "note"]
        if not log_path.exists():
            with log_path.open("w", newline="", encoding="utf-8") as f:
                csv.writer(f).writerow(fields)
        for run in runs:
            work = out / run["name"]
            if (work / "result.json").exists():
                continue
            work.mkdir(exist_ok=True)
            # THREADS is a run setting, not part of the case: added here, recorded in runs.csv.
            deck = run["deck"].replace("FLOW_ROUTING  DYNWAVE", f"FLOW_ROUTING  DYNWAVE\nTHREADS  {args.threads}", 1)
            (work / "model.inp").write_text(deck, encoding="utf-8")
            (work / "probes.json").write_text(json.dumps(run["probes"]), encoding="utf-8")
            (work / "meta.json").write_text(json.dumps(run["meta"], indent=2), encoding="utf-8")
            if args.wait_for_idle:
                wait_for_idle(args.max_load if first else None)
                first = False
            load1 = os.getloadavg()[0]
            cmd = ["caffeinate", "-i", "nice", "-n", "10"] if sys.platform == "darwin" else []
            cmd += [sys.executable, str(HERE / "steady_probe.py"), str(library), str(work / "model.inp"),
                    str(work / "result.json"), str(work / "probes.json")] + (["--field"] if run["field"] else []) + (["--nodes"] if run.get("nodes") else [])
            t0 = time.perf_counter()
            row = dict(run=run["name"], threads=args.threads, cpu_model=cpu, engine_commit=sha,
                       loadavg_1m_before=f"{load1:.2f}")
            try:
                with (work / "run.log").open("w", encoding="utf-8") as log:
                    code = subprocess.run(cmd, env=env, stdout=log, stderr=subprocess.STDOUT,
                                          timeout=args.max_wall).returncode
                if code:
                    raise RuntimeError(f"worker exit {code}; see {work.name}/run.log")
                res = json.loads((work / "result.json").read_text(encoding="utf-8"))
                row.update(status="ok", wall_s=f"{res['wall_s']:.2f}", cells=res["cells"],
                           marcher_steps=res["marcher_steps"], face_evals=res["face_evals"],
                           duration_s=res["duration_s"], continuity_pct=f"{res['continuity_pct']:.4f}")
            except (subprocess.TimeoutExpired, RuntimeError) as exc:
                failures += 1
                row.update(status="error", wall_s=f"{time.perf_counter() - t0:.2f}", note=str(exc)[:200])
            with log_path.open("a", newline="", encoding="utf-8") as f:
                csv.DictWriter(f, fieldnames=fields).writerow(row)
            print(run["name"], row["status"], row.get("wall_s"), flush=True)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
