"""Bridge flume: the printed data, the geometry and the backwater reference."""
import re

import numpy as np
import pytest

from suites.bridge_flume import flume as F, suite


def test_measured_table_is_the_printed_one():
    assert list(F.Q.values()) == [3620] * 3 + [4400] * 3 + [5600] * 3
    assert F.STN.size == 14 and F.STN[0] == 315 and F.STN[-1] == 165
    # RD-52 Table 4-37, first and last piezometers of runs 1 and 9
    assert (F.LAB[1][0], F.LAB[1][-1]) == (20.08, 18.83)
    assert (F.LAB[9][0], F.LAB[9][-1]) == (19.45, 16.03)


def test_channel_bed_is_not_raised_away_from_the_abutments():
    y = np.array([10.0, F.B / 2, 60.0])
    assert np.allclose(F.terrain(np.full(3, 20.0), y, F.CENTRE), [F.ZB, 0, 0])
    assert np.allclose(F.terrain(np.full(3, F.CENTRE), y, F.CENTRE), [F.ZTOP, 0, 0])


def test_2d_input_carries_the_discharge_and_four_piers():
    text = F.deck2d(1, suite.SOLVERS_2D["swmm2d-cpu-full-swe-o1"])
    X, Y = F.mesh(F.CENTRE, 2.0)
    quads = text.split("[2D_QUADS]")[1].split("[2D_BOUNDARY")[0].strip().splitlines()
    assert len(quads) == (X.size - 1) * (Y.size - 1) - 4
    q = -np.array(re.findall(r"SPECIFIED_FLOW (\S+)", text), float)
    assert (q * np.diff(Y) * F.FT).sum() == pytest.approx(3620 * F.CFS, rel=1e-6)


@pytest.mark.parametrize("run", [1, 3, 5, 9])
def test_backwater_profile_is_converged_and_rises_upstream(run):
    d, h = F.backwater(run)
    _, fine = F.backwater(run, 1920)
    assert h[0] == F.LAB[run][-1] and (np.diff(h) > 0).all()
    assert abs(h - fine[::4]).max() < 0.002


def test_fit_leaves_out_the_station_that_sets_the_outlet():
    level = F.LAB[2].copy()
    level[-1] += 5
    assert suite.fit(2, level)["rmse_ft"] == 0


def test_missing_engine_is_reported_not_raised(tmp_path):
    env = suite.run(["--only", "1", "--exe", str(tmp_path / "none"), "--output-dir", str(tmp_path)])
    assert {c["verdict"] for c in env["cells"]} == {"UNAVAILABLE"}
