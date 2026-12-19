"""Run one A Coruña facility deck through the C API and sample it (isolated process).

Applies the per-cell rain maps on the schedule in FORCING.json, and writes
  OUT.series.csv  1 s block values: exchange through each coupled element (l/s, positive
                  into the sewer), flow in every link, runoff of every subcatchment (l/s,
                  time-weighted block means) and the depth at each gauge cell (m, block mean)
  OUT.json        totals, continuity errors, marcher counters, wall time.
Nothing here is compared with a measurement.

usage: probe.py LIBRARY MODEL.inp OUT.json FORCING.json INFO.json
"""
from __future__ import annotations

import ctypes as ct
import json
import sys
import time
from pathlib import Path

import numpy as np


class RunStats(ct.Structure):
    _fields_ = [("backend", ct.c_char * 64), ("momentum", ct.c_int), ("lts_tiers", ct.c_int),
                ("steps", ct.c_long), ("face_evals", ct.c_long), ("last_step", ct.c_double),
                ("active_frac_min", ct.c_double), ("active_frac_mean", ct.c_double),
                ("active_frac_max", ct.c_double), ("n_tiers", ct.c_int), ("tier_cells", ct.c_long * 8)]


def simulate(library: Path, inp: Path, output: Path, forcing: dict, info: dict) -> dict:
    lib = ct.CDLL(str(library))
    ptr, dbl, integer = ct.c_void_p, ct.c_double, ct.c_int
    pd = ct.POINTER(dbl)
    signatures = {
        "swmm_engine_create": ([], ptr), "swmm_engine_destroy": ([ptr], None),
        "swmm_engine_open": ([ptr, ct.c_char_p, ct.c_char_p, ct.c_char_p, ptr], integer),
        "swmm_engine_initialize": ([ptr], integer), "swmm_engine_start": ([ptr, integer], integer),
        "swmm_engine_step": ([ptr, pd], integer), "swmm_engine_end": ([ptr], integer),
        "swmm_engine_report": ([ptr], integer), "swmm_engine_close": ([ptr], integer),
        "swmm_2d_cell_count": ([ptr, ct.POINTER(integer)], integer),
        "swmm_2d_get_coupling_volume_bulk": ([ptr, pd], integer),
        "swmm_2d_get_rain_volume_bulk": ([ptr, pd], integer),
        "swmm_2d_get_depths_bulk": ([ptr, pd], integer),
        "swmm_2d_force_rainfall": ([ptr, integer, dbl, integer, integer], integer),
        "swmm_2d_get_run_stats": ([ptr, ct.POINTER(RunStats)], integer),
        "swmm_2d_get_continuity_error": ([ptr, pd], integer),
        "swmm_get_routing_continuity_error": ([ptr, pd], integer),
        "swmm_get_runoff_continuity_error": ([ptr, pd], integer),
        "swmm_link_get_flows_bulk": ([ptr, pd, integer], integer),
        "swmm_link_get_ids_bulk": ([ptr, ct.c_char_p, integer, integer], integer),
        "swmm_node_get_depths_bulk": ([ptr, pd, integer], integer),
        "swmm_node_get_ids_bulk": ([ptr, ct.c_char_p, integer, integer], integer),
        "swmm_subcatch_get_runoff_bulk": ([ptr, pd, integer], integer),
    }
    for name, (args, result) in signatures.items():
        func = getattr(lib, name)
        func.argtypes, func.restype = args, result
    for name in ("swmm_link_count", "swmm_node_count", "swmm_subcatch_count"):
        getattr(lib, name).argtypes, getattr(lib, name).restype = [ptr], integer
    engine = lib.swmm_engine_create()
    if not engine:
        raise RuntimeError("engine allocation failed")

    def call(name, *args):
        code = getattr(lib, name)(engine, *args)
        if code != 0:
            raise RuntimeError(f"{name} returned {code}")

    def ids(kind, n):
        buf = ct.create_string_buffer(n * 64)
        call(f"swmm_{kind}_get_ids_bulk", buf, 64, n)
        return [buf.raw[i * 64:(i + 1) * 64].split(b"\0", 1)[0].decode() for i in range(n)]

    t_wall = time.perf_counter()
    try:
        call("swmm_engine_open", str(inp).encode(), str(inp.with_suffix(".rpt")).encode(), b"", None)
        call("swmm_engine_initialize")
        call("swmm_engine_start", 0)
        count = integer()
        call("swmm_2d_cell_count", ct.byref(count))
        n = count.value
        if n != info["cells"]:
            raise RuntimeError(f"engine has {n} cells, the builder made {info['cells']}")
        n_link, n_node, n_sub = lib.swmm_link_count(engine), lib.swmm_node_count(engine), lib.swmm_subcatch_count(engine)
        link_ids, node_ids = ids("link", n_link), ids("node", n_node)
        sub_ids = list(info["roof_area_m2"])                     # deck order
        vol, depth, rain = np.zeros(n), np.zeros(n), np.zeros(n)
        q_link, d_node, q_sub = np.zeros(n_link), np.zeros(n_node), np.zeros(n_sub)
        as_pd = lambda a: a.ctypes.data_as(pd)
        elements = {k: np.array(v) for k, v in info["element_cells"].items()}
        probes = info["probes"]
        maps = {k: np.array(v) for k, v in forcing["maps"].items()}
        switches = sorted([(a, str(i)) for a, b, i in forcing["schedule"]] + [(b, None) for a, b, i in forcing["schedule"]],
                          key=lambda s: (s[0], s[1] is not None))
        end = info["end"]
        nb = int(round(end))
        acc_link, acc_sub = np.zeros((nb, n_link)), np.zeros((nb, n_sub))
        acc_depth, acc_dt = np.zeros((nb, len(probes))), np.zeros(nb)
        cum = np.zeros((nb + 1, len(elements)))                  # cumulative volume into the sewer at block ends
        spill = dict.fromkeys(elements, 0.0)                     # largest single-step volume back to the surface (m3)
        node_max = np.zeros(n_node)
        probe_idx = np.array(list(probes.values()))
        elapsed, stats = dbl(), RunStats()
        t_prev, prev_el = 0.0, np.zeros(len(elements))

        def apply(key):
            values = maps[key] if key else np.zeros(n)
            f = lib.swmm_2d_force_rainfall
            for i in range(n):
                if f(engine, i, float(values[i]), 1, 1) != 0:      # override, persist
                    raise RuntimeError("swmm_2d_force_rainfall failed")

        if forcing["schedule"]:
            apply(None)                                          # hold zero rain until the first switch
        while True:
            while switches and switches[0][0] <= t_prev + 1e-6:
                apply(switches.pop(0)[1])
            call("swmm_engine_step", ct.byref(elapsed))
            if elapsed.value == 0:
                break
            t = elapsed.value * 86400
            dt = t - t_prev
            call("swmm_2d_get_coupling_volume_bulk", as_pd(vol))
            call("swmm_2d_get_depths_bulk", as_pd(depth))
            call("swmm_link_get_flows_bulk", as_pd(q_link), n_link)
            call("swmm_subcatch_get_runoff_bulk", as_pd(q_sub), n_sub)
            call("swmm_node_get_depths_bulk", as_pd(d_node), n_node)
            if not (np.isfinite(vol).all() and np.isfinite(depth).all() and np.isfinite(q_link).all()):
                raise RuntimeError(f"non-finite state at {t} s")
            el = np.array([-vol[c].sum() for c in elements.values()])   # API: positive into 2D
            for k, d in zip(elements, el - prev_el):
                spill[k] = max(spill[k], -d)
            prev_el = el
            np.maximum(node_max, d_node, out=node_max)
            b = min(nb - 1, int((t - 1e-9)))
            acc_link[b] += q_link * dt
            acc_sub[b] += q_sub * dt
            acc_depth[b] += depth[probe_idx] * dt
            acc_dt[b] += dt
            if abs(t - round(t)) < 1e-6:
                cum[int(round(t))] = el
            t_prev = t
        call("swmm_2d_get_rain_volume_bulk", as_pd(rain))
        call("swmm_2d_get_run_stats", ct.byref(stats))
        final_storage = float(depth @ np.array(info["cell_area_m2"]))
        call("swmm_engine_end")
        cont = {}
        for key, name in (("routing", "swmm_get_routing_continuity_error"), ("runoff", "swmm_get_runoff_continuity_error"),
                          ("surface2d", "swmm_2d_get_continuity_error")):
            v = dbl()
            code = getattr(lib, name)(engine, ct.byref(v))
            cont[key] = 100 * v.value if code == 0 else None
        call("swmm_engine_report")
        call("swmm_engine_close")
        if (acc_dt <= 0).any():
            raise RuntimeError("a 1 s block received no routing step")
        with output.with_suffix(".series.csv").open("w", encoding="utf-8") as f:
            f.write("time_s," + ",".join([f"x_{k}" for k in elements] + [f"q_{k}" for k in link_ids]
                                         + [f"r_{k}" for k in sub_ids] + list(probes)) + "\n")
            ex = 1000 * np.diff(cum, axis=0)
            for i in range(nb):
                row = np.concatenate([ex[i], acc_link[i] / acc_dt[i], acc_sub[i] / acc_dt[i], acc_depth[i] / acc_dt[i]])
                f.write(f"{i + 1}," + ",".join(f"{x:.6g}" for x in row) + "\n")
        result = dict(duration_s=t_prev, cells=n, wall_s=time.perf_counter() - t_wall,
                      rain_on_street_m3=float(rain.sum()), to_sewer_m3=dict(zip(elements, cum[-1].tolist())),
                      max_step_spill_m3=spill, node_max_depth_m=dict(zip(node_ids, node_max.tolist())),
                      continuity_pct=cont, final_surface_storage_m3=final_storage,
                      marcher_steps=stats.steps, face_evals=stats.face_evals, backend=stats.backend.decode())
        output.write_text(json.dumps(result, indent=2, allow_nan=False), encoding="utf-8")
        return result
    finally:
        lib.swmm_engine_destroy(engine)


if __name__ == "__main__":
    a = [Path(x).resolve() for x in sys.argv[1:6]]
    simulate(a[0], a[1], a[2], json.loads(a[3].read_text(encoding="utf-8")), json.loads(a[4].read_text(encoding="utf-8")))
