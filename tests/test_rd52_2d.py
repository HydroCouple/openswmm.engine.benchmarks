"""RD-52 run-up and Malpasset: fetched-data checks, geometry helpers and the printed measurements (no download)."""
import hashlib
import struct

import numpy as np
import pytest

from suites.rd52_2d import cases as C, suite


def test_a_file_with_other_content_is_refused(tmp_path):
    (tmp_path / "geo_malpasset-small.slf").write_bytes(b"not the mesh")
    with pytest.raises(ValueError, match="not the expected file"):
        C.fetch("malpasset", tmp_path)


def test_a_download_with_other_content_is_not_kept(tmp_path, monkeypatch):
    class Reply:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self, n): return b"changed upstream"
    monkeypatch.setattr(C.urllib.request, "urlopen", lambda *a, **k: Reply())
    with pytest.raises(ValueError):
        C.fetch("malpasset", tmp_path)
    assert not list(tmp_path.iterdir())


def test_no_network_is_unavailable_not_an_error(tmp_path, monkeypatch):
    def refuse(*a, **k): raise OSError("no network")
    monkeypatch.setattr(C.urllib.request, "urlopen", refuse)
    monkeypatch.setattr(suite.engines, "available", lambda exe: True)
    env = suite.run(["--output-dir", str(tmp_path)])
    assert len(env["cells"]) == 6 and {c["verdict"] for c in env["cells"]} == {"UNAVAILABLE"}


def test_runup_grid_is_the_one_described():
    X = C.runup_grid()
    d = np.diff(X)
    assert X[0] <= -400 and X[-1] >= 50000 and np.allclose(d[X[1:] <= 300], 3) and d.max() == pytest.approx(10)
    assert (d[1:] / d[:-1]).max() < 1.0501


def test_runup_input_has_rows_across_for_the_slope_fit(tmp_path):
    (tmp_path / "initial_condition.txt").write_text("title\nx (m) \teta (m)\n0\t0\n50000\t0\n", encoding="utf-8")
    text = C.runup_input(tmp_path, {})
    n = C.runup_grid().size - 1
    quads = text.split("[2D_QUADS]")[1].strip().splitlines()
    assert C.ROWS >= 2 and len(quads) == C.ROWS * n
    depth = np.array([float(q.split()[5]) for q in quads[:n]])
    X = C.runup_grid()
    assert np.allclose(depth, np.maximum((X[1:] + X[:-1]) / 20, 0), rtol=1e-6)


def record(b):
    return struct.pack(">i", len(b)) + b + struct.pack(">i", len(b))


def test_selafin_reader_and_wet_cells(tmp_path, monkeypatch):
    names = ["WATER DEPTH     M", "FREE SURFACE    M", "BOTTOM          M"]
    f4 = lambda v: record(np.array(v, ">f4").tobytes())
    b = record(b"t" * 80) + record(struct.pack(">2i", 3, 0)) + b"".join(record(n.ljust(32).encode()) for n in names)
    b += record(struct.pack(">10i", *[1] + [0] * 9)) + record(struct.pack(">4i", 2, 4, 3, 1))
    b += record(np.array([1, 2, 3, 1, 4, 3], ">i4").tobytes()) + record(np.array([1, 2, 3, 4], ">i4").tobytes())
    b += f4([0, 1, 1, 0]) + f4([0, 0, 1, 1]) + f4([0]) + f4([1, 1, 0, 0]) + f4([5, 5, 0, 0]) + f4([4, 4, 7, 7])
    (tmp_path / "geo_malpasset-small.slf").write_bytes(b + b"\n")
    x, y, z, t, h, area = C.malpasset_mesh(tmp_path)
    assert np.allclose(area, 0.5) and h[1] == 0          # one wet node: dry
    assert h[0] == pytest.approx(5 - (4 + 4 + 7) / 3)     # two wet nodes: level minus mean bed, 0 when negative
    assert C.locate(x, y, t, 0.9, 0.2) == 0 and C.locate(x, y, t, 0.1, 0.8) == 1


def test_measured_values_are_the_printed_ones():
    m = {r["station"]: r for r in C.measured()}
    assert len(m) == 29 and [r["kind"] for r in m.values()].count("police") == 17
    assert (m["P2"]["level_m"], m["P17"]["level_m"], m["S14"]["arrival_s"], m["B"]["arrival_s"]) == ("87.2", "14", "1139", "1240")


def test_pins_are_sha256_and_urls_name_a_commit():
    for url, digest in C.FILES.values():
        assert len(digest) == hashlib.sha256().digest_size * 2
        assert len(url.split("/")[5]) == 40
