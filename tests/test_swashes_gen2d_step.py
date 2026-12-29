"""REPORT_STEP/WET_STEP/DRY_STEP tokens: a bare decimal is decimal HOURS to the
engine, so sub-second steps must be written in clock form."""
import pytest

from suites.analytical.swashes.swasheslib import gen2d


@pytest.mark.parametrize("seconds, token", [
    (0.25, "0:00:00.25"), (0.5, "0:00:00.5"), (0.125, "0:00:00.125"),
    (90.5, "0:01:30.5"), (1.0, "0:00:01"), (50.0, "0:00:50"),
    (3600.0, "1:00:00"),
])
def test_step_token(seconds, token):
    assert gen2d._step(seconds) == token


def test_thacker_decks_report_in_seconds():
    from suites.analytical.swashes.swasheslib.genrefs import case_by_id
    from suites.analytical.swashes.swasheslib.solvers import SOLVERS
    solver = next(s for s in SOLVERS if s.id == "2d-explicit")
    text = gen2d.build_inp(case_by_id("thacker-radial-2d"), solver, "surface.h5")
    steps = [ln.split()[1] for ln in text.splitlines()
             if ln.split()[:1] and ln.split()[0] in
             ("REPORT_STEP", "WET_STEP", "DRY_STEP")]
    assert steps == ["0:00:00.25"] * 3
