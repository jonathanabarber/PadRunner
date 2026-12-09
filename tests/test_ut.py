"""Utah converter: status/type mapping, dates, freshness from layer.json. Made-up wells.
Run: python tests/test_ut.py"""
import os, sys, json, glob, tempfile, datetime as dt
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "ingest"))
import std_ut
from std import read

ok, bad = [], []
def check(c, m): (ok if c else bad).append(m); print(("PASS " if c else "FAIL ") + m)
def ms(d): return int((dt.datetime.fromisoformat(d) - dt.datetime(1970, 1, 1) + dt.timedelta(hours=7)).total_seconds() * 1000) if d else None
BASE = [  # api, name, op, field, county, lat, lon, status, type, horiz, comp, abandon, conf
    ("4301351907", "Blackbuck 4-5-26-4H", "WEM OPERATING", "ALTAMONT", "DUCHESNE", 40.30, -110.20, "Drilling", "Oil Well", "Y", None, None, "Yes"),
    ("4304730038", "Lambert Fed 1", "MADE UP OIL", "MONUMENT BUTTE", "UINTAH", 40.10, -109.90, "Producing", "Oil Well", "N", "1995-06-01", None, "No"),
    ("4305530038", "Tanner 1-27", "Beard Oil Company", "WILDCAT", "WAYNE", 38.34, -111.56, "Plugged & Abandoned", "Dry Hole", "N", "1990-09-01", "1999-06-18", "No"),
    ("4300730061", "Federal 1-19", "SOMEONE", "UNDESIGNATED", "CARBON", 39.51, -110.61, "Location Abandoned - APD rescinded", "Gas Well", "N", None, None, "No"),
    ("4304740000", "Disposal 2", "WATER CO", "NATURAL BUTTES", "UINTAH", 40.00, -109.50, "Active", "Water Disposal Well", "N", "2005-01-01", None, "No"),
    ("4301330459", "Ute Tribal 1-34", "Gulf Oil Corporation", "ALTAMONT", "DUCHESNE", 40.35, -110.30, "Drilling Operations Suspended", "Oil Well", "N", None, None, "No"),
    ("4303760000", "Aneth Unit 22", "UNIT OPERATOR", "GREATER ANETH", "SAN JUAN", 37.25, -109.30, "Shut-in", "Water Injection Well", "N", "1960-01-01", None, "No"),
]
def feats(n=1000):
    out = []
    for i in range(n):
        for b in BASE:
            api = b[0] if i == 0 else b[0][:5] + f"{(int(b[0][5:]) + i * 3) % 100000:05d}"
            out.append({"a": dict(OBJECTID=len(out) + 1, API=api, WellName=b[1], Operator=b[2], FieldName=b[3] + "      ", County=b[4], Latitude=b[5], Longitude=b[6],
                        WellStatus=b[7], WellType=b[8], Dir_Horiz=b[9], OrigComplDate=ms(b[10]), AbandonDate=ms(b[11]), Confidential=b[12]), "x": b[6], "y": b[5]})
    return out

with tempfile.TemporaryDirectory() as td:
    src = os.path.join(td, "wells.json"); out = os.path.join(td, "UT_wells")
    json.dump(feats(), open(src, "w")); json.dump({"editingInfo": {"dataLastEditDate": 1796818606217}}, open(os.path.join(td, "layer.json"), "w"))
    std_ut.main(src, out)
    got = {r["api"]: r for p in glob.glob(out + "/*.csv") for r in read(p)}
    b = got.get("43-013-51907", {})
    check((b.get("status"), b.get("horizontal"), b.get("recent"), b.get("lease"), b.get("well_no"), b.get("field"), b.get("county")) ==
          ("drilling", "1", "1", "Blackbuck", "4-5-26-4H", "Altamont", "Duchesne"), f"drilling horizontal {b}")
    l = got.get("43-047-30038", {})
    check((l.get("status"), l.get("type"), l.get("completion_date")) == ("active", "oil", "1995-06-01"), "producing oil well")
    t = got.get("43-055-30038", {})
    check((t.get("status"), t.get("kind"), t.get("plug_date"), t.get("field")) == ("dry", "plug", "1999-06-18", ""), "P&A dry hole, wildcat field blank")
    check("43-007-30061" not in got, "rescinded APD dropped")
    d = got.get("43-047-40000", {})
    check((d.get("type"), d.get("kind")) == ("swd", "swd"), "water disposal -> SWD")
    g = got.get("43-013-30459", {})
    check((g.get("status"), g.get("recent")) == ("inactive", "0"), "suspended drilling -> inactive")
    a = got.get("43-037-60000", {})
    check((a.get("status"), a.get("type"), a.get("kind")) == ("shut_in", "injection", "swd"), "shut-in injector")
    check(json.load(open(out + ".meta.json"))["updated"] == "2026-12-09T12:16+00:00", "freshness from layer editingInfo")
    check(len(got) == 6 * 1000, f"row count {len(got)}")

print(f"\n{len(ok)} passed, {len(bad)} failed")
sys.exit(1 if bad else 0)
