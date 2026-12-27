#!/usr/bin/env python3
"""Literature-to-case map for the manual.

Writes ``docs/manual/reference/literature.rst``: one table per domain that
says, for each confirmed reference in ``suites.analytical.literature``,
which suite or case rests on it and what state that case is in.  The new
reference-only cases are read from their registries; the cases the repository
already had are listed in ``EXISTING``, each checked against the citation
its own files carry.

    python -m suites.analytical.litmap            # check the page is current
    python -m suites.analytical.litmap --write    # rewrite it
"""
from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "suites" / "analytical" / "transitions"))

from suites.analytical import literature as L, refkit      # noqa: E402

RST_FILE = REPO_ROOT / "docs" / "manual" / "reference" / "literature.rst"

S_SUITE = "existing suite"
S_CORPUS = "existing corpus cases"
S_REF = "reference + tests, no engine run"
S_PLANNED = "planned, no data"
S_NONE = "no case yet"

#: Domains in the order of the page: (title, case-registry domain names,
#: bibliography keys that belong to the domain whether or not a case cites them).
DOMAINS = [
    ("1D hydraulics", (),
     ["delestre2013", "macdonald1997", "bermudez1994", "dressler1952", "stoker1992",
      "thacker1981", "chow1959", "lighthill1955", "crowder2004", "rossman2006qa",
      "pedersen2021", "pedersen2021data", "blumensaat2026", "blumensaat2026data"]),
    ("Open-channel to pressurized transitions",
     ("open-channel to pressurized transitions",),
     ["wiggert1972", "cunge1964", "capart1997", "trajkovic1999", "vasconcelos2006",
      "vasconcelos2007", "sanders2011", "leon2006", "leon2009", "kerger2011",
      "aureli2015", "sharior2023", "pachaly2020", "vasconcelos2018", "pachaly2022",
      "tijsseling2007", "ghidaoui2005", "rossman2017rm2"]),
    ("2D surface flow and 1D-2D exchange", (),
     ["neelz2013", "neelz2010", "rubinato2017", "alcrudo1993", "sanudo2024",
      "sanudo2024data", "li2022", "li2022data", "naves2020", "naves2020data",
      "parr2010", "carrier2003", "biscarini2016", "valiani2002"]),
    ("Hydrology", ("hydrology",),
     ["woolhiser1967", "morris1980", "henderson1964", "digiammarco1996",
      "greenampt1911", "meinlarson1973", "horton1933", "horton1941",
      "srivastava1991", "rossmanhuber2016rm1"]),
    ("2D groundwater", ("2D groundwater",),
     ["theis1935", "brutsaert1977", "troch2013", "kirkham1958", "vauclin1979",
      "lindstrom1967"]),
    ("Pollutant transport, Eulerian", ("pollutant transport, Eulerian",),
     ["ogata1961", "runkel1996", "leonard1991", "medina1981", "wexler1992",
      "fischer1979", "chapra1997", "rossmanboulos1996", "zalesak1979", "leveque1996",
      "kuzmin2004", "murillo2009", "begnudelli2006", "rossmanhuber2016rm3",
      "sonnenwald2023", "sonnenwald2023data", "guymer2020data", "shucksmith2025",
      "shucksmith2025data", "fagour2024", "fagour2024data"]),
    ("Pollutant transport, Lagrangian particles",
     ("pollutant transport, Lagrangian particles",),
     ["thomson1987", "hunter1993", "visser1997", "ross2004", "grawe2011",
      "spivakovskaya2007", "lange2017", "yang2019", "wu2018", "nordam2023",
      "pedretti2013", "dimou1993"]),
    ("LID", ("LID",),
     ["rossman2010lid", "niazi2017", "rossmansimon2022um", "platz2020", "peng2017",
      "broekhuizen2021", "tu2020", "chu2005", "deville2020data", "stovin2024data",
      "usgsomahadata", "usgsmadisondata", "berthier2025data"]),
    ("Heat transport", ("heat transport",),
     ["martin2018", "bencala1983", "runkel1998", "stallman1965"]),
    ("Multi-species reactions and water age", ("multi-species reactions", "water age"),
     ["hairer1996", "danckwerts1953"]),
    ("Verification practice", (),
     ["wang2008", "brunner2018", "roache2002"]),
]

#: Cases the repository had before the reference-only suites, with the
#: reference their own files cite: key -> ((target, status), ...).
EXISTING: dict[str, tuple] = {
    "delestre2013": (
        ("``analytical/swashes``: the 27 analytic cases", S_SUITE),
        ("``analytical/manufactured``: ``dw-ritter-drybed-strip``", S_SUITE)),
    "macdonald1997": (("``analytical/swashes``: ``macdonald-*`` (10 cases)", S_SUITE),),
    "bermudez1994": (
        ("``analytical/swashes``: ``lake-at-rest-immersed``, ``lake-at-rest-emerged`` "
         "test the property; the cases cite the compilation", S_SUITE),),
    "dressler1952": (("``analytical/swashes``: ``dressler-dry-dam-break``", S_SUITE),),
    "stoker1992": (("``analytical/swashes``: ``stoker-wet-dam-break``", S_SUITE),),
    "thacker1981": (("``analytical/swashes``: ``thacker-planar-1d``, "
                     "``thacker-planar-2d``, ``thacker-radial-2d``", S_SUITE),),
    "lighthill1955": (
        ("``analytical/manufactured``: ``kinwave-step-inflow-rectangular-conduit``, "
         "``kinwave-normal-depth-rect-open``", S_SUITE),),
    "crowder2004": (("``uk_river``; ``corpus/uk-ea-river`` (10 cases)", S_SUITE),),
    "rossman2006qa": (
        ("``corpus/owa-extran`` ``extran1`` to ``extran10``, ``corpus/owa-routing`` "
         "``test1`` to ``test5``, ``corpus/owa-user`` ``user1`` to ``user5`` (21 "
         "models, run in the parity sweep); the ``epa_qa`` suite is a scaffold",
         S_CORPUS),),
    "neelz2013": (("``uk_2d``; ``corpus/uk-ea-2d`` (7 cases)", S_SUITE),),
    "parr2010": (("``bridge_flume``: nine measured runs", S_SUITE),),
    "brunner2018": (("``bridge_flume``: geometry and measurements of section 4.3.9; ``rd52_2d``: set-up of "
                     "sections 4.2.7 and 4.4.1", S_SUITE),),
    "carrier2003": (("``rd52_2d``: ``run-up``", S_SUITE),),
    "biscarini2016": (("``rd52_2d``: ``malpasset``, measured levels and arrival times", S_SUITE),),
    "valiani2002": (("``rd52_2d``: ``malpasset``", S_SUITE),),
    "rubinato2017": (("``coupling``; ``corpus/rubinato-2017``", S_SUITE),),
    "greenampt1911": (
        ("``analytical/manufactured``: ``grnampt-saturated-trajectory``", S_SUITE),),
    "meinlarson1973": (
        ("``analytical/manufactured``: ``grnampt-saturated-trajectory``", S_SUITE),),
    "horton1941": (
        ("``analytical/manufactured``: ``infil-horton-constant-rainfall`` "
         "(cited there as Horton 1940)", S_SUITE),),
    "rossmanhuber2016rm1": (
        ("``analytical/manufactured``: ``groundwater-linearized-recession``", S_SUITE),),
    "rossman2017rm2": (
        ("``analytical/manufactured``: ``kinwave-step-inflow-rectangular-conduit``; "
         "``analytical/transitions``: ``surcharge-cycle``", S_SUITE),),
    "rossmanhuber2016rm3": (
        ("``analytical/manufactured``: ``quality-cstr-first-order-decay``", S_SUITE),),
}

#: What a reference no case cites yet would support (the catalogues' wording).
PURPOSE = {
    "chow1959": "Backwater and gradually varied flow profiles",
    "capart1997": "Sewer pipe experiment with transcritical and pressurizing flow",
    "vasconcelos2007": "Two-component pressure approach compared with other solvers",
    "sanders2011": "Two-component pressure approach at network scale",
    "leon2006": "Finite-volume free-surface transients in sewers",
    "vasconcelos2018": "SWMM accuracy in mixed-flow conditions",
    "neelz2010": "First round of the Environment Agency 2D benchmark",
    "alcrudo1993": "Radial dam break: symmetry and shock capture on 2D meshes",
    "sanudo2024": "Rainfall, surface flow and pipe flow in a full-scale street section",
    "sanudo2024data": "Rainfall, surface flow and pipe flow in a full-scale street section",
    "li2022": "Flow partition and depths in a model urban district",
    "li2022data": "Flow partition and depths in a model urban district",
    "naves2020": "Hydraulics, wash-off and sediment transport in a street section",
    "naves2020data": "Hydraulics, wash-off and sediment transport in a street section",
    "shucksmith2025": "Solute from a surcharging sewer into shallow floodwater",
    "shucksmith2025data": "Solute from a surcharging sewer into shallow floodwater",
    "fagour2024": "Pollutant in a flooded street network, steady flow",
    "fagour2024data": "Pollutant in a flooded street network, steady flow",
    "digiammarco1996": "V-catchment: two planes and a channel, 2D overland routing",
    "horton1933": "Infiltration-capacity concept",
    "srivastava1991": "Transient infiltration to a water table, exponential soil model",
    "pedersen2021": "Bellinge network: about ten years of level, flow, pump and rain data",
    "pedersen2021data": "Bellinge network: about ten years of level, flow, pump and rain data",
    "blumensaat2026": "Fehraltorf network: 2019-2021 rain, flow and level data",
    "blumensaat2026data": "Fehraltorf network: 2019-2021 rain, flow and level data",
    "kuzmin2004": "Rotating Gaussian hill with diffusion",
    "murillo2009": "Conservative multi-component transport in 2D shallow flow",
    "begnudelli2006": "Scalar transport with wetting and drying",
    "sonnenwald2023": "Dye traces in four UK sewer networks",
    "sonnenwald2023data": "Dye traces in four UK sewer networks",
    "guymer2020data": "Concentration profiles across surcharged model manholes",
    "pedretti2013": "Concentration noise where particles are scarce",
    "dimou1993": "Depth-averaged random walk against solutions for a 1D estuary",
    "tu2020": "Unsaturated-zone hydrology in SWMM for green infrastructure",
    "chu2005": "Ponding and infiltration into layered soils under unsteady rain",
    "stovin2024data": "Green roof test bed rainfall and runoff, 2007",
    "wang2008": "Task-committee procedure for verifying and validating free-surface models",
    "roache2002": "Method of manufactured solutions",
}


def new_cases() -> list[tuple[str, object]]:
    """(suite, case) for every reference-only case, in registry order."""
    from translib import litcases
    from suites.analytical.groundwater import cases as gw
    from suites.analytical.transport import cases as tr
    from suites.analytical.hydrology import cases as hy
    from suites.analytical.lid import cases as lid
    from suites.analytical.heat import cases as heat
    from suites.analytical.reactions import cases as rx
    out = []
    for suite, mod in (("analytical/transitions", litcases),
                       ("analytical/groundwater", gw), ("analytical/transport", tr),
                       ("analytical/hydrology", hy), ("analytical/lid", lid),
                       ("analytical/heat", heat), ("analytical/reactions", rx)):
        out += [(suite, c) for c in mod.CASES]
    return out


def uses(key: str, domains: tuple) -> list[tuple[str, str]]:
    """(target, status) pairs for one reference within the given case domains."""
    out = list(EXISTING.get(key, ()))
    by_suite: dict[tuple[str, str], list[str]] = {}
    for suite, case in new_cases():
        if case.domain in domains and key in [k for k, _ in case.sources]:
            status = S_PLANNED if case.status == refkit.STATUS_PLANNED else S_REF
            by_suite.setdefault((suite, status), []).append(case.id)
    for (suite, status), ids in by_suite.items():
        out.append((f"``{suite}``: " + ", ".join(f"``{i}``" for i in ids), status))
    return out


def _identifier(key: str) -> str:
    r = L.REFS[key]
    if r.get("doi"):
        return f"`doi:{r['doi']} <https://doi.org/{r['doi']}>`__"
    bits = [r["number"]] if r.get("number") else []
    if r.get("url"):
        bits.append(f"`link <{r['url']}>`__")
    return ", ".join(bits) or "none recorded"


def _reference(key: str) -> str:
    r = L.REFS[key]
    title = L._title(r)             # a bracketed description where no title
    text = L.short(key)
    if title and title != text:
        text += f". {title}"
    return text + f" [``{key}``]"


def _list_table(header: tuple, widths: tuple, rows: list[tuple]) -> list[str]:
    out = [".. list-table::", "   :header-rows: 1",
           "   :widths: " + " ".join(str(w) for w in widths), ""]
    for row in [header] + rows:
        out.append(f"   * - {row[0]}")
        out += [f"     - {cell}" for cell in row[1:]]
    return out + [""]


def _domain_keys(case_domains: tuple, base: list[str]) -> list[str]:
    keys = list(base)
    for _, case in new_cases():
        if case.domain in case_domains:
            keys += [k for k, _ in case.sources if k not in keys]
    return keys


def rst() -> str:
    cases = new_cases()
    n_ref = sum(c.status == refkit.STATUS_REFERENCE for _, c in cases)
    n_plan = sum(c.status == refkit.STATUS_PLANNED for _, c in cases)
    n_lookup = sum(r.get("note", "").startswith(L._DOI_LOOKUP) for r in L.REFS.values())
    n_lookup = {6: "Six"}.get(n_lookup, str(n_lookup))
    out = [
        "========================",
        "Literature and the cases",
        "========================",
        "",
        ".. GENERATED by suites/analytical/litmap.py; edit that file or",
        "   suites/analytical/literature.py, then run",
        "   ``python -m suites.analytical.litmap --write``.",
        "",
        "Which published solution, benchmark report or open dataset each suite and",
        "case rests on. The bibliography is :download:`literature.bib`",
        f"({len(L.REFS)} entries); the key in square brackets after each reference is",
        "its BibTeX key.",
        "",
        "Every reference here was taken from literature catalogues compiled on",
        "2026-12-22, and only where the catalogue opened the bibliographic record",
        "(Crossref, DataCite, Zenodo, figshare, or the page or PDF itself). An opened",
        "record confirms authors, year, title, venue and identifier. It does not",
        "confirm that a formula appears in the paper: each case's ``definition.md``",
        "says where its formulas come from and which were derived for the case.",
        "Authors are listed as the catalogues recorded them. Dataset licences are",
        "quoted from the catalogues; ``unverified`` means the catalogue states none.",
        "A title in square brackets is a description: the catalogue did not record",
        "the record's own title.",
        "",
        f"{n_lookup} references, for the heat, reaction and water-age cases, are not from",
        "the catalogues: their records were opened by DOI on the same day, and their",
        "notes in the bibliography say so. None of those papers was read; the cases",
        "cite them for the lineage the engine's manual gives or as background, and",
        "derive their own formulas.",
        "",
        "Status of a case:",
        "",
        f"``{S_SUITE}``",
        "   The case was in the repository before this page and is graded by its",
        "   suite (:doc:`../suites`).",
        f"``{S_CORPUS}``",
        "   The models are in the corpus; no suite compares them with the reference.",
        f"``{S_REF}``",
        f"   One of the {n_ref} cases added with this page: a definition, provenance",
        "   and a reference table generated by pure Python, with unit tests of the",
        "   generator. No engine has been run on any of them, and their suites",
        "   report them as ``SKIP``.",
        f"``{S_PLANNED}``",
        f"   One of the {n_plan} cases that have a definition and provenance only.",
        "   The measurements are not in the repository and no number was invented",
        "   for them.",
        f"``{S_NONE}``",
        "   The reference is confirmed and belongs to the domain, but nothing in the",
        "   repository uses it.",
        "",
    ]
    for title, case_domains, base in DOMAINS:
        keys = _domain_keys(case_domains, base)
        papers = [k for k in keys if L.REFS[k]["kind"] != "dataset"]
        data = [k for k in keys if L.REFS[k]["kind"] == "dataset"]
        out += [title, "=" * len(title), ""]
        rows = []
        for k in papers:
            u = uses(k, case_domains)
            if u:
                rows.append((_reference(k), _identifier(k),
                             "; ".join(t for t, _ in u),
                             "; ".join(dict.fromkeys(s for _, s in u))))
            else:
                rows.append((_reference(k), _identifier(k), PURPOSE[k], S_NONE))
        out += _list_table(("Reference", "Identifier", "Suite and case, or subject",
                            "Status"), (34, 20, 30, 16), rows)
        if data:
            out += ["Open datasets:", ""]
            rows = []
            for k in data:
                u = uses(k, case_domains)
                rows.append((_reference(k), _identifier(k), L.REFS[k]["licence"],
                             "; ".join(t for t, _ in u) if u else PURPOSE[k],
                             "; ".join(dict.fromkeys(s for _, s in u)) if u else S_NONE))
            out += _list_table(("Dataset", "DOI", "Licence", "Case, or subject",
                                "Status"), (28, 18, 16, 24, 14), rows)
    out += [
        "Suites without a catalogued reference",
        "=====================================",
        "",
        "``analytical/hydraulic_jumps`` (jump conditions), ``analytical/momentum2d``",
        "and ``quality/reactions`` derive their references in their own READMEs; the",
        "catalogues hold no confirmed record for them. Nor do they for the bump cases",
        "and the dry-bed dam break of ``analytical/swashes`` or the pseudo-2D",
        "(``p2d-*``) cases, which cite the compilation of Delestre et al. (2013)",
        "alone, or for the reference cited by ``analytical/transitions``",
        "``rapid-fill`` (see the next table).",
        "",
        "To confirm",
        "==========",
        "",
        "References the catalogues list from a search snippet only, or could not",
        "confirm, and references named by a case whose record was looked for and not",
        "confirmed. They are not in the bibliography and no case cites them as",
        "established.",
        "",
    ]
    out += _list_table(("Reference as the catalogue gives it", "Would support",
                        "Catalogue status"), (42, 36, 22),
                       [tuple(t) for t in L.TO_CONFIRM])
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    text = rst()
    if "--write" in argv:
        with open(RST_FILE, "w", newline="", encoding="utf-8") as fh:
            fh.write(text)
        print(f"wrote {RST_FILE}")
        return 0
    current = RST_FILE.read_text(encoding="utf-8") if RST_FILE.exists() else ""
    if current != text:
        print(f"{RST_FILE} is out of date; run with --write", file=sys.stderr)
        return 1
    print(f"{RST_FILE} is current")
    return 0


if __name__ == "__main__":
    sys.exit(main())
