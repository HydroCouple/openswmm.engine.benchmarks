"""Scoring rules of the A Coruña facility suite (suites/coupling/coruna)."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "suites" / "coupling" / "coruna"))
import model  # noqa: E402
import score  # noqa: E402


def test_metrics_of_a_perfect_and_a_scaled_series():
    t = np.arange(600.0)
    obs = np.exp(-((t - 300) / 60) ** 2)
    m = score.metrics(obs, obs)
    assert abs(m["nse"] - 1) < 1e-12 and abs(m["kge"] - 1) < 1e-12 and m["mae"] == 0
    m = score.metrics(obs, 1.1 * np.roll(obs, 5))
    assert m["nse"] < 1 and m["peak_time_sim"] - m["peak_time_obs"] == 5
    assert abs(m["vol_sim"] / m["vol_obs"] - 1.1) < 1e-9


def test_metrics_skip_missing_measurements():
    obs = np.r_[np.linspace(1, 2, 100), np.full(500, np.nan)]
    assert score.metrics(obs, np.zeros(600))["n"] == 100
    assert score.metrics(np.full(600, np.nan), np.zeros(600)) == {}


def test_settled_needs_both_halvings():
    base, same, moved = {"q": 1.0}, {"q": 1.004}, {"q": 1.2}
    assert score.settled(base, same, same, "q", 0.01) == "settled"
    assert score.settled(base, moved, same, "q", 0.01) == "not settled (cells)"
    assert score.settled(base, None, same, "q", 0.01) == "not shown (cells)"
    assert score.settled(base, None, moved, "q", 0.01) == "not settled (step)"


def test_reference_files_cover_all_tests():
    for i in range(1, 13):
        ref = score.reference(f"T{i:02d}")
        assert len(ref["Outfall_lps"]) == 600 and not np.isnan(ref["Outfall_lps"]).any()
    assert set(score.steady_reference()) == {"T01", "T02", "T03"}


def test_street_gage_is_located():
    """The engine reads a gage at exactly (0, 0) as not located and averages every gage instead."""
    assert tuple(model.STREET_GAGE) != (0, 0)
