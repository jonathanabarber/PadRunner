"""California converter: status/type mapping, dropped rows, header variants, zip input. Made-up sample wells.
Run: python tests/test_ca.py"""
import csv, io, os, sys, json, zipfile, tempfile, glob
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "ingest"))
import std_ca
from std import read

HDR = ["Place", "OBJECTID", "API", "LeaseName", "WellNumber", "WellDesignation", "WellStatus", "WellType", "WellTypeLabel",
       "OperatorCode", "OperatorName", "FieldName", "AreaName", "District", "CountyName", "Section", "Township", "Range",
       "BaseMeridian", "Latitude", "Longitude", "GISSource", "isConfidential", "isDirectionallyDrilled", "SpudDate", "inHPZ", "WellSymbol"]
SAMPLE = [  # API, lease, well no, designation, status, type, operator, field, county, lat, lon, conf, spud
    ("0402912345", "Sample Fee", "101", "Sample Fee 101", "Active", "OG", "Made Up Oil Co.", "Midway-Sunset", "KERN", 35.21, -119.62, "N", "03/14/2011"),
    ("0402912346", "Sample Fee", "WD-1", "Sample Fee WD-1", "Idle", "WD", "Made Up Oil Co.", "Midway-Sunset", "KERN", 35.22, -119.63, "N", ""),
    ("0403712000", "Harbor Unit", "7", "Harbor Unit 7", "Plugged", "DH", "Coastal Test LLC", "null", "Los Angeles", 33.76, -118.21, "N", "1/5/1958 12:00:00 AM"),
    ("0411100001", "Channel State", "3", "Channel State 3", "Permitted", "OG", "Offshore Example Inc.", "Rincon", "Ventura", 34.35, -119.42, "Y", "null"),
    ("0402100002", "Angel Slough", "2-1", "Angel Slough 2-1", "PluggedOnly", "DG", "Example Gas", "Afton Gas", "Glenn", 39.449, -121.946, "N", "02/17/1988"),
    ("0402999999", "Never Drilled", "1", "Never Drilled 1", "Canceled", "OG", "Made Up Oil Co.", "", "Kern", 35.3, -119.6, "N", ""),
    ("0402999998", "No Location", "1", "No Location 1", "Active", "OG", "Made Up Oil Co.", "", "Kern", "", "", "N", ""),
    ("0408300003", "Old Record", "1", "1", "Unknown", "UNK", "Unknown Operator", "", "Santa Barbara", 34.9, -120.4, "N", ""),
]
ok, bad = [], []
def check(c, m): (ok if c else bad).append(m); print(("PASS " if c else "FAIL ") + m)

def rows(header=HDR, n_copies=200):
    out = []
    for i in range(n_copies):
        for s in SAMPLE:
            api = s[0] if i == 0 else s[0][:5] + f"{(int(s[0][5:]) + i * 13) % 100000:05d}"
            d = dict.fromkeys(HDR, "")
            d.update(API=api, LeaseName=s[1], WellNumber=s[2], WellDesignation=s[3], WellStatus=s[4], WellType=s[5], OperatorName=s[6],
                     FieldName=s[7], CountyName=s[8], Latitude=s[9], Longitude=s[10], isConfidential=s[11], SpudDate=s[12])
            out.append([d[h] for h in HDR])
    return [header] + out

with tempfile.TemporaryDirectory() as td:
    # zipped CSV, as the CalGEM portal serves it
    buf = io.StringIO(); csv.writer(buf).writerows(rows())
    zp = os.path.join(td, "AllWells_table.zip")
    with zipfile.ZipFile(zp, "w") as z: z.writestr("AllWells_table.csv", "﻿" + buf.getvalue())
    json.dump({"modified": 1796808627945}, open(os.path.join(td, "item.json"), "w"))
    out = os.path.join(td, "CA_wells")
    std_ca.main(zp, out)
    got = {r["api"]: r for p in glob.glob(out + "/*.csv") for r in read(p)}
    meta = json.load(open(out + ".meta.json"))
    check(meta == {"state": "CA", "name": "CA CalGEM", "updated": "2026-12-09T09:30+00:00"}, f"meta uses portal modified time {meta}")
    check(sorted(os.path.basename(p) for p in glob.glob(out + "/*.csv")) == ["021.csv", "029.csv", "037.csv", "083.csv", "111.csv"], "one file per county code")
    a = got.get("04-029-12345", {})
    check((a.get("status"), a.get("type"), a.get("kind"), a.get("county"), a.get("spud_date")) == ("active", "oil_gas", "well", "Kern", "2011-03-14"), f"active oil well {a}")
    check(a.get("name") == "Sample Fee 101" and a.get("lease") == "Sample Fee" and a.get("well_no") == "101", "name / lease / well no")
    w = got.get("04-029-12346", {})
    check((w.get("status"), w.get("type"), w.get("kind")) == ("inactive", "swd", "swd"), f"idle water disposal -> SWD {w.get('status'), w.get('type'), w.get('kind')}")
    d = got.get("04-037-12000", {})
    check((d.get("status"), d.get("kind"), d.get("field"), d.get("spud_date")) == ("dry", "plug", "", "1958-01-05"), f"plugged dry hole, 'null' field blank {d.get('status'), d.get('kind'), d.get('field'), d.get('spud_date')}")
    p = got.get("04-111-00001", {})
    check((p.get("status"), p.get("recent"), p.get("spud_date")) == ("permit", "1", ""), "permitted offshore-state-waters well kept, recent")
    g = got.get("04-021-00002", {})
    check((g.get("status"), g.get("type"), g.get("kind")) == ("plugged", "gas", "plug"), "PluggedOnly -> plugged")
    u = got.get("04-083-00003", {})
    check((u.get("status"), u.get("kind"), u.get("name")) == ("unknown", "oth", "Old Record 1"), f"unknown old record -> Other, name built from lease {u.get('name')}")
    check("04-029-99999" not in got, "canceled permit dropped")
    check("04-029-99998" not in got, "no-location well dropped")
    check(len(got) == 6 * 200, f"row count {len(got)}")

    # plain CSV with spaced headers (Hub / readme style)
    spaced = [h.replace("LeaseName", "Lease Name").replace("WellStatus", "Well Status").replace("WellType", "Well Type") for h in HDR]
    cp = os.path.join(td, "wells.csv")
    with open(cp, "w", newline="") as f: csv.writer(f).writerows(rows(spaced))
    out2 = os.path.join(td, "CA2")
    std_ca.main(cp, out2)
    got2 = {r["api"]: r for p in glob.glob(out2 + "/*.csv") for r in read(p)}
    check(got2.get("04-029-12346", {}).get("type") == "swd" and got2.get("04-029-12345", {}).get("lease") == "Sample Fee", "spaced headers + plain CSV work")

    # header change -> refuse to overwrite
    broken = os.path.join(td, "broken.csv")
    with open(broken, "w", newline="") as f: csv.writer(f).writerows([["Foo", "Bar"]] + [["1", "2"]] * 5000)
    try: std_ca.main(broken, os.path.join(td, "CA3")); check(False, "broken headers refused")
    except SystemExit: check(not os.path.exists(os.path.join(td, "CA3")), "broken headers refused, nothing written")

print(f"\n{len(ok)} passed, {len(bad)} failed")
sys.exit(1 if bad else 0)
