#!/usr/bin/env python
"""Standard-library-only xlsx -> CSV dumper.

Usage: python -I xlsx_dump.py file1.xlsx [file2.xlsx ...]
Writes <dir of xlsx>/csv/<stem>__<sanitised sheet name>.csv for every sheet,
preserving the cell grid (row/col positions; empty cells blank, from A1).
Cached values of formula cells are written. Floats keep full precision (repr).
Merged cells: only the top-left cell holds a value; others are blank.
Also prints per-sheet info and any chart/media parts in the zip.
"""
import csv
import os
import re
import sys
import zipfile
import xml.etree.ElementTree as ET

NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
      "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
      "rel": "http://schemas.openxmlformats.org/package/2006/relationships"}
M = "{%s}" % NS["m"]


def col_index(ref):
    letters = re.match(r"[A-Z]+", ref).group(0)
    n = 0
    for ch in letters:
        n = n * 26 + ord(ch) - 64
    return n - 1


def row_index(ref):
    return int(re.search(r"\d+", ref).group(0)) - 1


def sanitise(name):
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", name).strip("_") or "sheet"


def shared_strings(z):
    if "xl/sharedStrings.xml" not in z.namelist():
        return []
    root = ET.fromstring(z.read("xl/sharedStrings.xml"))
    out = []
    for si in root.findall("m:si", NS):
        out.append("".join(t.text or "" for t in si.iter(M + "t")))
    return out


def fmt_num(s):
    # keep the stored text as is (full precision), normalise nothing
    return s


def sheet_grid(z, path, sst):
    root = ET.fromstring(z.read(path))
    cells = {}
    for c in root.iter(M + "c"):
        ref = c.get("r")
        t = c.get("t")
        v = c.find("m:v", NS)
        val = ""
        if t == "inlineStr":
            val = "".join(x.text or "" for x in c.iter(M + "t"))
        elif v is not None and v.text is not None:
            if t == "s":
                val = sst[int(v.text)]
            elif t == "b":
                val = "TRUE" if v.text == "1" else "FALSE"
            elif t in ("str", "e"):
                val = v.text
            else:
                val = fmt_num(v.text)
        if val != "":
            cells[(row_index(ref), col_index(ref))] = val
    merged = [m.get("ref") for m in root.iter(M + "mergeCell")]
    return cells, merged


def dump(xlsx):
    z = zipfile.ZipFile(xlsx)
    names = z.namelist()
    wb = ET.fromstring(z.read("xl/workbook.xml"))
    rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
    rmap = {r.get("Id"): r.get("Target") for r in rels.findall("rel:Relationship", NS)}
    sst = shared_strings(z)
    outdir = os.path.join(os.path.dirname(os.path.abspath(xlsx)), "csv")
    os.makedirs(outdir, exist_ok=True)
    stem = os.path.splitext(os.path.basename(xlsx))[0]
    info = []
    for sh in wb.find("m:sheets", NS):
        name = sh.get("name")
        rid = sh.get("{%s}id" % NS["r"])
        target = rmap[rid]
        path = target.lstrip("/") if target.startswith("/") else "xl/" + target
        cells, merged = sheet_grid(z, path, sst)
        nrows = max((r for r, _ in cells), default=-1) + 1
        ncols = max((c for _, c in cells), default=-1) + 1
        out = os.path.join(outdir, "%s__%s.csv" % (stem, sanitise(name)))
        with open(out, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            for r in range(nrows):
                w.writerow([cells.get((r, c), "") for c in range(ncols)])
        info.append((name, nrows, ncols, len(merged), out))
    extras = [n for n in names if n.startswith(("xl/charts/", "xl/media/", "xl/drawings/"))]
    return info, extras


if __name__ == "__main__":
    for p in sys.argv[1:]:
        info, extras = dump(p)
        print(p)
        for name, nr, nc, nm, out in info:
            print("  sheet=%r rows=%d cols=%d merged=%d -> %s" % (name, nr, nc, nm, out))
        if extras:
            print("  zip parts:", extras)
