"""The bibliography, the literature map and the reference-only suites agree.

Citations are typed once (suites/analytical/literature.py) and everything
else is written from them, so these tests are mostly "is the committed file
what the generator produces", plus the rules the reference-only cases keep:
no engine verdict, no data in a planned case, no unconfirmed reference cited.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "suites" / "analytical" / "transitions"))

from harness import suites as registry                          # noqa: E402
from suites.analytical import literature as L, litmap, refkit   # noqa: E402

ANALYTICAL = REPO_ROOT / "suites" / "analytical"
NEW_SUITES = ("groundwater", "transport", "hydrology", "lid", "heat", "reactions")


def _registry(name):
    if name == "transitions":
        from translib import litcases
        return litcases
    return __import__(f"suites.analytical.{name}.cases", fromlist=["cases"])


def _cases_dir(name):
    return ANALYTICAL / name / "cases"


ALL = ("transitions",) + NEW_SUITES


# ── bibliography ────────────────────────────────────────────────────────────
def test_bibtex_file_is_current_and_has_one_entry_per_reference():
    text = L.BIB_FILE.read_text(encoding="utf-8")
    assert text == L.bibtex()
    keys = re.findall(r"^@\w+\{([^,]+),", text, flags=re.M)
    assert keys == list(L.REFS)
    assert text.count("{") == text.count("}")


def test_every_reference_was_opened_and_has_an_identifier():
    for key, r in L.REFS.items():
        assert "opened" in r["check"], key
        if r["kind"] != "book":            # two books are known by a review record
            assert r.get("doi") or r.get("url"), key
        if r["kind"] == "dataset":
            assert r.get("licence"), key       # 'unverified' where none is stated
    assert L.REFS["usgsmadisondata"]["licence"] == "unverified"


def test_dois_are_unique_and_well_formed():
    dois = [r["doi"] for r in L.REFS.values() if r.get("doi")]
    assert len(dois) == len(set(d.lower() for d in dois))
    assert all(re.match(r"^10\.\d{4,9}/\S+$", d) for d in dois)


def test_to_confirm_entries_are_not_in_the_bibliography():
    assert all(len(t) == 3 and all(t) for t in L.TO_CONFIRM)
    titles = " ".join(r.get("title", "") for r in L.REFS.values())
    for needle in ("Die Fortpflanzung der Wasserwellen", "Conduction of Heat",
                   "Chemical Reaction Engineering", "Dynamic Hydrology"):
        assert needle not in titles


def test_literature_page_is_current_and_covers_every_reference():
    text = litmap.RST_FILE.read_text(encoding="utf-8")
    assert text == litmap.rst()
    for key in L.REFS:
        assert f"[``{key}``]" in text, key
    for suite, case in litmap.new_cases():
        assert f"``{case.id}``" in text, case.id
    index = (REPO_ROOT / "docs" / "manual" / "reference" / "index.rst").read_text(encoding="utf-8")
    assert re.search(r"^   literature$", index, flags=re.M)


def test_literature_page_quotes_dataset_licences_from_the_bibliography():
    text = litmap.RST_FILE.read_text(encoding="utf-8")
    for key, r in L.REFS.items():
        if r["kind"] == "dataset":
            block = text.split(f"[``{key}``]", 1)[1].split("   * - ", 1)[0]
            assert f"     - {r['licence']}\n" in block, key


def test_existing_case_map_names_things_that_exist():
    for key, uses in litmap.EXISTING.items():
        assert key in L.REFS
        for target, _status in uses:
            for name in re.findall(r"``([a-z0-9_/.*-]+)``", target):
                if "/" in name and not name.startswith("corpus/"):
                    assert name in registry.list_suites(), name
                elif name.startswith("corpus/"):
                    assert (REPO_ROOT / name).is_dir(), name


# ── the reference-only cases ────────────────────────────────────────────────
@pytest.mark.parametrize("name", ALL)
def test_case_registry_is_consistent(name):
    mod = _registry(name)
    ids = [c.id for c in mod.CASES]
    assert len(ids) == len(set(ids))
    for c in mod.CASES:
        assert re.fullmatch(r"[A-Za-z0-9]+(-[A-Za-z0-9]+)*", c.id)
        assert c.sources, c.id
        for key, role in c.sources:
            assert key in L.REFS and role, (c.id, key)
        assert c.statement.strip() and c.model.strip() and c.measured and c.metric
        folder = _cases_dir(name) / c.id
        files = sorted(p.name for p in folder.iterdir())
        if c.status == refkit.STATUS_PLANNED:
            assert files == ["definition.md", "provenance.yaml"], c.id
            assert c.table is None and not c.formulas and not c.parameters, c.id
            assert set(c.tolerance) <= {"gate", "basis"}, c.id     # no numeric limit
            assert c.planned, c.id
        else:
            assert c.status == refkit.STATUS_REFERENCE
            assert files == ["definition.md", "provenance.yaml", "reference.csv"], c.id
            assert c.formulas and c.table is not None, c.id
            assert all(f.origin.strip() for f in c.formulas), c.id
            assert "basis" in c.tolerance, c.id


@pytest.mark.parametrize("name", ALL)
def test_committed_case_files_are_current(name):
    assert _registry(name).gen_refs(check=True) == []


@pytest.mark.parametrize("name", ALL)
def test_case_files_state_their_engine_runs_and_cite_only_the_bibliography(name):
    mod = _registry(name)
    known = {r["doi"].lower() for r in L.REFS.values() if r.get("doi")}
    for c in mod.CASES:
        folder = _cases_dir(name) / c.id
        prov = yaml.safe_load((folder / "provenance.yaml").read_text(encoding="utf-8"))
        assert prov["status"] == c.status
        if c.engine_run:
            assert prov["engine_runs"].startswith(f"first run {c.engine_run}")
            assert (ANALYTICAL / name / "ENGINE_RUN_REPORT.md").exists(), c.id
        else:
            assert prov["engine_runs"] == "none"
        sources = prov["attribution"]["sources"]
        assert [s["key"] for s in sources] == [k for k, _ in c.sources]
        for s in sources:
            assert s["citation"] == L.cite(s["key"])
            assert s.get("doi") == L.REFS[s["key"]].get("doi")
        definition = (folder / "definition.md").read_text(encoding="utf-8")
        if c.engine_run:
            assert "first run on an engine" in definition and \
                "tolerances are still proposals" in definition, c.id
        else:
            assert "not been run against any engine" in definition or \
                "Status: planned" in definition, c.id
        for doi in re.findall(r"doi:(10\.\S+)", definition):
            # some DOIs end in ')': accept the token with or without the
            # punctuation that follows it in the sentence
            forms = {doi.lower(), doi.rstrip(".,;*").lower(), doi.rstrip(".,;*)").lower()}
            assert forms & known, (c.id, doi)


def test_counts_by_domain_and_status():
    count = {}
    for _suite, c in litmap.new_cases():
        count[(c.domain, c.status)] = count.get((c.domain, c.status), 0) + 1
    assert count == {
        ("open-channel to pressurized transitions", "reference"): 7,
        ("open-channel to pressurized transitions", "planned"): 2,
        ("2D groundwater", "reference"): 6,
        ("2D groundwater", "planned"): 1,
        ("pollutant transport, Eulerian", "reference"): 8,
        ("pollutant transport, Lagrangian particles", "reference"): 4,
        ("hydrology", "reference"): 3,
        ("LID", "reference"): 3,
        ("LID", "planned"): 4,
        ("heat transport", "reference"): 4,
        ("heat transport", "planned"): 1,
        ("multi-species reactions", "reference"): 2,
        ("water age", "reference"): 2,
    }


@pytest.mark.parametrize("name", NEW_SUITES)
def test_suite_is_discovered_and_never_reports_a_pass(name):
    suite = f"analytical/{name}"
    assert suite in registry.list_suites()
    source = (ANALYTICAL / name / "suite.py").read_text(encoding="utf-8")
    assert 'REFERENCE_CLASS = "analytic"' in source
    mod = _registry(name)
    cells = refkit.cells(mod.CASES_DIR, mod.CASES, suite, mod.GENERATOR)
    assert len(cells) == len(mod.CASES)
    assert {c["verdict"] for c in cells} == {"SKIP"}
    for cell, case in zip(cells, mod.CASES):
        assert cell["case"] == case.id and cell["solver"] == "reference-only"
        planned = case.status == refkit.STATUS_PLANNED
        assert cell["reference_class"] == ("observed" if planned else "analytic")


def test_a_stale_case_file_is_an_error_not_a_skip(tmp_path):
    from suites.analytical.hydrology import cases as hy
    refkit.write(tmp_path, hy.CASES, "analytical/hydrology", hy.GENERATOR)
    target = tmp_path / hy.CASES[0].id / "reference.csv"
    lines = target.read_text(encoding="utf-8").splitlines()
    row = lines[-1].split(",")
    row[-1] = repr(float(row[-1]) * 1.001 + 1e-6)
    target.write_text("\n".join(lines[:-1] + [",".join(row)]) + "\n", encoding="utf-8")
    cells = refkit.cells(tmp_path, hy.CASES, "analytical/hydrology", hy.GENERATOR)
    assert [c["verdict"] for c in cells] == ["ERROR"] + ["SKIP"] * (len(hy.CASES) - 1)


def test_transitions_literature_cases_are_for_the_suites_solver_columns():
    from translib import litcases, solvers
    ids = [s.id for s in solvers.SOLVERS]
    assert {"dw-legacy", "dw", "dw-slot", "fv"} <= set(ids)
    for c in litcases.CASES:
        assert set(c.solvers) <= set(ids) and c.solvers, c.id
    existing = {"rapid-fill", "surcharge-cycle", "inverted-siphon"}
    assert not existing & {c.id for c in litcases.CASES}


@pytest.mark.parametrize("name", ALL)
def test_readme_case_table_is_current(name):
    readme = (ANALYTICAL / name / "README.md").read_text(encoding="utf-8")
    assert refkit.readme_table(_registry(name).CASES) in readme
    assert "run against an engine" in readme


# ── provenance of the cases the repository already had ──────────────────────
def test_swashes_provenance_matches_its_generator_and_the_bibliography(tmp_path, monkeypatch):
    from suites.analytical.swashes.swasheslib import config, genrefs
    real = config.CASES_DIR
    monkeypatch.setattr(config, "CASES_DIR", tmp_path)
    n = 0
    for case in genrefs.all_cases():
        if getattr(case, "ref_source", "analytic") == "2d":
            continue
        genrefs.write_provenance(case)
        committed = (real / case.id / "provenance.yaml").read_text(encoding="utf-8")
        assert committed == (tmp_path / case.id / "provenance.yaml").read_text(encoding="utf-8")
        source = yaml.safe_load(committed)["source"]
        assert source["doi"] == L.REFS["delestre2013"]["doi"]
        assert L.REFS["delestre2013"]["title"] in source["citation"]
        if "underlying" in source:
            assert source["underlying"]["doi"] in {r.get("doi") for r in L.REFS.values()}
        n += 1
    assert n == 27
    by_prefix = {p: doi for p, _c, doi in genrefs.UNDERLYING}
    assert by_prefix == {"macdonald-": L.REFS["macdonald1997"]["doi"],
                         "thacker-": L.REFS["thacker1981"]["doi"],
                         "dressler-": L.REFS["dressler1952"]["doi"],
                         "stoker-": L.REFS["stoker1992"]["doi"]}


def _prov(path):
    return yaml.safe_load((REPO_ROOT / path / "provenance.yaml").read_text(encoding="utf-8"))


def test_uk_benchmark_cases_cite_the_reports_in_full():
    two_d = sorted((REPO_ROOT / "corpus" / "uk-ea-2d").glob("*/provenance.yaml"))
    river = sorted((REPO_ROOT / "corpus" / "uk-ea-river").glob("*/provenance.yaml"))
    assert len(two_d) == 7 and len(river) == 10
    for p in two_d:
        d = yaml.safe_load(p.read_text(encoding="utf-8"))
        assert L.REFS["neelz2013"]["title"] in d["citation"] and "SC120002" in d["citation"]
        assert d["url"] == L.REFS["neelz2013"]["url"] and d["license"] == "unverified"
    for p in river:
        d = yaml.safe_load(p.read_text(encoding="utf-8"))
        assert L.REFS["crowder2004"]["title"] in d["citation"] and "W5-105/TR1" in d["citation"]
        assert d["url"] == L.REFS["crowder2004"]["url"] and d["license"] == "unverified"


def test_epa_qa_models_cite_the_qa_report():
    models = (["owa-extran/extran%s" % s for s in "1 2 3 4 5 6 7 8a 8b 9 10".split()]
              + ["owa-routing/test%d" % i for i in range(1, 6)]
              + ["owa-user/user%d" % i for i in range(1, 6)])
    r = L.REFS["rossman2006qa"]
    for m in models:
        d = _prov(Path("corpus") / m)
        assert r["title"] in d["citation"] and r["number"] in d["citation"], m
        assert d["url"] == r["url"] and d["license"] == "public-domain", m


def test_no_attribution_text_in_the_new_files():
    roots = [ANALYTICAL / n for n in NEW_SUITES] + [
        ANALYTICAL / "literature.py", ANALYTICAL / "refkit.py", ANALYTICAL / "litmap.py",
        L.BIB_FILE, litmap.RST_FILE]
    banned = "co-authored" + "-by"
    for root in roots:
        files = [root] if root.is_file() else [p for p in root.rglob("*") if p.is_file()
                                               and "__pycache__" not in p.parts]
        for f in files:
            assert banned not in f.read_text(encoding="utf-8").lower(), f
