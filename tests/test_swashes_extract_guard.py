"""A compare time must have an output period within half a report step."""
import numpy as np
import pytest

from suites.analytical.swashes.swasheslib.extract import _compare_index


def test_on_and_near_grid():
    elapsed = np.arange(1, 29) * 0.25
    assert elapsed[_compare_index(elapsed, 2.0)] == 2.0
    assert elapsed[_compare_index(elapsed, 2.1)] == 2.0


def test_single_end_of_run_frame_is_rejected():
    # the pre-fix Thacker decks: one frame, labelled t = 0
    with pytest.raises(ValueError, match="no output at compare time"):
        _compare_index(np.array([0.0]), 2.0)


def test_run_that_stops_early_is_rejected():
    with pytest.raises(ValueError):
        _compare_index(np.arange(1, 5) * 1.0, 6.0)
