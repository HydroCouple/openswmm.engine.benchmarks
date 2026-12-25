"""Closed-form references of the LID suite (no engine).

The layer balances are integrated numerically and compared with the closed
forms; the planned dataset cases are checked to carry identifiers and
licences only as the bibliography records them, and no data.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from suites.analytical import literature, refkit                # noqa: E402
from suites.analytical.lid import cases as C, references as R   # noqa: E402


def _rk4(f, y, t0, t1, n):
    dt, t = (t1 - t0) / n, t0
    for _ in range(n):
        k1 = f(t, y)
        k2 = f(t + dt / 2, y + dt / 2 * k1)
        k3 = f(t + dt / 2, y + dt / 2 * k2)
        k4 = f(t + dt, y + dt * k3)
        y = y + dt / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
        t += dt
    return y


# ── drawdown ────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("n,c", [(0.5, C.DD_C_HALF), (1.0, C.DD_C_ONE), (0.75, 0.5), (1.5, 0.002)])
def test_drawdown_matches_integration(n, c):
    f = lambda t, h: -R.drain_rate(h, c, n, C.DD_HD) / C.DD_PHI
    for t in (0.5, 2.0, 4.0):
        h = _rk4(f, C.DD_H0, 0.0, t, 4000)
        assert R.drawdown_level(t, C.DD_H0, c, n, C.DD_HD, C.DD_PHI) == pytest.approx(h, rel=1e-9)


def test_orifice_drawdown_is_linear_in_root_head_and_stops_at_the_offset():
    T = R.drawdown_time(C.DD_H0, C.DD_C_HALF, 0.5, C.DD_HD, C.DD_PHI)
    assert T == pytest.approx(2 * C.DD_PHI * math.sqrt(C.DD_H0 - C.DD_HD) / C.DD_C_HALF, rel=1e-14)
    roots = [math.sqrt(R.drawdown_level(t, C.DD_H0, C.DD_C_HALF, 0.5, C.DD_HD, C.DD_PHI) - C.DD_HD)
             for t in (0.0, 1.0, 2.0, 3.0)]
    steps = [a - b for a, b in zip(roots, roots[1:])]
    assert steps == pytest.approx([C.DD_C_HALF / (2 * C.DD_PHI)] * 3, rel=1e-12)
    assert R.drawdown_level(T, C.DD_H0, C.DD_C_HALF, 0.5, C.DD_HD, C.DD_PHI) == pytest.approx(C.DD_HD)
    assert R.drawdown_level(T + 5, C.DD_H0, C.DD_C_HALF, 0.5, C.DD_HD, C.DD_PHI) == C.DD_HD
    assert R.drawdown_time(C.DD_H0, C.DD_C_ONE, 1.0, C.DD_HD, C.DD_PHI) == math.inf
    # a layer that starts at or below the offset does not drain
    assert R.drawdown_level(3.0, 40.0, 2.0, 0.5, 50.0, 0.4) == 40.0


def test_drawdown_table_volume_balance():
    rows = C._drawdown().rows
    # drained volume = phi * change in level; integrate the drain column (Simpson)
    for level_col, drain_col in ((1, 2), (3, 4)):
        q = [r[drain_col] for r in rows]
        dt = rows[1][0] - rows[0][0]
        simpson = dt / 3 * (q[0] + q[-1] + 4 * sum(q[1:-1:2]) + 2 * sum(q[2:-1:2]))
        assert simpson == pytest.approx(C.DD_PHI * (rows[0][level_col] - rows[-1][level_col]),
                                        rel=2e-3)


def test_void_fraction_from_void_ratio():
    assert R.void_fraction(0.75) == pytest.approx(0.75 / 1.75)
    assert R.void_fraction(C.DD_PHI / (1 - C.DD_PHI)) == pytest.approx(C.DD_PHI)


# ── steady balance ──────────────────────────────────────────────────────────
def test_steady_fluxes_close_the_balance_and_respect_capacities():
    for row in C._steady().rows:
        inflow, infil, over, seep, drain, level, theta = row
        assert over + seep + drain == pytest.approx(inflow, rel=1e-14)
        assert infil <= C.SB_KSAT and seep <= C.SB_SEEP
        assert level <= C.SB_THICK
        if drain > 0:
            assert R.drain_rate(level, C.SB_C, C.SB_N, C.SB_HD) == pytest.approx(drain, rel=1e-12)
        assert theta <= C.SB_PORO + 1e-15
    rows = {r[0]: r for r in C._steady().rows}
    assert rows[1.0][3] == 1.0 and rows[1.0][4] == 0.0          # all seeps away
    assert rows[160.0][2] == 110.0                              # spills what the soil cannot take
    assert rows[50.0][6] == pytest.approx(C.SB_PORO)            # saturated at Ksat


def test_steady_state_is_the_limit_of_the_storage_balance():
    # integrate the storage layer under constant percolation to steady state
    perc = 20.0
    b = R.steady_balance(perc, C.SB_KSAT, C.SB_SEEP, C.SB_C, C.SB_N, C.SB_HD, C.SB_THICK)
    phi = 0.4
    f = lambda t, h: (perc - C.SB_SEEP - R.drain_rate(h, C.SB_C, C.SB_N, C.SB_HD)) / phi
    h = _rk4(f, 0.0, 0.0, 200.0, 40000)
    assert h == pytest.approx(b["level"], rel=1e-6)


def test_steady_balance_rejects_a_storage_layer_that_would_fill():
    with pytest.raises(ValueError):
        R.steady_balance(50.0, 50.0, 2.0, 1.0, 0.5, 50.0, 400.0)


def test_steady_soil_moisture_inverts_the_assumed_percolation_law():
    theta = R.steady_soil_moisture(10.0, C.SB_KSAT, C.SB_PORO, C.SB_SLOPE)
    assert C.SB_KSAT * math.exp(-C.SB_SLOPE * (C.SB_PORO - theta)) == pytest.approx(10.0, rel=1e-12)


# ── fill and drain event ────────────────────────────────────────────────────
def _event_rhs(t, y):
    """y = (level, cumulative drain); the layer balance with seepage first."""
    h = max(y[0], 0.0)
    inflow = C.EV_I if t < C.EV_TR else 0.0
    q = R.drain_rate(h, C.EV_C, 0.5, C.EV_HD)
    seep = C.EV_F if (h > 0.0 or inflow > 0.0) else 0.0
    return _Vec(((inflow - seep - q) / C.EV_PHI, q))


class _Vec(tuple):
    def __add__(self, o):
        return _Vec(a + b for a, b in zip(self, o))

    def __rmul__(self, k):
        return _Vec(k * a for a in self)


def _integrate_event(t_end):
    """Piecewise RK4, restarting at the two times the right-hand side jumps."""
    y, t = _Vec((0.0, 0.0)), 0.0
    for stop in (C.EVENT.t1, C.EV_TR, C.EVENT.t2, t_end):
        stop = min(stop, t_end)
        if stop > t:
            y = _rk4(_event_rhs, y, t, stop - 1e-12, 20000)
            t = stop
    return y


@pytest.mark.parametrize("t", [0.5, 1.5, 3.0, 3.5, 4.0])
def test_event_level_and_drained_volume_match_integration(t):
    h, drained = _integrate_event(t)
    assert C.EVENT.level(t) == pytest.approx(h, rel=2e-6, abs=1e-6)
    assert C.EVENT.budget(t)["drain"] == pytest.approx(drained, rel=2e-6, abs=1e-6)


def test_event_phase_times_and_continuity():
    e = C.EVENT
    assert e.t1 == pytest.approx(C.EV_PHI * C.EV_HD / (C.EV_I - C.EV_F))
    assert e.level(e.t1) == pytest.approx(C.EV_HD, rel=1e-12)
    assert e.level(e.t2) == pytest.approx(C.EV_HD, abs=1e-9)
    assert e.level(e.t3) == pytest.approx(0.0, abs=1e-9)
    assert e.t3 - e.t2 == pytest.approx(C.EV_PHI * C.EV_HD / C.EV_F)
    for t in (e.t1, C.EV_TR, e.t2):
        assert e.level(t - 1e-7) == pytest.approx(e.level(t + 1e-7), abs=1e-4)
    # the level stays below the asymptote Hd + ((i - f) / C)^2 while filling
    assert e.level(C.EV_TR) < C.EV_HD + ((C.EV_I - C.EV_F) / C.EV_C) ** 2
    assert e.level(-1.0) == 0.0 and e.level(e.t3 + 10) == 0.0


def test_event_budget_closes_and_ends_with_everything_accounted_for():
    for row in C._event().rows:
        t, level, q, cin, cseep, cdrain, stored = row
        assert cin == pytest.approx(cseep + cdrain + stored, rel=1e-13, abs=1e-12)
        assert stored == pytest.approx(C.EV_PHI * level, rel=1e-13)
        assert cdrain >= -1e-9
    last = C._event().rows[-1]
    assert last[1] == 0.0 and last[6] == 0.0
    assert last[4] + last[5] == pytest.approx(C.EV_I * C.EV_TR, rel=1e-12)
    assert last[4] == pytest.approx(C.EV_F * C.EVENT.t3, rel=1e-12)


def test_event_rejects_inflow_that_cannot_fill_or_reach_the_drain():
    with pytest.raises(ValueError):
        R.StorageEvent(1.0, 3.0, 2.0, 4.0, 50.0, 0.4)
    with pytest.raises(ValueError):
        R.StorageEvent(30.0, 0.5, 2.0, 4.0, 50.0, 0.4)


def test_event_without_seepage_reduces_to_the_orifice_drawdown():
    e = R.StorageEvent(30.0, 3.0, 0.0, 4.0, 50.0, 0.4)
    h_r = e.level(3.0)
    for dt in (0.2, 0.6, 1.0):
        assert e.level(3.0 + dt) == pytest.approx(
            R.drawdown_level(dt, h_r, 4.0, 0.5, 50.0, 0.4), rel=1e-9)


# ── registry, planned datasets and committed files ──────────────────────────
def test_committed_case_folders_match_the_registry():
    assert C.gen_refs(check=True) == []


def test_planned_dataset_cases_quote_the_bibliography_and_hold_no_data():
    planned = {c.id: c for c in C.CASES if c.status == refkit.STATUS_PLANNED}
    expected = {
        "hadfield-green-roof-dataset": ("10.15131/shef.data.11876736", "CC BY 4.0 (per DataCite)"),
        "usgs-omaha-bioretention-dataset": ("10.5066/P9TS1H1R", "CC0 (per DataCite)"),
        "usgs-madison-permeable-pavement-dataset": ("10.5066/F7RX9B09", "unverified"),
        "breuil-rain-gardens-dataset": ("10.5281/zenodo.17207332", "CC BY 4.0"),
    }
    assert set(planned) == set(expected)
    for cid, (doi, licence) in expected.items():
        case = planned[cid]
        assert case.planned["dataset_doi"] == doi
        assert case.planned["licence"] == licence
        assert literature.REFS[case.sources[0][0]]["doi"] == doi
        folder = C.CASES_DIR / cid
        assert sorted(p.name for p in folder.iterdir()) == ["definition.md", "provenance.yaml"]
        assert case.table is None and not case.parameters
