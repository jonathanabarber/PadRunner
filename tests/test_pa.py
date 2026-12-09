"""Pennsylvania converter: API from permit #, status/type mapping, orphans, permits, dropped rows. Made-up wells.
Run: python tests/test_pa.py"""
import os, sys, json, glob, tempfile, datetime as dt
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "ingest"))
import std_pa
from std import read

ok, bad = [], []
def check(c, m): (ok if c else bad).append(m); print(("PASS " if c else "FAIL ") + m)
def ms(d): return int((dt.datetime.fromisoformat(d) - dt.datetime(1970, 1, 1)).total_seconds() * 1000) if d else None
UNKNOWN = -5364662400000                          # 1800-01-01, DEP's "no date"
soon = (dt.date.today() - dt.timedelta(days=40)).isoformat()
BASE = [  # permit, name, operator, type, status, county, lat, lon, config, permit_date, spud, plugged, pad
    ("125-28000", "SAMPLE UNIT 5H", "MADE UP GAS LLC", "GAS", "Active", "Washington", 40.15, -80.25, "Horizontal Well", "2018-03-01", "2018-05-02", None, "SAMPLE PAD"),
    ("083-02072", "WOMMER 06", "CURTIS OIL INC", "OIL", "Active", "McKean", 41.95, -78.50, "Vertical Well", "1986-07-28", "UNK", None, None),
    ("083-09286", "BURNS F31 99", "QUAKER STATE CORP", "OIL", "Plugged OG Well", "McKEAN", 41.96, -78.46, "Vertical Well", None, "UNK", "1992-01-14", None),
    ("121-40000", "OLD LEASE 3", "UNKNOWN", "OIL", "DEP Orphan List", "Venango", 41.40, -79.70, "Vertical Well", None, None, None, None),
    ("115-22000", "NEW PAD 1H", "EXAMPLE ENERGY", "GAS", "Active", "Susquehanna", 41.80, -75.90, "Horizontal Well", soon, None, None, "NEW PAD"),
    ("065-20000", "DRY ONE 1", "EXAMPLE OIL", "DRY HOLE", "Plugged OG Well", "Jefferson", 41.10, -79.00, "Vertical Well", "1975-01-01", "1975-02-01", "1975-03-01", None),
    ("123-30000", "WASTE 1", "WATER CO", "WASTE DISPOSAL", "Active", "Warren", 41.85, -79.30, "Vertical Well", "1990-01-01", "1990-02-01", None, None),
    ("059-29999", "NEVER 1", "EXAMPLE ENERGY", "GAS", "Operator Reported Not Drilled", "Greene", 39.90, -80.20, "Vertical Well", "2020-01-01", None, None, None),
]
def feats(n=1500):
    out = []
    for i in range(n):
        for b in BASE:
            permit = b[0] if i == 0 else f"{b[0][:3]}-{(int(b[0][4:]) + i) % 100000:05d}"
            out.append({"a": dict(OBJECTID=len(out) + 1, PERMIT_NUMBER=permit, WELL_NAME=b[1], OPERATOR=b[2], WELL_TYPE=b[3], WELL_STATUS=b[4],
                        COUNTY=b[5], LATITUDE=b[6], LONGITUDE=b[7], WELL_CONFIG_CODE=b[8], PERMIT_DATE=ms(b[9]),
                        SPUD_DATE=UNKNOWN if b[10] == "UNK" else ms(b[10]), DATE_PLUGGED=ms(b[11]), WELL_PAD_NAME=b[12]), "x": b[7], "y": b[6]})
    return out

with tempfile.TemporaryDirectory() as td:
    src = os.path.join(td, "wells.json"); out = os.path.join(td, "PA_wells")
    json.dump(feats(), open(src, "w")); std_pa.main(src, out)
    got = {r["api"]: r for p in glob.glob(out + "/*.csv") for r in read(p)}
    h = got.get("37-125-28000", {})
    check((h.get("status"), h.get("type"), h.get("horizontal"), h.get("lease"), h.get("well_no"), h.get("field"), h.get("spud_date"), h.get("county")) ==
          ("active", "gas", "1", "SAMPLE UNIT", "5H", "SAMPLE PAD", "2018-05-02", "Washington"), f"active horizontal gas well {h}")
    w = got.get("37-083-02072", {})
    check((w.get("status"), w.get("spud_date"), w.get("well_no"), w.get("county")) == ("active", "", "06", "McKean"), f"1800-01-01 spud blank {w.get('spud_date'), w.get('county')}")
    p = got.get("37-083-09286", {})
    check((p.get("status"), p.get("kind"), p.get("plug_date"), p.get("county")) == ("plugged", "plug", "1992-01-14", "McKean"), "plugged, county name normalised")
    o = got.get("37-121-40000", {})
    check((o.get("kind"), o.get("status")) == ("orphan", "inactive"), "DEP orphan list -> orphan")
    n = got.get("37-115-22000", {})
    check((n.get("status"), n.get("recent")) == ("permit", "1"), "active, recently permitted, no spud -> permit")
    d = got.get("37-065-20000", {})
    check((d.get("status"), d.get("kind")) == ("dry", "plug"), "plugged dry hole -> dry")
    s = got.get("37-123-30000", {})
    check((s.get("type"), s.get("kind")) == ("swd", "swd"), "waste disposal -> SWD")
    check("37-059-29999" not in got, "operator reported not drilled dropped")
    check(len(got) == 7 * 1500, f"row count {len(got)}")

print(f"\n{len(ok)} passed, {len(bad)} failed")
sys.exit(1 if bad else 0)
