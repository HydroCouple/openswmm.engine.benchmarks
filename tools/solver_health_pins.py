#!/usr/bin/env python3
"""Regenerate the solver-health pin files from sweep score files.

    python tools/solver_health_pins.py SCORES [SCORES ...] [--out DIR] [--dry-run]
                                       [--allow-raise ISSUE]

SCORES are scores_nightly.json files or folders holding them, all from ONE
platform and ONE engine commit (every shard of one nightly run). One file is
written per engine, `<Platform>-<engine>.csv` (default
data/solver_health_pins/), with one row per dynamic-wave case that has a half
over its ceiling (see harness/solver_health.py): the case's measured
`pct_not_converging` and `continuity_err`.

Where the two engines disagree on a half by more than its tolerance, both
engines are pinned at the better (lower) value, so one engine's deviation is
never grandfathered. An engine with its own `solver_health` expected-fail entry
for the case (an entry naming that engine, not '*') is pinned at its own
measured value instead: its failure is already declared and tracked.

The pin file is data, reviewed like code. The script prints every pin that
was added, removed, lowered or raised against the file on disk. A pinned case
with no figure in SCORES (not run, or timed out) keeps its pin. The script refuses to
raise a pin, or to add a pin to a pin file that already exists (a case that
regressed past its ceiling shows up as an added pin), unless --allow-raise ISSUE
names the issue that justifies it. The issue is written into the file as a
`# <case>: <issue>` comment line. Seeding a new pin file needs no issue.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from harness import corpus, solver_health as sh  # noqa: E402


def collect(paths: list[Path]) -> tuple[str, str, dict]:
    """(platform, engine_sha, {engine: {case: [nc, ce]}}) from the score files."""
    files = []
    for p in paths:
        files += sorted(p.rglob("scores_nightly.json")) if p.is_dir() else [p]
    platforms, shas, runs = set(), set(), {}
    for f in files:
        env = json.loads(f.read_text(encoding="utf-8"))
        platforms.add(env.get("platform"))
        shas.add(env.get("engine_sha"))
        for c in env.get("cells", []):
            if "solver" not in c or c.get("verdict") == "ERROR":
                continue
            nc, ce = c.get("pct_not_converging"), c.get("continuity_err")
            if sh._finite(nc) and sh._finite(ce):
                runs.setdefault(c["solver"], {})[c["case"]] = [nc, ce]
    if len(platforms) != 1 or len(shas) != 1:
        sys.exit(f"score files must be one platform and one engine commit; "
                 f"got platforms {sorted(map(str, platforms))}, commits {sorted(map(str, shas))}")
    return platforms.pop(), shas.pop(), runs


def build(runs: dict, cases: dict) -> dict:
    """{engine: {case: (nc, ce)}} of the cases that need a pin."""
    out = {eng: {} for eng in runs}
    for case_id in sorted({c for r in runs.values() for c in r}):
        case = cases.get(case_id)
        if (case is None or not sh.is_dynwave(case.meta, case.tags)
                or sh.report_only(case.meta)):
            continue
        vals = {eng: list(r[case_id]) for eng, r in runs.items() if case_id in r}
        own = {eng for eng in vals
               if (sh.health_xfail(case.meta, eng) or {}).get("engine", "*") == eng}
        shared = {eng: v for eng, v in vals.items() if eng not in own}
        for i, tol in enumerate((sh.TOL_NC, sh.TOL_CE)):
            mags = [abs(v[i]) for v in shared.values()]
            if len(mags) > 1 and max(mags) - min(mags) > tol + sh._EPS:
                best = min(shared.values(), key=lambda v: abs(v[i]))[i]
                for v in shared.values():
                    v[i] = best
        for eng, v in vals.items():
            ex = sh.exempt_halves(case.tags, sh.health_xfail(case.meta, eng))
            ceiling_ce = sh.continuity_ceiling(case.meta)
            over = (not ex[0] and v[0] > sh.CEILING_NC + sh._EPS) or \
                   (not ex[1] and abs(v[1]) > ceiling_ce + sh._EPS)
            if over:
                out[eng][case_id] = (v[0], v[1])
    return out


def issue_notes(path: Path) -> dict:
    """{case: issue} from the `# <case>: <issue>` comment lines of a pin file."""
    if not path.exists():
        return {}
    found = (re.match(r"# (\S+): (.+)$", ln) for ln in path.read_text(encoding="utf-8").splitlines())
    return {m.group(1): m.group(2) for m in found if m}


def write(path: Path, platform: str, engine: str, sha: str, pins: dict,
          notes: dict | None = None) -> None:
    lines = [f"# solver-health pins: {platform} {engine}, engine commit {sha}",
             "# regenerate with tools/solver_health_pins.py; see harness/solver_health.py",
             *(f"# {c}: {i}" for c, i in sorted((notes or {}).items()) if c in pins),
             ",".join(sh.PIN_FIELDS)]
    lines += [f"{c},{nc!r},{ce!r}" for c, (nc, ce) in sorted(pins.items())]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def diff(old: dict | None, new: dict) -> list[tuple[str, str, str]]:
    """(kind, case, text) for every pin that moved against the file on disk."""
    old = old or {}
    rows = [("added", c, f"nc {v[0]:g}, ce {v[1]:g}") for c, v in new.items() if c not in old]
    rows += [("removed", c, f"nc {v[0]:g}, ce {v[1]:g}") for c, v in old.items() if c not in new]
    for c in new.keys() & old.keys():
        n, o = new[c], (old[c][0], old[c][1])
        if any(not math.isclose(abs(a), abs(b), abs_tol=1e-9) for a, b in zip(n, o)):
            raised = any(abs(a) > abs(b) + 1e-9 for a, b in zip(n, o))
            rows.append(("raised" if raised else "lowered", c,
                         f"nc {o[0]:g} -> {n[0]:g}, ce {o[1]:g} -> {n[1]:g}"))
    return sorted(rows, key=lambda r: (r[0], r[1]))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("scores", nargs="+", type=Path)
    ap.add_argument("--out", type=Path, default=sh.PIN_DIR)
    ap.add_argument("--dry-run", action="store_true", help="report the changes, write nothing")
    ap.add_argument("--allow-raise", metavar="ISSUE",
                    help="issue number that justifies raising or adding pins to an existing file")
    args = ap.parse_args(argv)

    platform, sha, runs = collect(args.scores)
    cases = {c.id: c for c in corpus.load()}
    new = build(runs, cases)
    status = 0
    for eng, pins in sorted(new.items()):
        path = sh.pin_path(platform, eng, args.out)
        old = sh.load_pins(platform, eng, args.out)
        # No figure is not a healthy figure: a case that did not run (or timed out)
        # keeps its pin until a night measures it.
        kept = {c: v for c, v in (old or {}).items()
                if c in cases and c not in runs[eng] and not sh.report_only(cases[c].meta)}
        pins.update(kept)
        changes = diff(old, pins)
        print(f"{path.name}: {len(pins)} pins, {len(changes)} changed")
        for case in sorted(kept):
            print(f"  kept     {case}: no figure in these scores")
        for kind, case, text in changes:
            print(f"  {kind:8s} {case}: {text}")
        # An added pin in an existing file is a regression grandfathered, like a raise.
        guarded = {"raised", "added"} if old is not None else {"raised"}
        needs_issue = [c for k, c, _t in changes if k in guarded]
        if needs_issue and not args.allow_raise:
            print("  refused: raising or adding a pin to an existing file needs "
                  "--allow-raise ISSUE", file=sys.stderr)
            status = 1
            continue
        if not args.dry_run:
            notes = issue_notes(path)
            notes.update({c: args.allow_raise for c in needs_issue})
            write(path, platform, eng, sha, pins, notes)
    return status


if __name__ == "__main__":
    sys.exit(main())
