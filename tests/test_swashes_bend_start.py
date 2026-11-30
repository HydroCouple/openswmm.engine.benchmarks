"""The bend family's 1D decks start wet; its 2D reference deck stays dry.

A dry 1D start against the FIXED outfall stage floods at t=0 under dynamic
wave in both engines (continuity -25..-53 %, Nightly 46282036775), which is a
start-up artifact, not bend loss. The 1D decks therefore start at normal depth
(the outfall stage, since the bed meets the datum at the outlet). The pinned 2D
reference was generated from a dry start and must not change.
"""
from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from suites.analytical.swashes.swasheslib import gen1d, gen2d  # noqa: E402
from suites.analytical.swashes.swasheslib.genrefs import all_cases  # noqa: E402
from suites.analytical.swashes.swasheslib.solvers import BY_ID  # noqa: E402

BENDS = [c for c in all_cases() if c.family == "bends"]


def _section(deck: str, name: str) -> list[list[str]]:
    rows, inside = [], False
    for line in deck.splitlines():
        if line.startswith("["):
            inside = line.strip() == name
        elif inside and line.strip() and not line.startswith(";"):
            rows.append(line.split())
    return rows


def test_every_bend_1d_junction_starts_at_the_outfall_stage():
    assert BENDS
    for case in BENDS:
        deck = gen1d.build_inp(case, BY_ID["1d-dynwave"])
        depths = {float(r[3]) for r in _section(deck, "[JUNCTIONS]")}
        assert depths == {case.downstream.eta}, case.id


def test_virtual_junction_decks_keep_their_regular_ends_wet():
    case = next(c for c in BENDS if c.id == "bend90-swift")
    deck = gen1d.build_inp(case, BY_ID["1d-dynwave-vj"])
    junctions = _section(deck, "[JUNCTIONS]")
    assert [r[0] for r in junctions] == ["N0000"]
    assert float(junctions[0][3]) == case.downstream.eta


def test_the_2d_reference_deck_still_starts_dry():
    for case in BENDS:
        deck = gen2d.build_inp(case, BY_ID["2d-explicit"], "out.h5")
        assert {float(r[4]) for r in _section(deck, "[2D_TRIANGLES]")} == {0.0}, case.id
