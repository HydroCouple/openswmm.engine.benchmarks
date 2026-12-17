"""Run one steady flume deck through the C API and sample it (isolated process).

Writes OUT.json with: the 1D-2D exchange rate over the last two averaging
windows (positive to the surface), time-averaged water depths at the requested
probes over the same windows, the routing continuity error, the 2D marcher
counters and the wall time. With --field it also writes OUT.field.csv, the
final depth and velocity of every cell.

Probes are given as {name: [[cell, weight], ...]} (weights sum to 1), so the
caller, who built the mesh, decides how a gauge position maps onto cells.
SI input only. Nothing here is compared with a measurement.

usage: steady_probe.py LIBRARY MODEL.inp OUT.json PROBES.json [--window S] [--field]
"""
from __future__ import annotations

import ctypes as ct
import json
import math
import sys
import time
from pathlib import Path


class RunStats(ct.Structure):
    _fields_ = [("backend", ct.c_char * 64), ("momentum", ct.c_int), ("lts_tiers", ct.c_int),
                ("steps", ct.c_long), ("face_evals", ct.c_long), ("last_step", ct.c_double),
                ("active_frac_min", ct.c_double), ("active_frac_mean", ct.c_double),
                ("active_frac_max", ct.c_double), ("n_tiers", ct.c_int), ("tier_cells", ct.c_long * 8)]


def simulate(library: Path, inp: Path, output: Path, probes: dict, window_s: float = 60.0,
             field: bool = False) -> dict:
    lib = ct.CDLL(str(library))
    ptr, dbl, integer = ct.c_void_p, ct.c_double, ct.c_int
    pd = ct.POINTER(dbl)
    signatures = {
        "swmm_engine_create": ([], ptr),
        "swmm_engine_destroy": ([ptr], None),
        "swmm_engine_open": ([ptr, ct.c_char_p, ct.c_char_p, ct.c_char_p, ptr], integer),
        "swmm_engine_initialize": ([ptr], integer),
        "swmm_engine_start": ([ptr, integer], integer),
        "swmm_engine_step": ([ptr, pd], integer),
        "swmm_engine_end": ([ptr], integer),
        "swmm_engine_report": ([ptr], integer),
        "swmm_engine_close": ([ptr], integer),
        "swmm_2d_cell_count": ([ptr, ct.POINTER(integer)], integer),
        "swmm_2d_get_coupling_volume_bulk": ([ptr, pd], integer),
        "swmm_2d_get_depths_bulk": ([ptr, pd], integer),
        "swmm_2d_get_velocities_bulk": ([ptr, pd, pd], integer),
        "swmm_2d_get_run_stats": ([ptr, ct.POINTER(RunStats)], integer),
        "swmm_get_routing_continuity_error": ([ptr, pd], integer),
    }
    for name, (args, result) in signatures.items():
        func = getattr(lib, name)
        func.argtypes, func.restype = args, result
    engine = lib.swmm_engine_create()
    if not engine:
        raise RuntimeError("engine allocation failed")

    def call(name, *args):
        code = getattr(lib, name)(engine, *args)
        if code != 0:
            raise RuntimeError(f"{name} returned {code}")

    t_wall = time.perf_counter()
    try:
        call("swmm_engine_open", str(inp).encode(), str(inp.with_suffix(".rpt")).encode(), b"", None)
        call("swmm_engine_initialize")
        call("swmm_engine_start", 0)
        count = integer()
        call("swmm_2d_cell_count", ct.byref(count))
        n = count.value
        volumes, depths = (dbl * n)(), (dbl * n)()
        elapsed = dbl()
        series = [(0.0, 0.0)]          # (time s, cumulative net volume to the surface m3)
        samples = []                   # (time s, {probe: depth m})
        stats = RunStats()
        t_end = None
        while True:
            call("swmm_engine_step", ct.byref(elapsed))
            if elapsed.value == 0:
                break
            t = elapsed.value * 86400
            call("swmm_2d_get_coupling_volume_bulk", volumes)
            call("swmm_2d_get_depths_bulk", depths)
            v = math.fsum(volumes)
            if not math.isfinite(v):
                raise RuntimeError(f"non-finite coupling volume at {t} s")
            series.append((t, v))
            row = {k: sum(depths[c] * w for c, w in cw) for k, cw in probes.items()}
            if not all(math.isfinite(x) for x in row.values()):
                raise RuntimeError(f"non-finite probe depth at {t} s")
            samples.append((t, row))
            call("swmm_2d_get_run_stats", ct.byref(stats))
            steps, faces, backend = stats.steps, stats.face_evals, stats.backend.decode()
            t_end = t
        duration = t_end

        def rate(t0, t1):
            a = min(series, key=lambda s: abs(s[0] - t0))
            b = min(series, key=lambda s: abs(s[0] - t1))
            return 1000 * (b[1] - a[1]) / (b[0] - a[0])

        def mean_depths(t0, t1):
            rows = [r for t, r in samples if t0 < t <= t1 + 1e-9]
            return {k: sum(r[k] for r in rows) / len(rows) for k in probes}

        last = (duration - window_s, duration)
        prev = (duration - 2 * window_s, duration - window_s)
        if field:
            vx, vy = (dbl * n)(), (dbl * n)()
            call("swmm_2d_get_velocities_bulk", vx, vy)
            with output.with_suffix(".field.csv").open("w", encoding="utf-8") as f:
                f.write("cell,depth_m,vx_mps,vy_mps\n")
                for i in range(n):
                    f.write(f"{i},{depths[i]:.6g},{vx[i]:.6g},{vy[i]:.6g}\n")
        call("swmm_engine_end")
        continuity = dbl()
        call("swmm_get_routing_continuity_error", ct.byref(continuity))
        call("swmm_engine_report")
        call("swmm_engine_close")
        result = dict(duration_s=duration, cells=n, window_s=window_s,
                      q_to_surface_lps=rate(*last), q_to_surface_prev_lps=rate(*prev),
                      net_to_surface_m3=series[-1][1],
                      depth_m=mean_depths(*last), depth_prev_m=mean_depths(*prev),
                      max_depth_final_m=max(depths), min_depth_final_m=min(depths),
                      continuity_pct=100 * continuity.value,
                      marcher_steps=steps, face_evals=faces, backend=backend,
                      wall_s=time.perf_counter() - t_wall)
        output.write_text(json.dumps(result, indent=2, allow_nan=False), encoding="utf-8")
        with output.with_suffix(".series.csv").open("w", encoding="utf-8") as f:
            f.write("time_s,net_to_surface_m3," + ",".join(probes) + "\n")
            for (t, v), (_, r) in zip(series[1:], samples):
                f.write(f"{t:.3f},{v:.9g}," + ",".join(f"{r[k]:.6g}" for k in probes) + "\n")
        return result
    finally:
        lib.swmm_engine_destroy(engine)


if __name__ == "__main__":
    argv = [a for a in sys.argv[1:] if not a.startswith("--")]
    window = float(sys.argv[sys.argv.index("--window") + 1]) if "--window" in sys.argv else 60.0
    if "--window" in sys.argv:
        argv.remove(sys.argv[sys.argv.index("--window") + 1])
    simulate(Path(argv[0]).resolve(), Path(argv[1]).resolve(), Path(argv[2]).resolve(),
             json.loads(Path(argv[3]).read_text(encoding="utf-8")), window, "--field" in sys.argv)
