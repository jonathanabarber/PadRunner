"""Montana converter: status/type mapping, lease/well-no split, dropped rows, unchanged-data timestamp. Made-up wells.
Run: python tests/test_mt.py"""
import os, sys, json, glob, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "ingest"))
import std_mt
from std import read

ok, bad = [], []
def check(c, m): (ok if c else bad).append(m); print(("PASS " if c else "FAIL ") + m)

BASE = [  # api14, wellname, company, status, type, completed, dtd, prodfield, regfield, lon, lat
    ("25083212340000", "Sample Federal  12-1H", "Made Up Energy", "Producing", "Oil", "06/15/2014", 20500, "Elm Coulee", "", -104.25, 47.70),
    ("25085213450000", "Example State  2-16", "Made Up Energy", "Active Injection", "Injection - Disposal", "03/02/1998", 5400, None, "Wildcat Roosevelt", -104.60, 48.20),
    ("25001050000000", "Benj. C. Crowley  1", "Hagenbarth", "P&A - Approved", "Dry Hole", "01/08/1982", 812, None, "Wildcat Beaverhead", -112.70, 44.95),
    ("25091999990000", "New Pad  27-15-2HX", "Example Oil LLC", "Permit to Drill", "Oil", None, None, None, "Wildcat Sheridan", -104.55, 48.75),
    ("25075100010000", "Rancher  1", "Old Co.", "Water Well, Released", "Gas", "01/01/1976", 900, None, "Wildcat Powder River", -105.70, 45.30),
    ("25025200000000", "Never Drilled  1", "Example Oil LLC", "Expired, Not Released", "Oil", None, None, None, "", -104.40, 46.40),
    ("25035000010000", "Old Record  1", "Unknown", "Unknown", "Unknown", None, 0, None, "", -112.30, 48.60),
    ("25111000020000", "Shut Gas  3", "Example Gas", "Shut In", "Coal Bed Methane", "07/01/2005", 1500, None, "", -108.50, 45.80),
]
def feats(n=150, tweak=""):
    out = []
    for i in range(n):
        for b in BASE:
            api = b[0] if i == 0 else b[0][:5] + f"{(int(b[0][5:10]) + i * 7) % 100000:05d}" + "0000"
            a = dict(objectid=len(out) + 1, apiwellnumber=api, wellname=b[1] + tweak, companyname=b[2], status=b[3], type=b[4],
                     completed=b[5], dtd=b[6], productionfield=b[7], reg_field=b[8], quarter='" NE SW"')
            out.append({"a": a, "x": b[9], "y": b[10]})
    return out

with tempfile.TemporaryDirectory() as td:
    src = os.path.join(td, "wells.json"); out = os.path.join(td, "MT_wells")
    json.dump(feats(), open(src, "w"))
    std_mt.main(src, out)
    got = {r["api"]: r for p in glob.glob(out + "/*.csv") for r in read(p)}
    p = got.get("25-083-21234", {})
    check((p.get("lease"), p.get("well_no"), p.get("horizontal"), p.get("county"), p.get("field"), p.get("td"), p.get("completion_date")) ==
          ("Sample Federal", "12-1H", "1", "Richland", "Elm Coulee", "20500", "2014-06-15"), f"producing horizontal oil well {p}")
    check((p.get("status"), p.get("type"), p.get("kind")) == ("active", "oil", "well"), "producing -> active oil")
    s = got.get("25-085-21345", {})
    check((s.get("status"), s.get("type"), s.get("kind"), s.get("field")) == ("active", "swd", "swd", "Wildcat Roosevelt"), "active SWD, field falls back to reg_field")
    d = got.get("25-001-05000", {})
    check((d.get("status"), d.get("kind"), d.get("county"), d.get("name")) == ("dry", "plug", "Beaverhead", "Benj. C. Crowley 1"), f"P&A dry hole {d.get('status'), d.get('kind'), d.get('name')}")
    n = got.get("25-091-99999", {})
    check((n.get("status"), n.get("recent"), n.get("horizontal")) == ("permit", "1", "1"), "permit to drill -> permit, recent")
    w = got.get("25-075-10001", {})
    check((w.get("type"), w.get("kind")) == ("water_supply", "ws"), "released water well -> water supply")
    u = got.get("25-035-00001", {})
    check((u.get("status"), u.get("kind"), u.get("td")) == ("unknown", "oth", ""), "unknown record -> Other, zero depth blank")
    g = got.get("25-111-00002", {})
    check((g.get("status"), g.get("type"), g.get("county")) == ("shut_in", "gas", "Yellowstone"), "shut-in CBM -> shut-in gas")
    check("25-025-20000" not in got, "expired permit dropped")
    check(len(got) == 7 * 150, f"row count {len(got)}")
    m1 = json.load(open(out + ".meta.json"))
    check(m1["state"] == "MT" and m1["name"] == "MT Board of O&G" and m1["hash"], "meta written")
    m1["updated"] = "2026-01-01T00:00+00:00"; json.dump(m1, open(out + ".meta.json", "w"))
    std_mt.main(src, out)
    check(json.load(open(out + ".meta.json"))["updated"] == "2026-01-01T00:00+00:00", "same data -> timestamp kept")
    json.dump(feats(tweak="A"), open(src, "w")); std_mt.main(src, out)
    check(json.load(open(out + ".meta.json"))["updated"] != "2026-01-01T00:00+00:00", "changed data -> timestamp moves")
    json.dump(feats(n=10), open(src, "w"))
    try: std_mt.main(src, os.path.join(td, "MT2")); check(False, "too few rows refused")
    except SystemExit: check(not os.path.exists(os.path.join(td, "MT2")), "too few rows refused, nothing written")

print(f"\n{len(ok)} passed, {len(bad)} failed")
sys.exit(1 if bad else 0)
