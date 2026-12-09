"""Tier 2 converters (IL, NY, MI, KY): status/type mapping and dropped rows on made-up wells.
Run: python tests/test_tier2.py"""
import os, sys, io, csv, json, glob, tempfile, datetime as dt
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "ingest"))
import std_il, std_ny, std_mi, std_ky
from std import read

ok, bad = [], []
def check(c, m): (ok if c else bad).append(m); print(("PASS " if c else "FAIL ") + m)
def ms(d): return int((dt.datetime.fromisoformat(d) - dt.datetime(1970, 1, 1)).total_seconds() * 1000) if d else None
soon = (dt.date.today() - dt.timedelta(days=30)).isoformat()
N = 3000
def many(base_fn, n=N): return [x for i in range(n) for x in base_fn(i)]
def run(mod, src, out): mod.main(src, out); return {r["api"]: r for p in glob.glob(out + "/*.csv") for r in read(p)}

with tempfile.TemporaryDirectory() as td:
    # ---- Illinois
    def il(i):
        a = lambda api, text, pd=None, cd=None, farm="Smith", num="1": {"a": dict(API_NUMBER=api, STATUS_TEXT=text, PERMIT_DATE=ms(pd), COMP_DATE=ms(cd),
            COMPANY_NAME="Made Up Oil", FARM_NAME=farm, FARM_NUM=num, TOTAL_DEPTH=3000, LATITUDE=38.5, LONGITUDE=-88.5, PERMIT_NUMBER=str(i)), "x": -88.5, "y": 38.5}
        return [a(f"12191{10000 + i:05d}00", "Oil Producer", "1990-01-01", "1990-03-01"),
                a(f"12191{30000 + i:05d}00", "Oil Producer, Plugged"),
                a(f"12191{50000 + i:05d}00", "Dry and Abandoned, Oil Shows, Plugged"),
                a(f"12191{70000 + i:05d}00", "Permit to Drill Issued", "1999-01-01"),
                a(f"12193{10000 + i:05d}00", "Permit to Drill Issued", soon),
                a(f"12193{30000 + i:05d}00", "Salt Water Disposal, Service Well")]
    json.dump(many(il), open(f"{td}/il.json", "w")); got = run(std_il, f"{td}/il.json", f"{td}/IL")
    check((got.get("12-191-10005", {}).get("status"), got.get("12-191-10005", {}).get("type"), got.get("12-191-10005", {}).get("county")) == ("active", "oil", "Wayne"), "IL oil producer, county name")
    check(got.get("12-191-30005", {}).get("status") == "plugged", "IL plugged producer")
    check((got.get("12-191-50005", {}).get("status"), got.get("12-191-50005", {}).get("kind")) == ("dry", "plug"), "IL plugged dry hole")
    check("12-191-70005" not in got, "IL 1999 permit dropped")
    check((got.get("12-193-10005", {}).get("status"), got.get("12-193-10005", {}).get("recent")) == ("permit", "1"), "IL recent permit kept")
    check(got.get("12-193-30005", {}).get("kind") == "swd", "IL SWD")
    # ---- New York
    cols = ["API Well Number", "Well Name", "Company Name", "Well Type", "Well Status ", "Permit Issued Date", "Date Spudded", "Date Well Completed",
            "Date Well Plugged", "Slant", "County", "Producing Field", "Surface Latitude", "Surface Longitude", "Bottom Hole Latitude", "Bottom Hole Longitude",
            "Measured Depth, ft", "Drilled Depth, ft", "True Vertical Depth, ft"]
    rows = []
    for i in range(N):
        rows += [[f"31003{10000 + i:05d}0000", "Perry 1-1", "Heritage", "GD", "AC", "01/02/2010", "02/01/2010", "", "", "Vertical", "Allegany", "Wellsville", "42.1", "-78.0", "", "", "2500", "", ""],
                 [f"31003{30000 + i:05d}0000", "Old 2", "Gone", "OD", "PA", "", "", "", "05/05/1980", "Vertical", "Allegany", "", "42.1", "-78.0", "", "", "", "", ""],
                 [f"31003{50000 + i:05d}0000", "Never 3", "X", "GD", "EX", "", "", "", "", "Vertical", "Allegany", "", "42.1", "-78.0", "", "", "", "", ""],
                 [f"31009{10000 + i:05d}0000", "Horiz 1H", "Y", "GD", "AC", "", "", "", "", "Horizontal", "Cattaraugus", "", "42.2", "-78.6", "42.21", "-78.62", "", "9000", ""]]
    buf = io.StringIO(); w = csv.writer(buf); w.writerow(cols); w.writerows(rows); open(f"{td}/ny.csv", "w").write(buf.getvalue())
    got = run(std_ny, f"{td}/ny.csv", f"{td}/NY")
    g = got.get("31-003-10005", {})
    check((g.get("status"), g.get("type"), g.get("spud_date"), g.get("td"), g.get("field")) == ("active", "gas", "2010-02-01", "2500", "Wellsville"), f"NY active gas {g}")
    check((got.get("31-003-30005", {}).get("status"), got.get("31-003-30005", {}).get("plug_date")) == ("plugged", "1980-05-05"), "NY plugged oil")
    check("31-003-50005" not in got, "NY expired permit dropped")
    h = got.get("31-009-10005", {})
    check((h.get("horizontal"), h.get("bh_lat"), h.get("bh_lon")) == ("1", "42.21", "-78.62"), "NY horizontal with bottom hole")
    # ---- Michigan
    def mi(i):
        a = lambda api, wt, ws, county="Osceola", pd=None: {"a": dict(api_num=api, WellType=wt, WellStatus=ws, WellNameFull=f"W {i}", WellName="W", WellNumber=str(i),
            CompanyName="Made Up", CountyName=county.upper(), Slant="V", DTD=4000, Y=44.0, X=-85.3, PermitDate=ms(pd), PermitNumber=str(i)), "x": -85.3, "y": 44.0}
        return [a(f"21133{10000 + i:05d}0000", "Oil Well", "Producing"),
                a(f"21133{30000 + i:05d}0000", "Dry Hole", "Plugging Approved"),
                a(f"21133{50000 + i:05d}0000", "Location", "Terminated Permit"),
                a(f"21133{70000 + i:05d}0000", "Part 625 Test Well", "Plugging Approved"),
                a(f"21133{90000 + i % 9000:05d}0000", "Natural Gas Well", "Orphan", county="")]
    json.dump(many(mi), open(f"{td}/mi.json", "w")); got = run(std_mi, f"{td}/mi.json", f"{td}/MI")
    check((got.get("21-133-10005", {}).get("status"), got.get("21-133-10005", {}).get("type")) == ("active", "oil"), "MI producing oil")
    check(got.get("21-133-30005", {}).get("status") == "dry", "MI plugged dry hole")
    check("21-133-50005" not in got, "MI terminated permit dropped")
    check((got.get("21-133-70005", {}).get("type"), got.get("21-133-70005", {}).get("kind")) == ("service", "plug"), "MI Part 625 test well -> service")
    o = got.get("21-133-90005", {})
    check((o.get("kind"), o.get("county")) == ("orphan", "Osceola"), "MI orphan, blank county filled")
    # ---- Kentucky
    def ky(i):
        a = lambda api, res, plugged=0, pd=None, bore="V", bogus=0: {"a": dict(API_Number=api, original_result_symbol=res, plugged=plugged, date_permit_issued=ms(pd),
            farm_name="BARKER", well_number=str(i), most_recent_operator="ALTERIA", county_name="MORGAN", north_latitude83=37.9, west_longitude83=83.25,
            bogus_location=bogus, bore_type=bore, total_depth=3000, pool_name="BIG SANDY"), "x": -83.25, "y": 37.9}
        return [a(f"16175{10000 + i:05d}", "GAS"), a(f"16175{30000 + i:05d}", "OIL", -1), a(f"16175{50000 + i:05d}", "D&A"),
                a(f"16175{70000 + i:05d}", "LOC", pd="2001-01-01"), a(f"16127{10000 + i:05d}", "LOC", pd=soon, bore="H"),
                a(f"16127{30000 + i:05d}", "TRM"), a(f"16127{50000 + i:05d}", "GAS", bogus=-1), a("", "GAS")]
    json.dump(many(ky), open(f"{td}/ky.json", "w")); got = run(std_ky, f"{td}/ky.json", f"{td}/KY")
    k = got.get("16-175-10005", {})
    check((k.get("status"), k.get("type"), k.get("county"), k.get("field"), k.get("lon")) == ("active", "gas", "Morgan", "Big Sandy", "-83.25"), f"KY gas well, west longitude negated {k}")
    check(got.get("16-175-30005", {}).get("status") == "plugged", "KY plugged oil well")
    check(got.get("16-175-50005", {}).get("status") == "dry", "KY D&A")
    check("16-175-70005" not in got, "KY stale location dropped")
    p = got.get("16-127-10005", {})
    check((p.get("status"), p.get("horizontal")) == ("permit", "1"), "KY recent horizontal permit")
    check("16-127-30005" not in got and "16-127-50005" not in got, "KY terminated permit and untrusted location dropped")

print(f"\n{len(ok)} passed, {len(bad)} failed")
sys.exit(1 if bad else 0)
