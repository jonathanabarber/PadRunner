"""Ohio converter: status/symbol mapping, orphans, bottom holes, names. Made-up wells.
Run: python tests/test_oh.py"""
import os, sys, json, glob, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "ingest"))
import std_oh
from std import read

ok, bad = [], []
def check(c, m): (ok if c else bad).append(m); print(("PASS " if c else "FAIL ") + m)
BASE = [  # api, symbol, status, reas, county, op, name, no, slant, lat, lon, bhlat, bhlon, form, program
    ("34013210000000", "Gas", "Producing", "PR", "BELMONT", "MADE UP UTICA LLC", "SAMPLE PAD     5H", "5H", "H", 40.05, -81.00, 40.08, -81.02, "UTICA-POINT PLEASANT", None),
    ("34001200010000", "Dry hole with gas show", "Field Inspected, Well Not Found", "", "ADAMS", "UNREGISTERED OWNER", "ELLISON FRANK     1", "1", "V", 38.70, -83.60, None, None, None, "Referred"),
    ("34001300020000", "Dry hole", "Plugged and Abandoned", "DA", "ADAMS", "UNREGISTERED OWNER", "JOHNSON TREBER     1", "1", "V", 38.71, -83.53, 0, 0, "TRENTON LIMESTONE", "Referred"),
    ("34031200030000", "Oil and gas", "Orphan Well - Ready", "ORPH", "COSHOCTON", "UNKNOWN OWNER", "OLD FARM     2", "2", "V", 40.30, -81.90, None, None, "CLINTON", "Traditional Program Scheduled"),
    ("34167200040000", "Injection", "Active Injection", "", "WASHINGTON", "BRINE CO", "DISPOSAL     1", "1", "V", 39.45, -81.40, None, None, None, None),
    ("34067200050000", "Gas", "Well Permitted", "", "HARRISON", "MADE UP UTICA LLC", "NEW PAD     1H", "1H", "H", 40.25, -81.05, 40.27, -81.07, None, None),
    ("34099200060000", "Gas", "Expired Permit", "", "MAHONING", "MADE UP UTICA LLC", "NEVER     1", "1", "V", 41.00, -80.70, None, None, None, None),
    ("34089200070000", "Gas", "Producing", "DM", "LICKING", "HOMEOWNER", "HOUSE GAS     1", "1", "V", 40.05, -82.40, None, None, "CLINTON", None),
    ("34075300080000", "Gas with oil show", "Producing", "PR", "HOLMES", "HELMS OIL", "GRIFFITHS 5", "5", "V", 40.55, -81.90, None, None, None, None),
    ("34119300090000", "Plugged oil and gas", "Plugged and Abandoned", "PARL", "MUSKINGUM", "OLD CO", "SMITH #4", "4", "V", 39.95, -82.00, None, None, None, None),
]
def feats(n=1500):
    out = []
    for i in range(n):
        for b in BASE:
            api = b[0] if i == 0 else b[0][:5] + f"{(int(b[0][5:10]) + i) % 100000:05d}" + "0000"
            out.append({"a": dict(OBJECTID=len(out) + 1, API_WELLNO=api, MapSymbol_DESC=b[1], WL_STATUS_DESC=b[2], STATUS_REAS=b[3], WL_CNTY=b[4],
                        CO_NAME=b[5], WELL_NM=b[6], WELL_NO=b[7], SLANT=b[8], WH_LAT=b[9], WH_LONG=b[10], BH_LAT=b[11], BH_LONG=b[12],
                        ProducingFormation1=b[13], OrphanWellProgramStatus=b[14]), "x": b[10], "y": b[9]})
    return out

with tempfile.TemporaryDirectory() as td:
    src = os.path.join(td, "wells.json"); out = os.path.join(td, "OH_wells")
    json.dump(feats(), open(src, "w")); std_oh.main(src, out)
    got = {r["api"]: r for p in glob.glob(out + "/*.csv") for r in read(p)}
    u = got.get("34-013-21000", {})
    check((u.get("name"), u.get("lease"), u.get("well_no"), u.get("status"), u.get("type"), u.get("horizontal"), u.get("bh_lat"), u.get("bh_lon"), u.get("county"), u.get("field")) ==
          ("SAMPLE PAD 5H", "SAMPLE PAD", "5H", "active", "gas", "1", "40.08", "-81.02", "Belmont", "UTICA-POINT PLEASANT"), f"producing Utica horizontal with bottom hole {u}")
    n = got.get("34-001-20001", {})
    check((n.get("status"), n.get("kind"), n.get("operator")) == ("unknown", "orphan", ""), f"not-found well in orphan program -> orphan, placeholder operator blank {n.get('status'), n.get('kind')}")
    d = got.get("34-001-30002", {})
    check((d.get("status"), d.get("kind"), d.get("bh_lat")) == ("dry", "plug", ""), "plugged dry hole, 0/0 bottom hole ignored")
    o = got.get("34-031-20003", {})
    check((o.get("kind"), o.get("type")) == ("orphan", "oil_gas"), "orphan well - ready -> orphan")
    s = got.get("34-167-20004", {})
    check((s.get("status"), s.get("type"), s.get("kind")) == ("active", "swd", "swd"), "active injection -> SWD")
    p = got.get("34-067-20005", {})
    check((p.get("status"), p.get("recent"), p.get("horizontal")) == ("permit", "1", "1"), "well permitted -> permit, recent")
    check("34-099-20006" not in got, "expired permit dropped")
    h = got.get("34-089-20007", {})
    check((h.get("type"), h.get("status")) == ("gas", "active"), "domestic well -> active gas")
    g = got.get("34-075-30008", {})
    check((g.get("type"), g.get("name"), g.get("lease")) == ("gas", "GRIFFITHS 5", "GRIFFITHS"), f"gas with oil show -> gas; number not repeated {g.get('type'), g.get('name')}")
    m = got.get("34-119-30009", {})
    check((m.get("type"), m.get("status"), m.get("name")) == ("oil_gas", "plugged", "SMITH 4"), f"plugged oil and gas; '#4' handled {m.get('type'), m.get('name')}")
    check(len(got) == 9 * 1500, f"row count {len(got)}")

print(f"\n{len(ok)} passed, {len(bad)} failed")
sys.exit(1 if bad else 0)
