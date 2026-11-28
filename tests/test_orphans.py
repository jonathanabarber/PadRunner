"""Synthetic RRC orphan list -> store/export, including removal when a well leaves the list."""
import io, json, os, subprocess, sys, tempfile, zipfile
import openpyxl
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def make(rows):
    wb = openpyxl.Workbook(); ws = wb.active
    ws.append(["Orphan Wells with Delinquent P-5 > 12 Months"]); ws.append([])
    ws.append(["District", "County", "API No", "Operator Name", "Lease Name", "Well No", "Well Type", "Field Name"])
    for r in rows: ws.append(r)
    b = io.BytesIO(); wb.save(b)
    z = io.BytesIO()
    with zipfile.ZipFile(z, "w") as zf: zf.writestr("OrphanWells.xlsx", b.getvalue())
    return z.getvalue()


with tempfile.TemporaryDirectory() as td:
    sp = os.path.join(td, "p.json")
    json.dump({"0900001": {"status_no": "0900001", "api": "42-329-41111", "lease": "PERMIT A", "issued": "2026-11-20", "lat": 31.9, "lon": -102.1}}, open(sp, "w"))
    f1 = os.path.join(td, "o1.zip"); open(f1, "wb").write(make([
        ["08", "MIDLAND", "329-41111", "GONE OIL CO", "PERMIT A", "1", "OIL", "SPRABERRY"],
        ["08", "ECTOR", "13512345", "DEFUNCT LLC", "OLD LEASE", "2", "GAS", "X"],
        ["7C", "UPTON", "4246199999", "BUSTED INC", "TANK FARM", "3", "OIL", "Y"]]))
    run = lambda f: subprocess.run([sys.executable, "ingest/rrc_orphans.py", "--file", f, "--store", sp, "--out", os.path.join(td, "o")], cwd=ROOT, capture_output=True, text=True)
    r = run(f1); print(r.stdout.strip(), r.stderr.strip()[-300:])
    st = json.load(open(sp))
    assert st["0900001"]["orphan"] is True
    assert "O13512345" in st and st["O13512345"]["county"] == "Ector" and st["O13512345"]["api"] == "42-135-12345"
    assert "O46199999" in st and st["O46199999"]["county"] == "Upton"
    rows = json.load(open(os.path.join(td, "o", "wells.json")))
    F = rows["fields"]; i = F.index("orphan")
    assert sum(r[i] for r in rows["rows"]) == 3, rows["rows"]
    f2 = os.path.join(td, "o2.zip"); open(f2, "wb").write(make([["08", "ECTOR", "13512345", "DEFUNCT LLC", "OLD LEASE", "2", "GAS", "X"]]))
    r = run(f2); print(r.stdout.strip())
    st = json.load(open(sp))
    assert "O46199999" not in st and "orphan" not in st["0900001"] and "O13512345" in st
    print("PASS orphan list: parse (8/10-digit and county+5 APIs), flag tracked permits, add new, drop plugged")
