"""Write (or --check) the corpus seed cases of the Sheffield rig extension.

The suite (sheffield.py) generates every run it needs; the corpus keeps a few
seeds with metadata and provenance so the data and one runnable deck per
dataset are discoverable:

  corpus/martins-2017/martins-2017-flume-t01, -t05, -t10     0.1 m mesh
  corpus/coudlabs-uos-001/coudlabs-uos-001-ng-nsf-14         heads as given
  corpus/rubinato-2017/rubinato-2017-flume-unsteady-measured test T9

The reference tables are written by the collections' reduce scripts, not here.

usage: python suites/coupling/sheffield_corpus.py [--check]
"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sheffield as s

DATE = "2026-12-17"
TOL = "tolerances:\n  gate: report\n  continuity_warn_pct: 0.5\n  continuity_fail_pct: 2\n"


def meta(case_id, title, tags, source, files, notes, size="L"):
    return (f"id: {case_id}\ntitle: \"{title}\"\ntags: [{', '.join(tags)}]\nunits: SI\nrouting: DYNWAVE\n"
            f"size_class: {size}\nruntime_class: fast\ntiers: [weekly]\nreference:\n  class: observed\n"
            f"  source: {source}\n  files: [{', '.join(files)}]\n{TOL}notes: >\n  {notes}\n")


def prov(source, citation, doi, url, modifications, notes):
    return (f"source: {source}\ncitation: \"{citation}\"\ndoi: {doi}\nurl: {url}\nlicense: CC-BY-4.0\n"
            f"contributed_by: OpenSWMM benchmarking programme\ndate_added: \"{DATE}\"\noriginal_units: SI\n"
            f"modifications: >\n  {modifications}\nnotes: >\n  {notes}\n")


def planned() -> dict[Path, bytes]:
    files: dict[Path, str] = {}
    tags = ["2d", "dual_drainage", "hydraulics", "dynamic_wave", "finite_volume_2d", "physical_model", "calibration"]

    m = s.load(s.MARTINS / "_tools/make_decks.py", "martins_decks")
    tests = m.read_tests()
    for n in (1, 5, 10):
        t = tests[n - 1]
        case = s.MARTINS / f"martins-2017-flume-t{n:02d}"
        deck, _ = m.deck(float(t["q1_lps"]) / 1000, float(t["qe_lps"]) / 1000, 0.1,
                         title=f"Martins et al. (2017) flume, steady test {n}, Qe {float(t['qe_lps']):.2f} l/s imposed, 0.1 m cells")
        files[case / "model.inp"] = deck
        files[case / "metadata.yaml"] = meta(
            case.name, f"Martins 2017 surcharging manhole, test {n}: depths at six gauges", tags,
            "martins2017_supplementary", ["reference/steady_tests.csv"],
            "Surface depths at six transducers round a surcharging lidless manhole; the surcharge is imposed, "
            "so only the surface depths are a prediction. Manhole position along the flume is a digitized "
            "estimate (1.5 m below the inlet weir). Scored by suites/coupling/sheffield_report.py; fit is report-only.")
        files[case / "provenance.yaml"] = prov(
            "Original deck; measurements from the supplementary data of Martins et al. (2017), Urban Water Journal 14(9), 892-899.",
            "Martins, R., Kesserwani, G., Rubinato, M., Lee, S., Leandro, J., Djordjevic, S., and Shucksmith, J. D. (2017). "
            "Validation of 2D shock capturing flood models around a surcharging manhole.",
            "10.1080/1573062X.2017.1279193", "https://doi.org/10.6084/m9.figshare.4738003.v1",
            "reference/steady_tests.csv holds per-test means, standard deviations and quartiles computed from the "
            "published 2 Hz series by _tools/reduce_reference.py; the series themselves are fetched by _tools/fetch_data.py.",
            "Data and article are CC-BY-4.0; the deck is original work (CC0-1.0). Manning n 0.011 is the paper's handbook value, not a measurement.")

    r = s.load(s.RUBINATO / "_tools/make_decks.py", "rubinato_decks")
    run = next(x for x in s.coudlabs_runs() if x["name"].startswith("coudlabs-NG_14_NSF-asgiven"))
    case = s.COUDLABS / "coudlabs-uos-001-ng-nsf-14"
    files[case / "model.inp"] = run["deck"]
    files[case / "metadata.yaml"] = meta(
        case.name, "Co-UDlabs UOS_001 no-grate test 14, sewer to dry surface", tags,
        "coudlabs_uos_001", ["reference/no_grate_tests.csv", "reference/all_tests.csv"],
        "Measured sewer inflow and upstream pipe head imposed (the Rubinato flume generator's arrangement); the "
        "exchange is the prediction. The datum of the pipe heads is not stated by the source; this seed uses them as given. "
        "Scored by suites/coupling/sheffield_report.py; fit is report-only.")
    files[case / "provenance.yaml"] = prov(
        "Original deck; measurements from Co-UDlabs dataset CoUDlabs_WP8_T811_UOS_001 (University of Sheffield).",
        "Brazier, K., Shucksmith, J., and Nichols, A. (2024). CoUDlabs_WP8_T811_UOS_001. Investigating geometrical effects on "
        "hydraulic energy losses during sewer to surface flow interactions during urban floods. Zenodo.",
        "10.5281/zenodo.10683906", "https://zenodo.org/records/10683906",
        "reference/*.csv are the source's time averages re-tabulated by _tools/reduce_reference.py with Qe = Q3 - Q4 added; "
        "placeholder values (0.1) in the no-surface-flow sheets are left empty.",
        "Dataset is CC-BY-4.0; the deck is original work (CC0-1.0). Only the no-grate geometry is modelled.")

    run = next(x for x in s.unsteady_runs() if x["name"] == "rubinato-unsteady-T9-h0200-dt0500")
    case = s.RUBINATO / "rubinato-2017-flume-unsteady-measured"
    files[case / "model.inp"] = run["deck"]
    refs = ["reference/steady_measured_means.csv"] + [f"reference/unsteady_T{n}.csv" for n in range(1, 10)] + ["reference/rig_geometry.yaml"]
    files[case / "metadata.yaml"] = meta(
        case.name, "Rubinato 2017 unsteady test T9 replayed from the measured sewer inflow and head", tags,
        "rubinato2017_zenodo_1434156", refs,
        "Measured Q3(t) and sewer head h_p(t) drive the deck after 120 s of spin-up; the exchange is the prediction, "
        "compared with the measured Q3 - Q4, which the authors call an illustrative indication of the exchange because "
        "the stored volume varies during a test. Central manhole assumed, as in the steady decks. "
        "Scored by suites/coupling/sheffield_report.py; fit is report-only.")
    files[case / "provenance.yaml"] = prov(
        "Original deck; measurements from the experimental datasets of Rubinato et al. (2017), Journal of Hydrology 552, 421-432 (Zenodo record 1434156).",
        "Rubinato, M., Martins, R., Kesserwani, G., Leandro, J., Djordjevic, S., and Shucksmith, J. (2017). Experimental "
        "calibration and validation of sewer/surface flow exchange equations in steady and unsteady flow conditions.",
        "10.1016/j.jhydrol.2017.06.024", "https://zenodo.org/records/1434156",
        "reference/unsteady_T*.csv are 1 s block means of the published 20 Hz series and steady_measured_means.csv the "
        "per-test means, both by _tools/reduce_measured.py; the raw workbooks are fetched by _tools/fetch_measured.py.",
        "Dataset and article are CC-BY-4.0; the deck is original work (CC0-1.0).")
    out = {p: t.encode() for p, t in files.items()}
    out[case / "reference/rig_geometry.yaml"] = (s.RUBINATO / "rubinato-2017-flume-steady-s1/reference/rig_geometry.yaml").read_bytes()
    src = s.MARTINS / "martins-2017-flume-t01/reference/steady_tests.csv"
    for n in (5, 10):
        out[s.MARTINS / f"martins-2017-flume-t{n:02d}/reference/steady_tests.csv"] = src.read_bytes()
    return out


def main(argv=None) -> int:
    check = "--check" in (argv or sys.argv[1:])
    drift = 0
    for path, content in planned().items():
        if path.exists() and path.read_bytes() == content:
            continue
        drift += 1
        if check:
            print("differs:", path.relative_to(s.REPO_ROOT))
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        print("wrote", path.relative_to(s.REPO_ROOT))
    return 1 if (check and drift) else 0


if __name__ == "__main__":
    sys.exit(main())
