#!/usr/bin/env python3
"""Bibliography behind the analytical and validation cases.

One registry, three consumers: each generated ``provenance.yaml`` quotes the
citation and DOI from here, ``docs/manual/reference/literature.bib`` is written
from here, and the literature-to-case map in the manual is built from here
(``suites/analytical/litmap.py``).  A DOI is typed once.

Every entry was taken from the literature catalogues of 2026-12-22 and carries
the tag the catalogue gave it (``check``).  Only entries whose bibliographic
record was opened (Crossref, DataCite, Zenodo, figshare, or the page or PDF
itself) are here.  Rules that follow from that:

* Authors appear as the catalogue recorded them.  Where it recorded surnames
  only, no initials were added.
* A field the catalogue did not record (a title, a page range) is left out
  rather than filled from memory.
* ``licence`` is quoted from the catalogue; ``unverified`` means the catalogue
  did not state one.
* An "opened" record confirms authors, year, title, venue and DOI.  It does not
  confirm that a formula appears in the paper; each case says whether its
  formula was derived here.

Six entries (heat transport, reactions and water age) are not from the
catalogues: their records were opened by DOI on the same day, and each note
says so.

References the catalogues list only from a search snippet, or could not
confirm, are in ``TO_CONFIRM`` and are never written as citations.

    python -m suites.analytical.literature            # check the .bib is current
    python -m suites.analytical.literature --write    # rewrite it
"""
from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
BIB_FILE = REPO_ROOT / "docs" / "manual" / "reference" / "literature.bib"

CR = "opened: Crossref record"

REFS: dict[str, dict] = {}


def _add(key: str, kind: str, authors: list[str], year: str, **fields) -> None:
    assert key not in REFS, key
    REFS[key] = {"kind": kind, "authors": authors, "year": year, **fields}


def _art(key, authors, year, title, journal, where, doi, check=CR, **kw):
    _add(key, "article", authors, year, title=title, journal=journal,
         where=where, doi=doi, check=check, **kw)


# ── 1D hydraulics: compilations, steady profiles, dam break ─────────────────
_art("delestre2013",
     ["Delestre", "Lucas", "Ksinant", "Darboux", "Laguerre", "Vo", "James", "Cordier"],
     "2013",
     "SWASHES: a compilation of shallow water analytic solutions for hydraulic "
     "and environmental studies",
     "Int. J. Numer. Methods Fluids", "72(3):269-300", "10.1002/fld.3741",
     note="Erratum: 74(3):229-230, doi:10.1002/fld.3865. Preprint arXiv:1110.0288.")
_art("macdonald1997", ["MacDonald", "Baines", "Nichols", "Samuels"], "1997",
     "Analytic Benchmark Solutions for Open-Channel Flows",
     "J. Hydraul. Eng.", "123(11):1041-1045",
     "10.1061/(asce)0733-9429(1997)123:11(1041)")
_art("bermudez1994", ["Bermudez", "Vazquez"], "1994",
     "Upwind methods for hyperbolic conservation laws with source terms",
     "Comput. Fluids", "23(8):1049-1071", "10.1016/0045-7930(94)90004-3")
_art("dressler1952", ["Dressler"], "1952",
     "Hydraulic resistance effect upon the dam-break functions",
     "J. Res. Natl. Bur. Stand.", "49(3):217", "10.6028/jres.049.021")
_add("stoker1992", "book", ["Stoker"], "1992", title="Water Waves",
     publisher="Wiley", doi="10.1002/9781118033159", check=CR,
     note="Crossref holds the Wiley reissue (1992); the 1957 Interscience "
          "edition was not separately confirmed.")
_art("thacker1981", ["Thacker"], "1981",
     "Some exact solutions to the nonlinear shallow-water wave equations",
     "J. Fluid Mech.", "107:499-508", "10.1017/s0022112081001882")
_add("chow1959", "book", ["Chow"], "1959", title="Open-Channel Hydraulics",
     publisher="McGraw-Hill", check="opened: Crossref, review record only",
     note="680 pp. No book DOI found; details from the review record "
          "doi:10.1126/science.131.3408.1215-b.")
_art("lighthill1955", ["Lighthill", "Whitham"], "1955",
     "On kinematic waves I. Flood movement in long rivers",
     "Proc. R. Soc. Lond. A", "229(1178):281-316", "10.1098/rspa.1955.0088")
_add("crowder2004", "techreport",
     ["Crowder", "Pepper", "Whitlow", "Sleigh", "Wright", "Tomlin"], "2004",
     title="Benchmarking of hydraulic river modelling software packages: "
           "Test Specifications",
     institution="Defra/Environment Agency",
     number="R&D Technical Report W5-105/TR1",
     url="https://www.gov.uk/flood-and-coastal-erosion-risk-management-research-reports/"
         "benchmarking-of-hydraulic-river-modelling-software-packages",
     check="opened: web page and PDF",
     note="ISBN 1 8443 2290 4. Project SC010058. No DOI. The GOV.UK page states "
          "Open Government Licence v3.0 except where otherwise stated.")

# ── open channel <-> pressurized flow ───────────────────────────────────────
_art("wiggert1972", ["Wiggert"], "1972",
     "Transient Flow in Free-Surface, Pressurized Systems",
     "J. Hydraul. Div.", "98(1):11-27", "10.1061/jyceaj.0003189")
_art("cunge1964", ["Cunge", "Wegner"], "1964",
     "Intégration numérique des équations d'écoulement de Barré de "
     "Saint-Venant par un schéma implicite de différences finies",
     "La Houille Blanche", "50(1):33-39", "10.1051/lhb/1964002")
_art("capart1997", ["Capart", "Sillen", "Zech"], "1997",
     "Numerical and experimental water transients in sewer pipes",
     "J. Hydraul. Res.", "35(5):659-672", "10.1080/00221689709498400")
_art("trajkovic1999", ["Trajkovic", "Ivetic", "Calomino", "D'Ippolito"], "1999",
     "Investigation of transition from free surface to pressurized flow in a "
     "circular pipe",
     "Water Sci. Technol.", "39(9):105-112", "10.2166/wst.1999.0453")
_art("vasconcelos2006", ["Vasconcelos", "Wright", "Roe"], "2006",
     "Improved Simulation of Flow Regime Transition in Sewers: Two-Component "
     "Pressure Approach",
     "J. Hydraul. Eng.", "132(6):553-562",
     "10.1061/(asce)0733-9429(2006)132:6(553)")
_art("vasconcelos2007", ["Vasconcelos", "Wright"], "2007",
     "Comparison between the two-component pressure approach and current "
     "transient flow solvers",
     "J. Hydraul. Res.", "45(2):178-187", "10.1080/00221686.2007.9521758")
_art("sanders2011", ["Sanders", "Bradford"], "2011",
     "Network Implementation of the Two-Component Pressure Approach for "
     "Transient Flow in Storm Sewers",
     "J. Hydraul. Eng.", "137(2):158-172", "10.1061/(asce)hy.1943-7900.0000293")
_art("leon2006", ["León", "Ghidaoui", "Schmidt", "García"], "2006",
     "Godunov-Type Solutions for Transient Flows in Sewers",
     "J. Hydraul. Eng.", "132(8):800-813",
     "10.1061/(asce)0733-9429(2006)132:8(800)")
_art("leon2009", ["León", "Ghidaoui", "Schmidt", "García"], "2009",
     "Application of Godunov-type schemes to transient mixed flows",
     "J. Hydraul. Res.", "47(2):147-156", "10.3826/jhr.2009.3157")
_art("kerger2011", ["Kerger", "Archambeau", "Erpicum", "Dewals", "Pirotton"], "2011",
     "An exact Riemann solver and a Godunov scheme for simulating highly "
     "transient mixed flows",
     "J. Comput. Appl. Math.", "235(8):2030-2040", "10.1016/j.cam.2010.09.026")
_art("aureli2015", ["Aureli", "Dazzi", "Maranzoni", "Mignosa"], "2015",
     "Validation of single- and two-equation models for transient mixed "
     "flows: a laboratory test case",
     "J. Hydraul. Res.", "53(4):440-451", "10.1080/00221686.2015.1038324")
_art("sharior2023", ["Sharior", "Hodges", "Vasconcelos"], "2023",
     "Generalized, Dynamic, and Transient-Storage Form of the Preissmann Slot",
     "J. Hydraul. Eng.", "149(11):04023046", "10.1061/jhend8.hyeng-13609")
_art("pachaly2020", ["Pachaly", "Vasconcelos", "Allasia", "Tassi", "Bocchi"], "2020",
     "Comparing SWMM 5.1 Calculation Alternatives to Represent Unsteady "
     "Stormwater Sewer Flows",
     "J. Hydraul. Eng.", "146(7):04020046", "10.1061/(asce)hy.1943-7900.0001762")
_art("vasconcelos2018", ["Vasconcelos", "Eldayih", "Zhao", "Jamily"], "2018",
     "Evaluating Storm Water Management Model Accuracy in Conditions of "
     "Mixed Flows",
     "J. Water Manag. Model.", "", "10.14796/jwmm.c451")
_art("pachaly2022", ["Pachaly", "Vasconcelos", "Allasia", "Bocchi"], "2022",
     "Evaluating SWMM capabilities to simulate closed pipe transients",
     "J. Hydraul. Res.", "60(1):74-81", "10.1080/00221686.2020.1866695")
_art("tijsseling2007", ["Tijsseling", "Anderson"], "2007",
     "Johannes von Kries and the History of Water Hammer",
     "J. Hydraul. Eng.", "133(1):1-8", "10.1061/(asce)0733-9429(2007)133:1(1)")
_art("ghidaoui2005", ["Ghidaoui", "Zhao", "McInnis", "Axworthy"], "2005",
     "A Review of Water Hammer Theory and Practice",
     "Appl. Mech. Rev.", "58(1):49-76", "10.1115/1.1828050")

# ── SWMM documents ──────────────────────────────────────────────────────────
_add("rossman2006qa", "techreport", ["Rossman"], "2006",
     title="Storm Water Management Model Quality Assurance Report: Dynamic "
           "Wave Flow Routing",
     institution="U.S. EPA National Risk Management Research Laboratory",
     number="EPA/600/R-06/097",
     url="https://www.epa.gov/sites/production/files/2014-05/epaswmm5_qa.zip",
     check="EPA listing opened; report number and contents from a search snippet",
     note="September 2006. No DOI. The catalogue opened EPA's listing of the "
          "report (ZIP, 3 MB) but could not read the PDF: the report number "
          "rests on a snippet.")
_add("rossmanhuber2016rm1", "techreport", ["Rossman", "Huber"], "2016",
     title="Storm Water Management Model Reference Manual Volume I - Hydrology",
     institution="U.S. EPA", number="EPA/600/R-15/162A",
     url="https://www.epa.gov/water-research/storm-water-management-model-swmm",
     check="EPA listing opened; report number from a search snippet",
     note="January 2016. Errata PDF dated 08/2022 on the EPA page. No DOI.")
_add("rossman2017rm2", "techreport", ["Rossman"], "2017",
     title="Storm Water Management Model Reference Manual Volume II - Hydraulics",
     institution="U.S. EPA", number="EPA/600/R-17/111",
     url="https://www.epa.gov/water-research/storm-water-management-model-swmm",
     check="EPA listing opened; report number from a search snippet",
     note="May 2017. Addendum EPA/600/C-22/016, February 2022. No DOI.")
_add("rossmanhuber2016rm3", "techreport", ["Rossman, L.A.", "Huber, W.C."], "2016",
     title="Storm Water Management Model Reference Manual Volume III - Water Quality",
     institution="U.S. EPA", number="EPA/600/R-16/093",
     url="https://nepis.epa.gov/Exe/ZyPURL.cgi?Dockey=P100P2NY.TXT",
     check="opened: EPA NEPIS text copy (chapter 5 read)",
     note="July 2016. No DOI.")
_add("rossmansimon2022um", "techreport", ["Rossman, L.A.", "Simon, M.A."], "2022",
     title="Storm Water Management Model User's Manual Version 5.2",
     institution="U.S. EPA Office of Research and Development",
     number="EPA/600/R-22/030",
     url="https://www.epa.gov/system/files/documents/2022-04/"
         "swmm-users-manual-version-5.2.pdf",
     check="opened: PDF", note="No DOI.")

# ── 2D surface flow and 1D-2D exchange ──────────────────────────────────────
_add("neelz2013", "techreport", ["Néelz", "Pender"], "2013",
     title="Benchmarking the latest generation of 2D hydraulic modelling packages",
     institution="Environment Agency, Bristol", number="Report SC120002",
     url="https://www.gov.uk/flood-and-coastal-erosion-risk-management-research-reports/"
         "2d-benchmarking-evaluating-the-latest-generation-of-the-hydraulic-models-for-fcrm",
     check="opened: web page and PDF",
     note="August 2013. ISBN 978-1-84911-306-9. No DOI. The GOV.UK page states "
          "Open Government Licence v3.0 except where otherwise stated; the "
          "report PDF itself says all rights reserved.")
_add("neelz2010", "techreport", ["Néelz", "Pender"], "2010",
     title="Benchmarking of 2D Hydraulic Modelling Packages",
     institution="Environment Agency", number="SC080035/SR2",
     url="https://assets.publishing.service.gov.uk/media/5a75765c40f0b6360e4744dd/"
         "scho0510bsno-e-e.pdf",
     check="opened: PDF",
     note="June 2010. ISBN 978-1-84911-190-4. Project number printed as "
          "SC080035/R2. The 2013 report says it supersedes this one.")
_art("rubinato2017",
     ["Rubinato", "Martins", "Kesserwani", "Leandro", "Djordjević", "Shucksmith"],
     "2017",
     "Experimental calibration and validation of sewer/surface flow exchange "
     "equations in steady and unsteady flow conditions",
     "J. Hydrol.", "552:421-432", "10.1016/j.jhydrol.2017.06.024",
     note="No separate dataset record was found for this paper.")
_art("alcrudo1993", ["Alcrudo", "Garcia-Navarro"], "1993",
     "A high-resolution Godunov-type scheme in finite volumes for the 2D "
     "shallow-water equations",
     "Int. J. Numer. Methods Fluids", "16(6):489-505", "10.1002/fld.1650160604")
_art("sanudo2024", ["Sañudo", "Cea", "Puertas", "Naves", "Anta"], "2024",
     "Large-scale physical facility and experimental dataset for the "
     "validation of urban drainage models",
     "Hydrol. Process.", "38(1):e15068", "10.1002/hyp.15068")
_add("sanudo2024data", "dataset", [], "",
     title="Experimental dataset on a large-scale urban drainage physical facility",
     publisher="Zenodo", doi="10.5281/zenodo.7941067", licence="CC BY 4.0",
     check="opened: Zenodo record",
     note="Dataset of Sañudo et al. (2024). Record authors and year not "
          "recorded in the catalogue.")
_art("li2022", ["Li", "Erpicum", "Mignot", "Archambeau", "Pirotton", "Dewals"], "2022",
     "Laboratory modelling of urban flooding",
     "Sci. Data", "9(1):159", "10.1038/s41597-022-01282-w")
_add("li2022data", "dataset", [], "",
     desc="Dataset of Li et al. (2022), Laboratory modelling of urban flooding",
     publisher="Zenodo", doi="10.5281/zenodo.5254164", licence="CC BY 4.0",
     check="opened: Zenodo record",
     note="Record title, authors and year not recorded in the catalogue.")
_art("naves2020", ["Naves, J.", "Anta, J.", "Suárez, J.", "Puertas, J."], "2020",
     "Hydraulic, wash-off and sediment transport experiments in a full-scale "
     "urban drainage physical model",
     "Sci. Data", "7(1):44", "10.1038/s41597-020-0384-z")
_add("naves2020data", "dataset", [], "",
     desc="WASHTREET dataset of Naves et al. (2020)",
     publisher="Zenodo", doi="10.5281/zenodo.3935914", licence="CC BY 4.0",
     check="opened: Zenodo record",
     note="A related WASHTREET record is doi:10.5281/zenodo.3241337 (CC BY 4.0). "
          "Record title, authors and year not recorded in the catalogue.")
_art("shucksmith2025",
     ["Shucksmith, J.", "Addison-Atkinson, W.", "Fagour, C.", "Gostiaux, L.",
      "Grosjean, N.", "Nichols, A.", "Mignot, E.", "Muraro, F.", "Rubinato, M."],
     "2025",
     "Experiments on contaminant transport from sewer infrastructure within "
     "shallow floodwater",
     "J. Hydraul. Res.", "63(5):521-535", "10.1080/00221686.2025.2541372")
_add("shucksmith2025data", "dataset", [], "",
     desc="Dataset of Shucksmith et al. (2025), contaminant transport from "
          "sewer infrastructure within shallow floodwater",
     publisher="Zenodo", doi="10.5281/zenodo.16936519", licence="CC BY 4.0",
     check="opened: DataCite record",
     note="Record title, authors and year not recorded in the catalogue.")
_art("fagour2024", ["Fagour, C.", "Proust, S.", "Mignot, E."], "2024",
     "A laboratory experiment on the pollutant transport in a flooded street network",
     "J. Hydrol.", "640:131603", "10.1016/j.jhydrol.2024.131603")
_add("fagour2024data", "dataset", [], "",
     desc="Dataset of Fagour et al. (2024), pollutant transport in a flooded "
          "street network",
     publisher="Recherche Data Gouv", doi="10.57745/IEQVN6",
     licence="Etalab 2.0 (per B2FIND)", check="opened: B2FIND and DataCite records",
     note="Record title, authors and year not recorded in the catalogue.")

# ── hydrology and infiltration ──────────────────────────────────────────────
_art("woolhiser1967", ["Woolhiser", "Liggett"], "1967",
     "Unsteady, one-dimensional flow over a plane - The rising hydrograph",
     "Water Resour. Res.", "3(3):753-771", "10.1029/wr003i003p00753")
_art("morris1980", ["Morris", "Woolhiser"], "1980",
     "Unsteady one-dimensional flow over a plane: Partial equilibrium and "
     "recession hydrographs",
     "Water Resour. Res.", "16(2):355-360", "10.1029/wr016i002p00355")
_art("henderson1964", ["Henderson", "Wooding"], "1964",
     "Overland flow and groundwater flow from a steady rainfall of finite duration",
     "J. Geophys. Res.", "69(8):1531-1540", "10.1029/jz069i008p01531")
_art("digiammarco1996", ["Di Giammarco", "Todini", "Lamberti"], "1996",
     "A conservative finite elements approach to overland flow: the control "
     "volume finite element formulation",
     "J. Hydrol.", "175(1-4):267-291", "10.1016/s0022-1694(96)80014-x",
     note="Crossref holds a second record for the same article, "
          "doi:10.1016/0022-1694(95)02855-2.")
_art("greenampt1911", ["Green", "Ampt"], "1911",
     "Studies on Soil Physics [Part I]",
     "J. Agric. Sci.", "4(1):1-24", "10.1017/s0021859600001441")
_art("meinlarson1973", ["Mein", "Larson"], "1973",
     "Modeling infiltration during a steady rain",
     "Water Resour. Res.", "9(2):384-394", "10.1029/wr009i002p00384")
_art("horton1933", ["Horton"], "1933",
     "The Rôle of infiltration in the hydrologic cycle",
     "Eos Trans. AGU", "14(1):446-460", "10.1029/tr014i001p00446")
_art("horton1941", ["Horton"], "1941",
     "An Approach Toward a Physical Interpretation of Infiltration-Capacity",
     "Soil Sci. Soc. Am. J.", "5(C):399-417",
     "10.2136/sssaj1941.036159950005000c0075x",
     note="Crossref dates the paper 1941; it is usually cited as 1940.")
_art("srivastava1991", ["Srivastava", "Yeh"], "1991",
     "Analytical solutions for one-dimensional, transient infiltration toward "
     "the water table in homogeneous and layered soils",
     "Water Resour. Res.", "27(5):753-762", "10.1029/90wr02772")
_art("pedersen2021",
     ["Pedersen", "Pedersen", "Vigueras-Rodriguez", "Brink-Kjær", "Borup", "Mikkelsen"],
     "2021",
     "The Bellinge data set: open data and models for community-wide urban "
     "drainage systems research",
     "Earth Syst. Sci. Data", "13(10):4779-4798", "10.5194/essd-13-4779-2021")
_add("pedersen2021data", "dataset", [], "2021",
     title="Dataset for Bellinge: An urban drainage case study",
     publisher="DTU Data", doi="10.11583/DTU.c.5029124",
     licence="CC BY 4.0 for most items; rain gauge data (item 3a) CC BY-NC 4.0; "
             "scripts BSD 3-Clause",
     check="opened: figshare API record", note="Collection v1, 2021-01-12.")
_art("blumensaat2026",
     ["Blumensaat", "Bloem", "Ebi", "Disch", "Förster", "Maurer", "Rodriguez",
      "Rieckermann"], "2026",
     "The UWO dataset - long-term observations from a full-scale field "
     "laboratory to better understand urban hydrology at small "
     "spatio-temporal scales",
     "Earth Syst. Sci. Data", "18(7):5187-5208", "10.5194/essd-18-5187-2026",
     check="opened: web page and Crossref record")
_add("blumensaat2026data", "dataset", [], "",
     desc="The UWO dataset of Blumensaat et al. (2026), main record",
     publisher="Eawag ERIC", doi="10.25678/000C5K",
     licence="Sensor data CC0; swisstopo geodata free with attribution",
     check="opened: web page",
     note="Observations doi:10.25678/00091Y; geodata and SWMM model "
          "doi:10.25678/000991. Record title not recorded in the catalogue.")

# ── groundwater ─────────────────────────────────────────────────────────────
_art("theis1935", ["Theis"], "1935",
     "The relation between the lowering of the piezometric surface and the "
     "rate and duration of discharge of a well using ground-water storage",
     "Eos Trans. AGU", "16(2):519-524", "10.1029/tr016i002p00519")
_art("brutsaert1977", ["Brutsaert", "Nieber"], "1977",
     "Regionalized drought flow hydrographs from a mature glaciated plateau",
     "Water Resour. Res.", "13(3):637-643", "10.1029/wr013i003p00637")
_art("troch2013",
     ["Troch", "Berne", "Bogaart", "Harman", "Hilberts", "Lyon", "Paniconi",
      "Pauwels", "et al."], "2013",
     "The importance of hydraulic groundwater theory in catchment hydrology: "
     "The legacy of Wilfried Brutsaert and Jean-Yves Parlange",
     "Water Resour. Res.", "49(9):5099-5116", "10.1002/wrcr.20407")
_art("kirkham1958", ["Kirkham"], "1958",
     "Seepage of steady rainfall through soil into drains",
     "Eos Trans. AGU", "39(5):892-908", "10.1029/tr039i005p00892")
_art("vauclin1979", ["Vauclin", "Khanji", "Vachaud"], "1979",
     "Experimental and numerical study of a transient, two-dimensional "
     "unsaturated-saturated water table recharge problem",
     "Water Resour. Res.", "15(5):1089-1101", "10.1029/wr015i005p01089")

# ── pollutant transport, Eulerian ───────────────────────────────────────────
_add("ogata1961", "techreport", ["Ogata, A.", "Banks, R.B."], "1961",
     title="A solution of the differential equation of longitudinal "
           "dispersion in porous media",
     institution="U.S. Geological Survey", number="Professional Paper 411-A",
     doi="10.3133/pp411A", check=CR,
     note="The USGS page returned 403, so the closed form was not read there.")
_art("runkel1996", ["Runkel, R.L."], "1996",
     "Solution of the advection-dispersion equation: continuous load of "
     "finite duration",
     "J. Environ. Eng.", "122(9):830-832",
     "10.1061/(ASCE)0733-9372(1996)122:9(830)")
_art("leonard1991", ["Leonard, B.P."], "1991",
     "The ULTIMATE conservative difference scheme applied to unsteady "
     "one-dimensional advection",
     "Comput. Methods Appl. Mech. Eng.", "88(1):17-74",
     "10.1016/0045-7825(91)90232-U")
_art("medina1981", ["Medina, M.A.", "Huber, W.C.", "Heaney, J.P."], "1981",
     "Modeling stormwater storage/treatment transients: theory",
     "J. Environ. Eng. Div.", "107(4):781-797", "10.1061/JEEGAV.0001199")
_add("wexler1992", "techreport", ["Wexler, E.J."], "1992",
     title="Analytical solutions for one-, two-, and three-dimensional solute "
           "transport in ground-water systems with uniform flow",
     institution="U.S. Geological Survey",
     number="Techniques of Water-Resources Investigations (TWRI) Book 3, Chap. B7",
     doi="10.3133/twri03B7", check="opened: Crossref record; contents from a snippet",
     note="Codes: Open-File Report 92-78, doi:10.3133/ofr9278. The USGS page "
          "returned 403.")
_add("fischer1979", "incollection",
     ["Fischer, H.B.", "List, E.J.", "Koh, R.C.Y.", "Imberger, J.", "Brooks, N.H."],
     "1979", title="Mixing in Rivers",
     booktitle="Mixing in Inland and Coastal Waters", publisher="Academic Press",
     where="pp. 104-147", doi="10.1016/B978-0-08-051177-1.50009-X", check=CR)
_add("chapra1997", "book", ["Chapra"], "1997", title="Surface Water-Quality Modeling",
     publisher="McGraw-Hill", check="opened: Crossref, review record only",
     note="844 pp, ISBN 0-07-011364-5. No book DOI found; details from the "
          "review record doi:10.1080/00288330.1998.9516816.")
_art("rossmanboulos1996", ["Rossman, L.A.", "Boulos, P.F."], "1996",
     "Numerical Methods for Modeling Water Quality in Distribution Systems: "
     "A Comparison",
     "J. Water Resour. Plann. Manage.", "122(2):137-146",
     "10.1061/(ASCE)0733-9496(1996)122:2(137)")
_art("zalesak1979", ["Zalesak, S.T."], "1979",
     "Fully multidimensional flux-corrected transport algorithms for fluids",
     "J. Comput. Phys.", "31(3):335-362", "10.1016/0021-9991(79)90051-2")
_art("leveque1996", ["LeVeque, R.J."], "1996",
     "High-resolution conservative algorithms for advection in incompressible flow",
     "SIAM J. Numer. Anal.", "33(2):627-665", "10.1137/0733033")
_art("kuzmin2004", ["Kuzmin, D.", "Turek, S."], "2004",
     "High-resolution FEM-TVD schemes based on a fully multidimensional flux limiter",
     "J. Comput. Phys.", "198(1):131-158", "10.1016/j.jcp.2004.01.015",
     note="An example page attributes the rotating Gaussian hill with "
          "diffusion to 'Kuzmin and Turek (2004)'; that it is this paper was "
          "not confirmed.")
_art("murillo2009", ["Murillo, J.", "García-Navarro, P.", "Burguete, J."], "2009",
     "Conservative numerical simulation of multi-component transport in "
     "two-dimensional unsteady shallow water flow",
     "J. Comput. Phys.", "228(15):5539-5573", "10.1016/j.jcp.2009.04.039")
_art("begnudelli2006", ["Begnudelli, L.", "Sanders, B.F."], "2006", "",
     "J. Hydraul. Eng.", "132(4):371-384",
     "10.1061/(ASCE)0733-9429(2006)132:4(371)",
     note="Title not recorded in the catalogue.")
_art("sonnenwald2023",
     ["Sonnenwald, F.", "Shuttleworth, J.", "Bailey, O.", "Williams, M.",
      "Frankland, J.", "Rhead, B.", "Mark, O.", "Wade, M.J.", "Guymer, I."], "2023",
     "Quantifying mixing in sewer networks for source localization",
     "J. Environ. Eng.", "149(5):04023019", "10.1061/JOEEDU.EEENG-7134")
_add("sonnenwald2023data", "dataset", [], "",
     desc="Dataset of Sonnenwald et al. (2023), dye traces in four UK sewer networks",
     publisher="University of Sheffield", doi="10.15131/shef.data.20480241",
     licence="CC BY 4.0", check="opened: DataCite record",
     note="Record title, authors and year not recorded in the catalogue.")
_add("guymer2020data", "dataset",
     ["Guymer, I.", "Stovin, V.", "O'Brien, R.", "Dennis, P.", "Saiyudthong, C.",
      "Lau, S.-T.D.", "Sonnenwald, F."], "2020",
     title="University of Sheffield Experimental Manhole Traces and CRTDs",
     publisher="University of Sheffield", doi="10.15131/shef.data.13373039",
     licence="CC BY 4.0", check="opened: DataCite record")

# ── pollutant transport, Lagrangian ─────────────────────────────────────────
_art("thomson1987", ["Thomson"], "1987", "", "J. Fluid Mech.", "180:529-556",
     "10.1017/S0022112087001940",
     note="Well-mixed condition. Title not recorded in the catalogue.")
_art("hunter1993", ["Hunter", "Craig", "Phillips"], "1993",
     "On the use of random walk models with spatially variable diffusivity",
     "J. Comput. Phys.", "106(2):366-376", "10.1006/jcph.1993.1114")
_art("visser1997", ["Visser"], "1997", "", "Mar. Ecol. Prog. Ser.", "158:275-281",
     "10.3354/meps158275", note="Title not recorded in the catalogue.")
_art("ross2004", ["Ross", "Sharples"], "2004", "", "Limnol. Oceanogr. Methods",
     "2(9):289-302", "10.4319/lom.2004.2.289",
     note="Title not recorded in the catalogue.")
_art("grawe2011", ["Gräwe"], "2011", "", "Ocean Modelling", "36(1-2):80-89",
     "10.1016/j.ocemod.2010.10.002", note="Title not recorded in the catalogue.")
_art("spivakovskaya2007", ["Spivakovskaya", "Heemink", "Deleersnijder"], "2007",
     "Lagrangian modelling of multi-dimensional advection-diffusion with "
     "space-varying diffusivities: theory and idealized test cases",
     "Ocean Dynamics", "57(3):189-203", "10.1007/s10236-007-0102-9")
_art("lange2017", ["Lange, M.", "van Sebille, E."], "2017", "Parcels v0.9",
     "Geosci. Model Dev.", "10(11):4175-4186", "10.5194/gmd-10-4175-2017",
     check="opened: Crossref record; test description from a snippet",
     note="Title as abbreviated in the catalogue.")
_art("yang2019", ["Yang, F.", "Liang, D.", "Wu, X.", "Xiao, Y."], "2019",
     "On the application of the depth-averaged random walk method to solute "
     "transport simulations",
     "J. Hydroinformatics", "22(1):33-45", "10.2166/hydro.2019.015",
     check="opened: repository page", note="Online 2019; issue dated 2020.")
_art("wu2018", ["Wu, X.", "Liang, D."], "2018",
     "Study of pollutant transport in depth-averaged flows using random walk method",
     "J. Hydrodynamics", "31(2):303-316", "10.1007/s42241-018-0105-7",
     check="opened: repository page", note="Online 2018; issue dated 2019.")
_art("nordam2023",
     ["Nordam, T.", "Kristiansen, R.", "Nepstad, R.", "van Sebille, E.", "Booth, A.M."],
     "2023", "", "Geosci. Model Dev.", "16(18):5339-5363",
     "10.5194/gmd-16-5339-2023", check="opened: journal page",
     note="CC BY 4.0. Title not recorded in the catalogue.")
_art("pedretti2013", ["Pedretti", "Fernàndez-Garcia"], "2013", "",
     "Adv. Water Resour.", "59:52-65", "10.1016/j.advwatres.2013.05.006",
     note="Title not recorded in the catalogue.")
_art("dimou1993", ["Dimou, K.N.", "Adams, E.E."], "1993",
     "A random-walk, particle tracking model for well-mixed estuaries and "
     "coastal waters",
     "Estuar. Coast. Shelf Sci.", "37(1):99-110", "10.1006/ecss.1993.1044")

# ── LID ─────────────────────────────────────────────────────────────────────
_art("rossman2010lid", ["Rossman, L.A."], "2010",
     "Modeling Low Impact Development Alternatives with SWMM",
     "J. Water Management Modeling", "R236-11", "10.14796/jwmm.r236-11",
     check="opened: Crossref record and OpenAlex abstract")
_art("platz2020", ["Platz, M.", "Simon, M.", "Tryby, M."], "2020",
     "Testing of the Storm Water Management Model Low Impact Development Modules",
     "JAWRA", "56(2):283-296", "10.1111/1752-1688.12832",
     check="opened: NCBI abstract and Crossref record; full text not read",
     note="The supporting dataset (doi:10.23719/1503033) was removed from "
          "public access.")
_art("peng2017", ["Peng, Z.", "Stovin, V."], "2017",
     "Independent Validation of the SWMM Green Roof Module",
     "J. Hydrologic Eng.", "22(9)", "10.1061/(ASCE)HE.1943-5584.0001558",
     check="opened: White Rose repository page")
_art("broekhuizen2021", ["Broekhuizen, I.", "et al."], "2021",
     "Performance comparison of green roof hydrological models for "
     "full-scale field sites",
     "J. Hydrol. X", "", "10.1016/j.hydroa.2021.100093",
     check="opened: OpenAlex abstract")
_art("niazi2017",
     ["Niazi, M.", "Nietch, C.", "Maghrebi, M.", "Jackson, N.", "Bennett, B.R.",
      "Tryby, M.", "Massoudieh, A."], "2017",
     "Storm Water Management Model: Performance Review and Gap Analysis",
     "J. Sustain. Water Built Environ.", "3(2):04017002", "10.1061/JSWBAY.0000817",
     check="opened: NCBI full text")
_art("tu2020", ["Tu, M.-C.", "Wadzuk, B.", "Traver, R."], "2020",
     "Methodology to simulate unsaturated zone hydrology in SWMM for green "
     "infrastructure design and evaluation",
     "PLOS ONE", "15(7):e0235528", "10.1371/journal.pone.0235528",
     check="opened: NCBI full text", note="CC BY.")
_art("chu2005", ["Chu, X.", "Mariño, M.A."], "2005",
     "Determination of ponding condition and infiltration into layered soils "
     "under unsteady rainfall",
     "J. Hydrol.", "313(3-4):195-207", "10.1016/j.jhydrol.2005.03.002",
     check="opened: Crossref record only; abstract not retrieved")
_add("deville2020data", "dataset",
     ["De-Ville", "Stovin", "Berretta", "Werdin", "Poë"], "2020",
     title="Hadfield Green Roof 5-year Dataset",
     publisher="University of Sheffield", doi="10.15131/shef.data.11876736",
     licence="CC BY 4.0 (per DataCite)", check="opened: DataCite record")
_add("stovin2024data", "dataset", ["Stovin"], "2024",
     title="Mappin Green Roof Test Bed Rainfall and Runoff Data 2007",
     publisher="University of Sheffield", doi="10.15131/shef.data.27918345",
     licence="CC BY 4.0 (per DataCite)", check="opened: DataCite record")
_add("usgsomahadata", "dataset", [], "",
     title="Water Balance Monitoring Data for Two Bioretention Gardens in "
           "Omaha, Nebraska 2011-17",
     publisher="U.S. Geological Survey, ScienceBase", doi="10.5066/P9TS1H1R",
     licence="CC0 (per DataCite)", check="opened: data.gov API and DataCite record",
     note="Cited by USGS SIR 2015-5188. Authors and year not recorded in the catalogue.")
_add("usgsmadisondata", "dataset", [], "",
     desc="USGS dataset: Permeable Pavement Research Facility, Madison WI (2014-2016)",
     publisher="U.S. Geological Survey, ScienceBase", doi="10.5066/F7RX9B09",
     licence="unverified", check="opened: data.gov API and DataCite record",
     note="Interpreted in SIR 2018-5037. The catalogue states no licence. "
          "Record title, authors and year not recorded in the catalogue.")
_add("berthier2025data", "dataset", ["Berthier", "Chin", "Doizelet"], "2025",
     desc="Dataset: Breuil rain gardens, Paris",
     publisher="Zenodo", doi="10.5281/zenodo.17207332", licence="CC BY 4.0",
     check="opened: DataCite record",
     note="Record title not recorded in the catalogue.")

# ── heat transport, reactions and water age ─────────────────────────────────
# Not from the literature catalogues: each record below was opened by its DOI
# on 2026-12-22 for the heat, reaction and age cases, and says so in its note.
_DOI_LOOKUP = "Not in the literature catalogues; record opened by DOI on 2026-12-22."
_add("martin2018", "book",
     ["Martin, J.L.", "McCutcheon, S.C.", "Schottman, R.W."], "2018",
     title="Hydrodynamics and Transport for Water Quality Modeling",
     publisher="CRC Press", doi="10.1201/9780203751510", check=CR,
     note=_DOI_LOOKUP + " Crossref holds the CRC Press e-book record (2018, "
          "three authors); the 1999 edition by Martin and McCutcheon that the "
          "engine manual cites was not separately confirmed.")
_art("bencala1983", ["Bencala, K.E.", "Walters, R.A."], "1983",
     "Simulation of solute transport in a mountain pool-and-riffle stream: "
     "A transient storage model",
     "Water Resour. Res.", "19(3):718-724", "10.1029/wr019i003p00718",
     note=_DOI_LOOKUP)
_add("runkel1998", "techreport", ["Runkel, R.L."], "1998",
     title="One-Dimensional Transport with Inflow and Storage (OTIS): A Solute "
           "Transport Model for Streams and Rivers",
     institution="U.S. Geological Survey",
     number="Water-Resources Investigations Report 98-4018",
     doi="10.3133/wri984018",
     check="opened: Crossref record and USGS Publications Warehouse record",
     note=_DOI_LOOKUP + " Crossref lists no author; author, series and number "
          "are from the USGS record.")
_art("lindstrom1967", ["Lindstrom, F.T.", "Haque, R.", "Freed, V.H.", "Boersma, L."], "1967",
     "The movement of some herbicides in soils. Linear diffusion and convection "
     "of chemicals in soils",
     "Environ. Sci. Technol.", "1(7):561-565", "10.1021/es60007a001",
     note=_DOI_LOOKUP + " The paper was not read.")
_art("stallman1965", ["Stallman, R.W."], "1965",
     "Steady one-dimensional fluid flow in a semi-infinite porous medium with "
     "sinusoidal surface temperature",
     "J. Geophys. Res.", "70(12):2821-2827", "10.1029/jz070i012p02821",
     note=_DOI_LOOKUP + " The paper was not read.")
_add("hairer1996", "book", ["Hairer, E.", "Wanner, G."], "1996",
     title="Solving Ordinary Differential Equations II",
     publisher="Springer", doi="10.1007/978-3-642-05221-7", check=CR,
     note=_DOI_LOOKUP + " Springer Series in Computational Mathematics.")
_art("danckwerts1953", ["Danckwerts, P.V."], "1953",
     "Continuous flow systems",
     "Chem. Eng. Sci.", "2(1):1-13", "10.1016/0009-2509(53)80001-1",
     note=_DOI_LOOKUP + " Usually cited with the subtitle 'Distribution of "
          "residence times', which the Crossref record does not carry. The "
          "paper was not read.")

# ── verification and validation precedents ──────────────────────────────────
_add("wang2008", "book", ["Wang", "Roache", "Schmalz", "Jia", "Smith"], "2008",
     title="Verification and Validation of 3D Free-Surface Flow Models",
     publisher="ASCE", doi="10.1061/9780784409572", check=CR,
     note="Editors. Crossref gives 2008; other sources cite 2009.")
_add("brunner2018", "techreport", ["Brunner", "Sanchez", "Molls", "Parr"], "2018",
     title="HEC-RAS Verification and Validation Tests",
     institution="USACE Institute for Water Resources, Hydrologic Engineering "
                 "Center, Davis, CA",
     number="RD-52",
     url="https://www.hec.usace.army.mil/software/hec-ras/documentation/"
         "RD-52_HEC-RAS%20Verification%20and%20Validation.pdf",
     check="opened: PDF", note="April 2018. 154 pp. No DOI. The bridge flume data were read "
                               "from the September 2020 edition.")
_add("parr2010", "techreport", ["Parr", "Milburn", "Malone", "Bender"], "2010",
     title="A Model Study of Bridge Hydraulics, Edition 2",
     institution="Kansas Department of Transportation, Bureau of Materials and Research",
     number="K-TRAN: KU-03-4R", url="https://rosap.ntl.bts.gov/view/dot/18231",
     licence="unverified", check="opened: ROSA P record, not the PDF",
     note="Published August 2010. No DOI. The measurements used here are those printed in RD-52.")
_art("carrier2003", ["Carrier", "Wu", "Yeh"], "2003", "Tsunami run-up and draw-down on a plane beach",
     "J. Fluid Mech.", "475:79-99", "10.1017/S0022112002002653")
_art("biscarini2016", ["Biscarini", "Di Francesco", "Ridolfi", "Manciola"], "2016",
     "On the Simulation of Floods in a Narrow Bending Valley: The Malpasset Dam Break Case Study",
     "Water", "8(11):545", "10.3390/w8110545")
_art("valiani2002", ["Valiani", "Caleffi", "Zanni"], "2002",
     "Case Study: Malpasset Dam-Break Simulation using a Two-Dimensional Finite Volume Method",
     "J. Hydraul. Eng.", "128(5):460-472", "10.1061/(ASCE)0733-9429(2002)128:5(460)")
_art("roache2002", ["Roache"], "2002",
     "Code Verification by the Method of Manufactured Solutions",
     "J. Fluids Eng.", "124(1):4-10", "10.1115/1.1436090")


#: Listed by the catalogues from a search snippet only, or not confirmed.
#: Never written as a citation; (what it would support, what the catalogue says).
TO_CONFIRM: list[tuple[str, str, str]] = [
    ("Ritter (1892), Die Fortpflanzung der Wasserwellen, Z. Ver. Dtsch. Ing. 36(33):947-954",
     "Dry-bed dam break (swashes ritter-dry-dam-break, manufactured dw-ritter-drybed-strip)",
     "snippet only; no DOI"),
    ("Goutal and Maurel (eds.) (1997), Proc. 2nd Workshop on Dam-Break Wave Simulation, EDF",
     "Flow over a bump (swashes bump-* cases)", "snippet only; no DOI"),
    ("Bresse (1860), Cours de mécanique appliquée, 2e partie: Hydraulique",
     "Closed-form backwater function", "snippet only; edition year not verified"),
    ("Toro (2001), Shock-Capturing Methods for Free-Surface Shallow Flows, Wiley",
     "Exact shallow-water Riemann solver; scalar in a dam break",
     "snippet only; not in Crossref"),
    ("Hayami (1951), On the Propagation of Flood Waves, DPRI Kyoto Bulletin 1",
     "Diffusion-wave routing", "snippet only; no DOI"),
    ("Joukowsky (1900), Über den hydraulischen Stoss in Wasserleitungsröhren",
     "Pressure rise on a sudden velocity change (transitions slot-pressure-wave)",
     "snippet only; no DOI"),
    ("Vasconcelos and Wiggert (2005), J. Hydraul. Eng. 131(10), as cited by the "
     "existing transitions rapid-fill case",
     "Filling-bore front speed", "not in the catalogues; record not confirmed"),
    ("Vasconcelos and Wright laboratory mixed-flow experiments",
     "Planned laboratory case for the transitions suite",
     "the catalogues confirm only the model papers (2006, 2007), not an "
     "experiment record"),
    ("Sjöberg slot width used by SWMM 5's SLOT option",
     "Slot width for transitions slot-pressure-wave", "not in the catalogues"),
    ("Benjamin cavity-intrusion speed in an emptying pipe",
     "Depressurization (emptying) front", "not in the catalogues"),
    ("Dupuit and Boussinesq (1904) originals",
     "Steady mound and drainage recession (groundwater suite)",
     "not searched by the catalogue"),
    ("Hooghoudt (1940)", "Drain-spacing equation", "snippet only"),
    ("Carslaw and Jaeger, Conduction of Heat in Solids",
     "Step response of the linear diffusion equation (groundwater step-head-erfc)",
     "not in the catalogues"),
    ("van Genuchten and Alves (1982), USDA Technical Bulletin 1661",
     "Compendium of 1D advection-dispersion solutions, with decay",
     "snippet in one catalogue, review record only in the other; no DOI"),
    ("Bear (1972), Dynamics of Fluids in Porous Media",
     "Textbook source of the 1D solutions", "not verified beyond reviews"),
    ("Levenspiel, Chemical Reaction Engineering; Martin (2000), Chem. Eng. Sci.",
     "Tanks-in-series residence-time distribution", "not verified"),
    ("Rotating Gaussian hill, attribution to Kuzmin and Turek (2004)",
     "transport rotating-gaussian-hill", "attribution from a snippet; the "
     "Crossref record of the paper is confirmed, the attribution is not"),
    ("arXiv:2604.07103, solid-body rotation of a Gaussian hill",
     "Pure-advection rotation test", "snippet only; authors not verified"),
    ("Nordam, Skancke, Duran and Barker (2020), arXiv:2010.11890",
     "Sampling error falls as 1/sqrt(N)", "abstract opened; the scaling "
     "statement is from a snippet"),
    ("Deleersnijder (2007, 2018) working notes on Lagrangian test cases",
     "Analytical solutions for Lagrangian diffusion tests",
     "records opened; contents from a snippet"),
    ("PyLag documentation, 'Vertical mixing with analytic inputs'",
     "A worked well-mixed-condition test and its pass criterion",
     "page opened; software documentation, not a paper"),
    ("Streeter and Phelps (1925), Public Health Bulletin 146",
     "Oxygen sag", "no Crossref record found"),
    ("Sartor and Boyd (1972)", "Buildup and washoff data behind SWMM's curves",
     "report number not verified"),
    ("SWMM Applications Manual (Gironás, Roesner, Davis 2009)",
     "Nine worked examples", "report number disputed: EPA/600/R-09/077 in "
     "catalogues, EPA/600/R-09/000 on a scanned title page"),
    ("Original EXTRAN manual or addendum",
     "Source of the EXTRAN example problems", "citation not searched"),
    ("MacDonald et al. (1995) report", "Earlier form of the steady test set",
     "not found in Crossref"),
    ("Eagleson (1970), Dynamic Hydrology", "Kinematic overland-flow solutions",
     "snippet only"),
    ("Bateman (1910), Proc. Cambridge Philos. Soc., the solution of the "
     "equations of a radioactive decay chain, as it is usually cited",
     "First-order reaction chain (reactions chain-plug-flow)",
     "not in the catalogues; a Crossref search on 2026-12-22 found no record"),
    ("Carslaw and Jaeger, the periodic surface-temperature solution",
     "Damped temperature wave in the ground (heat ground-column-daily-signal)",
     "not in the catalogues; no record was looked up"),
    ("Shang, Uber and Rossman (2008), EPANET Multi-Species Extension manual",
     "The reaction-expression conventions the engine follows (reactions suite)",
     "cited by the engine manual; record not looked up"),
]


# ── formatting ──────────────────────────────────────────────────────────────
def authors_text(key: str) -> str:
    a = REFS[key]["authors"]
    if not a:
        return ""
    if len(a) == 1:
        return a[0]
    if len(a) == 2:
        return f"{a[0]} and {a[1]}"
    return ", ".join(a[:-1]) + f" and {a[-1]}"


def short(key: str) -> str:
    """'Theis (1935)', 'Mein and Larson (1973)', 'Delestre et al. (2013)'."""
    r = REFS[key]
    names = [a.split(",")[0] for a in r["authors"] if a != "et al."]
    if not names:
        return _title(r)
    if len(r["authors"]) == 1:
        who = names[0]
    elif len(r["authors"]) == 2 and "et al." not in r["authors"]:
        who = f"{names[0]} and {names[1]}"
    else:
        who = f"{names[0]} et al."
    return f"{who} ({r['year']})" if r["year"] else who


def cite(key: str) -> str:
    """Full one-line citation, built only from the recorded fields."""
    r = REFS[key]
    parts = []
    if r["authors"]:
        parts.append(authors_text(key) + (f" ({r['year']})." if r["year"] else "."))
    if _title(r):
        parts.append(_title(r) + ".")
    if not r["authors"] and r["year"]:
        parts.append(f"({r['year']}).")
    if r["kind"] == "article":
        venue = r["journal"] + (f" {r['where']}" if r.get("where") else "")
        parts.append(venue + ".")
    elif r["kind"] == "techreport":
        parts.append(f"{r['number']}, {r['institution']}.")
    elif r["kind"] == "incollection":
        parts.append(f"In {r['booktitle']}, {r['publisher']}, {r['where']}.")
    else:
        parts.append(r["publisher"] + ".")
    if r.get("doi"):
        parts.append(f"doi:{r['doi']}")
    elif r.get("url"):
        parts.append(r["url"])
    return " ".join(parts)


def _title(r: dict) -> str:
    """The recorded title, or a bracketed description where none was recorded."""
    return r.get("title") or (f"[{r['desc']}]" if r.get("desc") else "")


def link(key: str) -> str:
    r = REFS[key]
    return f"https://doi.org/{r['doi']}" if r.get("doi") else r.get("url", "")


def source_record(key: str, role: str) -> dict:
    """The block a case's provenance.yaml carries for one source."""
    r = REFS[key]
    rec = {"key": key, "citation": cite(key)}
    if r.get("doi"):
        rec["doi"] = r["doi"]
    if r.get("url"):
        rec["url"] = r["url"]
    if r.get("licence"):
        rec["licence"] = r["licence"]
    rec["catalogue_check"] = r["check"]
    rec["role"] = role
    return rec


_BIB_TYPE = {"article": "article", "techreport": "techreport", "book": "book",
             "incollection": "incollection", "dataset": "misc"}


def _bib_escape(text: str) -> str:
    return text.replace("&", r"\&").replace("%", r"\%")


def bibtex() -> str:
    out = [
        "% Bibliography behind the analytical and validation cases.",
        "% GENERATED by suites/analytical/literature.py; edit that file, then run",
        "%   python -m suites.analytical.literature --write",
        "%",
        "% Every entry comes from the literature catalogues of 2026-12-22, whose",
        "% check of the record is quoted in each entry's note. Authors are as the",
        "% catalogues recorded them (surnames only in many cases); a field they did",
        "% not record is absent, not guessed. Entries whose note begins 'Not in the",
        "% literature catalogues' were added the same day from a lookup of their DOI.",
        "",
    ]
    for key, r in REFS.items():
        fields: list[tuple[str, str]] = []
        if r["authors"]:
            fields.append(("author", " and ".join(
                "others" if a == "et al." else
                ("{" + a + "}" if " " in a and "," not in a else a)
                for a in r["authors"])))
        if r["year"]:
            fields.append(("year", r["year"]))
        if _title(r):
            fields.append(("title", "{" + _title(r) + "}"))
        if r["kind"] == "article":
            fields.append(("journal", r["journal"]))
            where = r.get("where", "")
            if ":" in where:
                vol, pages = where.split(":", 1)
                fields.append(("pages", pages.replace("-", "--")))
            else:
                vol = where
            if "(" in vol:
                fields.append(("volume", vol.split("(")[0]))
                fields.append(("number", vol.split("(")[1].rstrip(")")))
            elif vol:
                fields.append(("volume", vol))
        elif r["kind"] == "techreport":
            fields += [("institution", r["institution"]), ("number", r["number"])]
        elif r["kind"] == "incollection":
            fields += [("booktitle", r["booktitle"]), ("publisher", r["publisher"]),
                       ("pages", r["where"].replace("pp. ", "").replace("-", "--"))]
        else:
            fields.append(("publisher", r["publisher"]))
            if r["kind"] == "dataset":
                fields.append(("howpublished", "Dataset"))
        if r.get("doi"):
            fields.append(("doi", r["doi"]))
        if r.get("url"):
            fields.append(("url", r["url"]))
        note = []
        if r.get("licence"):
            note.append(f"Licence: {r['licence']}.")
        if r.get("note"):
            note.append(r["note"])
        note.append(f"Catalogue check ({r['check']}).")
        fields.append(("note", " ".join(note)))
        out.append(f"@{_BIB_TYPE[r['kind']]}{{{key},")
        out += [f"  {name:<12} = {{{_bib_escape(value)}}}," for name, value in fields]
        out += ["}", ""]
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    text = bibtex()
    if "--write" in argv:
        with open(BIB_FILE, "w", newline="", encoding="utf-8") as fh:
            fh.write(text)
        print(f"wrote {BIB_FILE} ({len(REFS)} entries)")
        return 0
    current = BIB_FILE.read_text(encoding="utf-8") if BIB_FILE.exists() else ""
    if current != text:
        print(f"{BIB_FILE} is out of date; run with --write", file=sys.stderr)
        return 1
    print(f"{BIB_FILE} is current ({len(REFS)} entries)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
