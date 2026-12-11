"""Colorado + Wyoming converters and the Canadian lease grouping in the app build, on made-up wells.
Run: python tests/test_cowy.py"""
import os, sys, datetime as dt
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "ingest"))
import std_co, std_wy
from build_app import ca_lease

ok, bad = [], []
def check(c, m): (ok if c else bad).append(m); print(("PASS " if c else "FAIL ") + m)
soon = (dt.date.today() - dt.timedelta(days=30)).isoformat()
by = lambda rows: {r["api"]: r for r in rows}

def co(api, stat, cls, sdate="2019-07-17", spud="2007-02-02", num="21-8", la=40.3, lo=-104.89):
    return dict(API_Label=api, Facil_Stat=stat, Well_Class=cls, Stat_Date=sdate, Spud_Date=spud, Well_Name="SUNMARKE-USX O", Well_Num=num,
                Operator="KERR MCGEE OIL & GAS ONSHORE LP", Field_Name="WATTENBERG", Max_MD=7450.0, Latitude=la, Longitude=lo)
rows, _ = std_co.convert([co("05-123-10001", "PR", "OW"), co("05-123-10002", "PA", "DA"), co("05-123-10003", "PA", "GW"),
    co("05-123-10004", "AL", "LO"), co("05-123-10005", "AP", "LO", sdate=soon), co("05-123-10006", "AP", "LO", sdate="2015-01-01"),
    co("05-045-10007", "SI", "GW", num="1-8H"), co("05-045-10008", "IJ", "ERI"), co("05-045-10009", "DG", "OW", sdate="2010-01-01"),
    co("05-045-10010", "PR", "OW", la=0, lo=0)])
g = by(rows)
a = g.get("05-123-10001", {})
check((a.get("status"), a.get("type"), a.get("county"), a.get("field"), a.get("lease"), a.get("well_no"), a.get("td")) ==
      ("active", "oil", "Weld", "Wattenberg", "SUNMARKE-USX O", "21-8", "7450"), f"CO producing oil well {a}")
check(g.get("05-123-10002", {}).get("status") == "dry" and g.get("05-123-10003", {}).get("status") == "plugged", "CO dry hole vs plugged gas well")
check("05-123-10004" not in g and "05-123-10006" not in g and g.get("05-123-10005", {}).get("status") == "permit", "CO abandoned location / old permit dropped, new permit kept")
s7 = g.get("05-045-10007", {})
check((s7.get("status"), s7.get("county"), s7.get("horizontal")) == ("shut_in", "Garfield", 1), f"CO shut-in gas well, H well number = horizontal {s7}")
check(g.get("05-045-10008", {}).get("type") == "injection", "CO injector")
check(g.get("05-045-10009", {}).get("status") == "inactive", "CO stale 'drilling' -> inactive")
check("05-045-10010" not in g, "CO well without a location dropped")

def wy(api, status, cls, sdate=20200101, spud=20100101, horiz="N", county="CAMPBELL", la=44.3, lo=-105.5, blat=0.0, blon=0.0):
    return {"a": dict(CAPINO=api, STATUS=status, WELL_CLASS=cls, STATUSDATE=sdate, FIRSTSPUD=spud, FIRSTCOMP=spud + 100, HORIZ_DIR=horiz,
        COUNTYTXT=county, LAT=la, LON=lo, BLAT=blat, BLON=blon, UNIT_LEASE="HOE", WN="1-14H", COMPANY="EOG", FIELD_NAME="WC", TD=12000),
        "x": lo, "y": la}
soon_i = int(soon.replace("-", ""))
rows, _, newest = std_wy.convert([wy("49-005-10001", "PO", "O", horiz="H", blat=44.32, blon=-105.5), wy("49-005-10002", "PA", "G"),
    wy("49-005-10003", "DH", "NA"), wy("49-005-10004", "EP", "O"), wy("49-005-10005", "AP", "O", sdate=soon_i), wy("49-005-10006", "SI", "GO"),
    wy("49-005-10007", "WD", "D"), wy("49-005-10008", "SR", "O"), wy("49-005-10009", "PG", "G", sdate=99990909, spud=20250106),
    wy("49-005-10010", "PO", "O", county="Campbel"), wy("49-005-10011", "WP", "O", sdate=20230105, spud=0)])
g = by(rows)
w = g.get("49-005-10001", {})
check((w.get("status"), w.get("type"), w.get("county"), w.get("field"), w.get("horizontal"), w.get("bh_lat"), w.get("td")) ==
      ("active", "oil", "Campbell", "", 1, 44.32, "12000"), f"WY horizontal producer with bottom hole {w}")
check(g.get("49-005-10002", {}).get("status") == "plugged" and g.get("49-005-10003", {}).get("status") == "dry", "WY plugged gas well, dry hole")
check("49-005-10004" not in g and g.get("49-005-10005", {}).get("status") == "permit", "WY expired permit dropped, recent permit kept")
check(g.get("49-005-10006", {}).get("type") == "oil_gas" and g.get("49-005-10007", {}).get("kind") == "swd", "WY gas+oil class, disposal well")
check(g.get("49-005-10008", {}).get("status") == "plugged", "WY subsequent report of abandonment = plugged")
check(g.get("49-005-10009", {}).get("plug_date", "") == "" and newest == "2025-02-06", f"WY bogus 9999 date ignored, snapshot date from newest spud or completion ({newest})")
check(g.get("49-005-10010", {}).get("county") == "Campbell", "WY county spelling taken from the majority")
check("49-005-10011" not in g, "WY old pending application dropped")

for n, want in [("PINE CLIFF CADILLAC 8-27-10-12", ("PINE CLIFF CADILLAC", "8-27-10-12")), ("595433 AVON HILL 1 30 30 22", ("595433 AVON HILL", "1 30 30 22")),
                ("SHELL ET AL HZ GROUNDBIRCH 102 HZ 4-21-48-4", ("SHELL ET AL HZ GROUNDBIRCH", "102 HZ 4-21-48-4")), ("Tundra Daly Sinclair", ("Tundra Daly Sinclair", "")),
                ("UNIT 2 WELL 14", ("UNIT 2 WELL 14", ""))]:
    check(ca_lease(n) == want, f"Canadian lease split {n!r} -> {ca_lease(n)}")

print(f"\n{len(ok)} passed, {len(bad)} failed")
sys.exit(1 if bad else 0)
