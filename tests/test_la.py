"""Louisiana converter: status/product mapping, orphans, serial #, duplicates, parish names. Made-up wells.
Run: python tests/test_la.py"""
import os, sys, json, glob, tempfile, datetime as dt
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "ingest"))
import std_la
from std import read

ok, bad = [], []
def check(c, m): (ok if c else bad).append(m); print(("PASS " if c else "FAIL ") + m)
def ms(d): return int((dt.datetime.fromisoformat(d) - dt.datetime(1970, 1, 1) + dt.timedelta(hours=6)).total_seconds() * 1000) if d else None
soon = (dt.date.today() - dt.timedelta(days=30)).isoformat()
BASE = [  # api14, serial, name, num, legend, orphan, parish, lat, lon, permit, spud, comp, status_date, md
    ("17017370450000", 990001, "HA RA SUFF;STRIEF 8-5 HC", "001-ALT", "ACTIVE - PRODUCING  GAS", None, "CADDO", 32.40, -93.80, "2025-06-01", "2025-08-01", "2025-11-01", "2025-11-01", 17500),
    ("17059255350000", 237578, "PLACID FEE P", "A-4", "ACTIVE - PRODUCING  OIL", None, "LA SALLE", 31.70, -92.28, "2008-04-30", "2008-07-29", "2011-09-30", "2011-09-30", 2000),
    ("17081209060000", 237580, "SAMPLE", "003", "PERMIT EXPIRED", None, "RED RIVER", 32.22, -93.51, "2008-04-30", None, None, "2008-11-05", 10500),
    ("17023200010000", 990002, "STATE LEASE 100", "001", "ACT 404 ORPHAN WELL-ENG  OIL", "Y", "CAMERON", 29.80, -93.30, "1980-01-01", "1980-02-01", "1980-04-01", "2019-01-01", 9000),
    ("17075200020000", 990003, "OLD PLUG", "002", "PLUGGED AND ABANDONED  GAS", "Y", "PLAQUEMINES", 29.40, -89.60, "1970-01-01", "1970-02-01", None, "2015-05-05", 12000),
    ("17033200030000", 990004, "REMEDIATION", "003", "ACTIVE- INJECTION  AQUIFER REMEDIATION", None, "EAST BATON ROUGE", 30.45, -91.15, None, None, None, "2010-01-01", 300),
    ("17019200040000", 990005, "SWD KING", "001", "ACTIVE- INJECTION  PRODUCED SALT WATER", None, "CALCASIEU", 30.20, -93.25, None, "1999-01-01", None, "2001-01-01", 6000),
    ("17031276570000", 990006, "HA RA SUFF; GUY 8-5 HC", "1-ALT", "PERMITTED", None, "DE SOTO", 32.05, -93.70, soon, None, None, soon, 0),
    ("17031286580000", 990007, "HA RA SUFF; GUY 8-5 HC", "2-ALT", "PERMITTED", None, "DE SOTO", 32.05, -93.70, soon, soon, None, soon, 0),
    ("00000000000000", 2150, "ROBINSON", "A-4", "PLUGGED AND ABANDONED  NO PRODUCT SPECIFIED", None, "RED RIVER", 32.0, -93.4, None, None, None, None, 0),
    ("42419315270000", 241004, "VUB;BLACK STONE MINERALS H", "001", "DRY AND PLUGGED  NO PRODUCT SPECIFIED", None, "SABINE", 31.5, -93.6, None, None, None, None, 0),
]
def feats(n=1300):
    out = []
    for i in range(n):
        for b in BASE:
            api = b[0] if i == 0 or not b[0].startswith("17") else b[0][:5] + f"{(int(b[0][5:10]) + i) % 100000:05d}" + "0000"
            out.append({"a": dict(OBJECTID=len(out) + 1, API_NUM=api, WELL_SERIAL_NUM=b[1] + i, WELL_NAME=b[2], WELL_NUM=b[3], LEGEND_DESC=b[4],
                        ORPHANED_FLAG=b[5], PARISH_NAME=b[6], SURFACE_LAT_DEC_DEG=b[7], SURFACE_LONG_DEC_DEG=b[8], PERMIT_DATE=ms(b[9]),
                        SPUD_DATE=ms(b[10]), ORIGINAL_COMPLETION_DATE=ms(b[11]), WELL_STATUS_DATE=ms(b[12]), MEASURED_DEPTH=b[13],
                        ORG_OPER_NAME="MADE UP OPERATING LLC", FIELD_NAME="SAMPLE FIELD", GIS_UPD_DATE=1796810722000), "x": b[8], "y": b[7]})
    # an older duplicate record for the first well (sidetrack / re-permit) and one stray parish name
    out.append({"a": dict(out[0]["a"], API_NUM="17017370450100", LEGEND_DESC="PERMIT EXPIRED"), "x": -93.8, "y": 32.4})
    out.append({"a": dict(out[1]["a"], API_NUM="17059255350100", WELL_STATUS_DATE=ms("2000-01-01"), LEGEND_DESC="DRY AND PLUGGED  NO PRODUCT SPECIFIED"), "x": -92.28, "y": 31.7})
    out.append({"a": dict(out[6]["a"], API_NUM="17019299990000", PARISH_NAME="JEFFERSON DAVIS"), "x": -93.25, "y": 30.2})
    return out

with tempfile.TemporaryDirectory() as td:
    src = os.path.join(td, "wells.json"); out = os.path.join(td, "LA_wells")
    json.dump(feats(), open(src, "w")); std_la.main(src, out)
    got = {r["api"]: r for p in glob.glob(out + "/*.csv") for r in read(p)}
    h = got.get("17-017-37045", {})
    check((h.get("status"), h.get("type"), h.get("kind"), h.get("horizontal"), h.get("permit_no"), h.get("county"), h.get("td")) ==
          ("active", "gas", "well", "1", "990001", "Caddo", "17500"), f"active horizontal gas well {h}")
    p = got.get("17-059-25535", {})
    check((p.get("status"), p.get("type"), p.get("spud_date"), p.get("completion_date"), p.get("county")) == ("active", "oil", "2008-07-29", "2011-09-30", "La Salle"), "newer record wins over older duplicate")
    check("17-081-20906" not in got, "expired permit dropped")
    o = got.get("17-023-20001", {})
    check((o.get("kind"), o.get("status"), o.get("type")) == ("orphan", "inactive", "oil"), "Act 404 orphan -> orphan")
    g = got.get("17-075-20002", {})
    check((g.get("kind"), g.get("status"), g.get("plug_date")) == ("plug", "plugged", "2015-05-05"), "plugged well with orphan flag stays plugged")
    r = got.get("17-033-20003", {})
    check((r.get("type"), r.get("kind")) == ("service", "oth"), "aquifer remediation well -> Other")
    w = got.get("17-019-20004", {})
    check((w.get("type"), w.get("kind")) == ("swd", "swd"), "produced salt water injection -> SWD")
    a, b = got.get("17-031-27657", {}), got.get("17-031-28658", {})
    check((a.get("status"), a.get("recent"), b.get("status"), b.get("recent")) == ("permit", "1", "drilling", "1"), "permitted -> permit; permitted + spud -> drilling")
    check(not any(k.startswith(("00", "42")) for k in got), "no-API and Texas-API records dropped")
    check(got.get("17-019-29999", {}).get("county") == "Calcasieu", "stray parish name replaced by the usual one for that code")
    check(json.load(open(out + ".meta.json")) == {"state": "LA", "name": "LA SONRIS", "updated": "2026-12-09T10:05+00:00"}, "meta uses SONRIS rebuild time")

print(f"\n{len(ok)} passed, {len(bad)} failed")
sys.exit(1 if bad else 0)
