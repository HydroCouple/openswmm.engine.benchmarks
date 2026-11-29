#!/usr/bin/env python3
"""Text parsing of the SWMM ``.rpt`` report file.

The universal contract: every SWMM-compatible engine writes this text report,
so scraping it is the ONLY way to grade an arbitrary registered engine. The
openswmm Python binding offers a structured, parse-free path
(``openswmm.engine.get_report_snapshot``) with richer data, but it works for
openswmm alone and requires in-process execution — it is an enrichment, never
the critical path (see plans/BENCHMARK_PLATFORM_PLAN_2026-08-22.md, Appendix A).

Merges the two near-duplicate scrapers previously in
``epaswmm5_qa/core/runner.py`` and ``suites/epa_qa/harness/qalib.py``, and adds
quality continuity + LID performance (Appendix A gaps 4–5).
"""
from __future__ import annotations

import math
import re
from pathlib import Path

# ── scalar scrapes: (regex, key, cast) ─────────────────────────────────────
_SCALARS: list[tuple[str, str, type]] = [
    (r"Average Iterations per Step\s*[:.]*\s*([\d.]+)", "avg_iter", float),
    (r"(?:Percent\s+)?Not Converging\s*[:.]*\s*([\d.]+)", "pct_not_converging", float),
    (r"Average Time Step\s*[:.]*\s*([\d.]+)", "avg_dt", float),
    (r"Minimum Time Step\s*[:.]*\s*([\d.]+)", "min_dt", float),
    (r"Maximum Time Step\s*[:.]*\s*([\d.]+)", "max_dt", float),
    (r"External Inflow\s*\.+\s*([-\d.]+)", "ext_inflow", float),
]

#: Summary tables whose ROW COUNT is the metric. SWMM does not write a
#: sentence like "3 links were surcharged" — it writes a table, or the phrase
#: "No conduits were surcharged." An inherited regex looking for the sentence
#: matched nothing on any real report, silently reporting zero surcharging
#: everywhere.
_TABLES: list[tuple[str, str]] = [
    ("nodes_flooded", "Node Flooding Summary"),
    ("nodes_surcharged", "Node Surcharge Summary"),
    ("conduits_surcharged", "Conduit Surcharge Summary"),
]

#: Continuity tables, by report section heading.
_CONTINUITY: list[tuple[str, str]] = [
    ("Runoff Quantity Continuity", "runoff_err"),
    ("Flow Routing Continuity", "routing_err"),
    ("Groundwater Continuity", "groundwater_err"),
]


#: How C runtimes print a non-finite double: glibc and macOS write ``nan``,
#: ``-nan``, ``inf`` and ``-inf``; the Microsoft runtime writes ``-nan(ind)``
#: and, in older versions, ``1.#IND``, ``1.#INF`` and ``1.#QNAN``.
_NONFINITE = re.compile(
    r"^(?P<sign>[-+]?)(?:(?P<nan>nan(?:\(\w*\))?|1\.#(?:ind|qnan|snan)\d*)"
    r"|(?P<inf>inf(?:inity)?|1\.#inf\d*))$", re.I)


def report_number(token: str) -> float | None:
    """A report's printed number, non-finite spellings included.

    ``None`` when the token is not a number at all, such as the bare ``-``
    SWMM prints for an undefined value. A diverged run prints ``nan`` or
    ``inf`` (``-nan(ind)`` on Windows), which must read as the non-finite
    value it is: dropping it would make a blown-up run look like one that had
    nothing to report.
    """
    try:
        return float(token)
    except ValueError:
        pass
    m = _NONFINITE.match(token)
    if not m:
        return None
    if m.group("nan"):
        return float("nan")
    return float("-inf") if m.group("sign") == "-" else float("inf")


def nonfinite_continuity(parsed: dict) -> list[tuple[str, float]]:
    """The continuity errors in a :func:`parse` result that are not finite.

    A run whose mass balance is ``nan`` or ``inf`` diverged, whatever its exit
    status: its results are not a usable reference for anything.
    """
    found = [(label, parsed[key]) for label, key in _CONTINUITY
             if isinstance(parsed.get(key), float) and not math.isfinite(parsed[key])]
    found += [(f"Quality Routing ({name})", value)
              for name, value in (parsed.get("quality_err") or {}).items()
              if not math.isfinite(value)]
    return found


def parse(path: str | Path) -> dict:
    """Global continuity / stability metrics from a ``.rpt`` (any engine).

    Returns a flat dict; keys are absent when the section is not present, so
    callers must use ``.get()``. Never raises on malformed input.
    """
    out: dict = {}
    path = Path(path)
    if not path.exists():
        return out
    text = path.read_text(encoding="utf-8", errors="replace")

    for label, key in _CONTINUITY:
        m = re.search(re.escape(label)
                      + r".*?Continuity Error \(%\)\s*\.+\s*(\S+)",
                      text, re.S)
        if m:
            # SWMM writes a bare '-' when the value is undefined (e.g. no
            # runoff at all); report_number() returns None for it. Absent is
            # the honest representation; 0.0 would read as "perfect
            # continuity". A non-finite value is kept: it marks a diverged run.
            value = report_number(m.group(1))
            if value is not None:
                out[key] = value

    for pat, key, cast in _SCALARS:
        m = re.search(pat, text, re.S)
        if m:
            try:
                out[key] = cast(m.group(1))
            except ValueError:
                pass

    for key, title in _TABLES:
        n = table_row_count(text, title)
        if n is not None:
            out[key] = n

    m = re.search(r"Highest Flow Instability Indexes(.*?)"
                  r"(?:\n[ \t]*\n[ \t]*\n|\Z)", text, re.S)
    if m:
        body = m.group(1)
        out["links_instability"] = (
            0 if re.search(r"All links are stable", body, re.I)
            else len(re.findall(r"^\s*Link\s+\S+", body, re.M)))

    q = quality_continuity(text)
    if q:
        out["quality_err"] = q
        # A non-finite error must win; max() over a NaN depends on its position.
        bad = [v for v in q.values() if not math.isfinite(v)]
        out["worst_quality_err"] = (abs(bad[0]) if bad
                                    else max(abs(v) for v in q.values()))

    out["errors"] = errors(text)
    out["had_error"] = bool(out["errors"])
    return out


def continuity_rows(text: str) -> dict[tuple[str, str, str], float]:
    """Read continuity rows by table, row label, and pollutant/quantity column.

    Legacy groups several pollutants into columns; v6 repeats a single-column
    table for each pollutant. Use the names above the title so neither layout
    overwrites another species. Retain NaN/Inf as values, not missing rows.
    """
    titles = [title for title, _ in _CONTINUITY] + [
        "Runoff Quality Continuity", "Quality Routing Continuity"]
    lines = text.splitlines()
    rows: dict[tuple[str, str, str], float] = {}
    table = None
    columns: list[str] = []
    for i, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith("****") and i + 1 < len(lines):
            title_line = lines[i + 1].strip()
            title = next((t for t in titles if title_line.startswith(t)), None)
            if title:
                table = title
                columns = stripped.lstrip("*").split() if "Quality" in title else []
                continue
        if not stripped:
            table = None
        if table is None:
            continue
        match = re.match(r"^(\S.*?)\s*\.{3,}\s*(.*?)\s*$", stripped)
        if not match:
            continue
        label = match.group(1).strip()
        # Same initial-water ledger term, different report labels.
        if table == "Runoff Quantity Continuity" and label == "Initial Storage":
            label = "Initial LID Storage"
        for col, token in enumerate(match.group(2).split()):
            value = report_number(token)
            if value is None:
                continue
            name = columns[col] if col < len(columns) else str(col)
            rows[(table, label, name)] = value
    return rows


def quality_continuity(text: str) -> dict[str, float]:
    """Per-pollutant errors, including repeated single-pollutant v6 tables."""
    return {column: value for (table, label, column), value in continuity_rows(text).items()
            if table == "Quality Routing Continuity" and label == "Continuity Error (%)"}


def table_row_count(text: str, title: str) -> int | None:
    """Number of data rows in a named summary table.

    Returns 0 when the section says nothing qualified ("No nodes were
    surcharged."), and None when the section is absent entirely — the two are
    different: absent means the engine did not report it, zero means it did
    and found none.
    """
    m = re.search(re.escape(title) + r"(.*?)(?:\n[ \t]*\n[ \t]*\n|\Z)",
                  text, re.S)
    if not m:
        return None
    body = m.group(1)
    if re.search(r"\bNo\s+\w+\s+(?:were|was)\s+\w+", body, re.I):
        return 0
    rows = 0
    for line in body.splitlines():
        parts = line.split()
        if len(parts) < 3 or set(line.strip()) <= set("-*"):
            continue
        numeric = sum(1 for p in parts[1:] if _is_number(p))
        # a data row is an id followed by mostly numbers; header rows are words
        if numeric >= 2:
            rows += 1
    return rows


def _is_number(token: str) -> bool:
    try:
        float(token)
    except ValueError:
        return False
    return True


def lid_performance(text: str) -> list[dict]:
    """Rows of the LID Performance Summary, if the report contains one.

    Parsed from text because the C API does not expose this table (see
    ``openswmm/engine/_report.py``: "Sections not covered ... LID Performance").
    Columns follow SWMM 5.2+: subcatchment, LID control, then inflow / evap /
    infil / surface-outflow / drain-outflow / initial- and final-storage, all
    as depths in the project's unit system.
    """
    m = re.search(r"LID Performance Summary(.*?)(?:\n\s*\n\s*\*{4,}|\Z)",
                  text, re.S)
    if not m:
        return []
    cols = ["inflow", "evap", "infil", "surface_outflow", "drain_outflow",
            "initial_storage", "final_storage", "continuity_err"]
    rows: list[dict] = []
    for line in m.group(1).splitlines():
        parts = line.split()
        if len(parts) < 4 or set(line.strip()) <= set("-"):
            continue
        nums, labels = [], []
        for p in parts:
            try:
                nums.append(float(p))
            except ValueError:
                if not nums:            # labels precede the numeric columns
                    labels.append(p)
        if len(labels) < 2 or not nums:
            continue
        row = {"subcatchment": labels[0], "lid": " ".join(labels[1:])}
        row.update(dict(zip(cols, nums)))
        rows.append(row)
    return rows


def errors(text: str) -> list[str]:
    """ERROR / WARNING lines the engine emitted, deduplicated in order."""
    seen: dict[str, None] = {}
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("ERROR") or s.startswith("WARNING"):
            seen.setdefault(s[:200], None)
    return list(seen)


if __name__ == "__main__":
    from . import use_utf8_stdio
    use_utf8_stdio()
    import json
    import sys
    print(json.dumps(parse(sys.argv[1]), indent=2))
