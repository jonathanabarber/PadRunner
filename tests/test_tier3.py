"""Tier 3 converters (FL, SD): status/type mapping and dropped rows on made-up wells.
Run: python tests/test_tier3.py"""
import os, sys, json, glob, tempfile, datetime as dt
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "ingest"))
import std_fl, std_sd
from std import read

ok, bad = [], []
def check(c, m): (ok if c else bad).append(m); print(("PASS " if c else "FAIL ") + m)
def ms(d): return int((dt.datetime.fromisoformat(d) - dt.datetime(1970, 1, 1)).total_seconds() * 1000) if d else None
soon = (dt.date.today() - dt.timedelta(days=30)).isoformat()
N = 400
def run(mod, src, out): mod.main(src, out); return {r["api"]: r for p in glob.glob(out + "/*.csv") for r in read(p)}

with tempfile.TemporaryDirectory() as td:
    def fl(i):
        a = lambda api, cur, hist, pd=None, name="GCRC #8", county="COLLIER": {"a": dict(API_NO=api, CURRENT_STATUS=cur, HISTORICAL_STATUS=hist,
            ISSUE_DATE=ms(pd), SPUD_DATE=ms("1990-01-01") if cur != "N/D" else None, WELL_NAME=name, COMPANY="Made Up Oil", COUNTY=county,
            OIL_FIELD="SUNNILAND", LATITUDE=26.28, LONGITUDE=-81.35, MD=11576, PERMITNO=str(i)), "x": -81.35, "y": 26.28}
        return [a(f"09021{10000 + i:05d}", "PROD", "PRODUCER"), a(f"09021{20000 + i:05d}", "DRY HOLE/P&A", "DRY HOLE"),
                a(f"09021{30000 + i:05d}", "PROD/P&A", "PRODUCER/P&A"), a(f"09021{40000 + i:05d}", "SWD", "SWD SERVICE"),
                a(f"09021{50000 + i:05d}", "N/D", "NEVER DRILLED", "1999-01-01"), a(f"09033{10000 + i:05d}", "PENDING", "", soon, county="SANTA ROSA"),
                a(f"09033{20000 + i:05d}", "EXPIRED", "Expired"), a(f"09033{30000 + i:05d}", "PROD/TA", "PRODUCER/TA"),
                a(f"09033{40000 + i:05d}", "INJ", "PRODUCER/INJ"), a(f"09033{50000 + i:05d}", "P&A", "PRODUCER/SWD")]
    json.dump([x for i in range(N) for x in fl(i)], open(f"{td}/fl.json", "w")); got = run(std_fl, f"{td}/fl.json", f"{td}/FL")
    g = got.get("09-021-10005", {})
    check((g.get("status"), g.get("type"), g.get("county"), g.get("field"), g.get("lease"), g.get("well_no")) == ("active", "oil", "Collier", "Sunniland", "GCRC", "8"), f"FL producer {g}")
    check(got.get("09-021-20005", {}).get("status") == "dry", "FL dry hole")
    check((got.get("09-021-30005", {}).get("status"), got.get("09-021-30005", {}).get("type")) == ("plugged", "oil"), "FL plugged producer")
    check(got.get("09-021-40005", {}).get("kind") == "swd", "FL SWD")
    check("09-021-50005" not in got and "09-033-20005" not in got, "FL never-drilled and expired dropped")
    check(got.get("09-033-10005", {}).get("status") == "permit", "FL recent pending permit kept")
    check(got.get("09-033-30005", {}).get("status") == "temp_abandoned", "FL temporarily abandoned producer")
    check(got.get("09-033-40005", {}).get("type") == "injection", "FL injector")
    check((got.get("09-033-50005", {}).get("status"), got.get("09-033-50005", {}).get("type")) == ("plugged", "swd"), "FL plugged, last used for disposal")

    def sd(i):
        a = lambda api, wt, adm, pd=None: {"a": dict(API_Number=api, Well_Type_Current=wt, Well_AdminStatus=adm, Date_Issued=ms(pd),
            Date_Spud=ms("1985-01-01") if "Never" not in adm else None, Operator="Made Up", Well_Name=f"Hoefert No. {i}", County="HARDING",
            lat=45.6, long=-103.5, Permit=str(i), EXPORT_DATE=ms("2026-12-01")), "x": -103.5, "y": 45.6}
        return [a(f"40 063 {10000 + i:05d}", "Oil", "Producing"), a(f"40 063 {20000 + i:05d}", "Dry Hole-Oil show", "Plugged and Abandoned"),
                a(f"40 063 {30000 + i:05d}", "Gas", "Shut In"), a(f"40 063 {40000 + i:05d}", "None", "Never drilled", "2001-01-01"),
                a(f"40 019 {10000 + i:05d}", "None", "Not Spudded", soon), a(f"40 019 {20000 + i:05d}", "Dry Hole", "Converted-Fresh Water Supply"),
                a(f"40 019 {30000 + i:05d}", "Salt Water Disposal", "Injecting"), a(f"40 019 {40000 + i:05d}", "Oil", "Plugged and Abandoned")]
    json.dump([x for i in range(N) for x in sd(i)], open(f"{td}/sd.json", "w")); got = run(std_sd, f"{td}/sd.json", f"{td}/SD")
    g = got.get("40-063-10005", {})
    check((g.get("status"), g.get("type"), g.get("county"), g.get("lease"), g.get("well_no")) == ("active", "oil", "Harding", "Hoefert", "5"), f"SD producer {g}")
    check(got.get("40-063-20005", {}).get("status") == "dry", "SD plugged dry hole")
    check(got.get("40-063-30005", {}).get("status") == "shut_in", "SD shut-in gas")
    check("40-063-40005" not in got, "SD old never-drilled permit dropped")
    check(got.get("40-019-10005", {}).get("status") == "permit", "SD recent permit kept")
    check(got.get("40-019-20005", {}).get("type") == "water_supply", "SD converted to water supply")
    check(got.get("40-019-30005", {}).get("kind") == "swd", "SD SWD")
    check(got.get("40-019-40005", {}).get("status") == "plugged", "SD plugged oil well")
    check(json.load(open(f"{td}/SD.meta.json")).get("updated", "").startswith("2026-12-01"), "SD freshness from state export date")

print(f"\n{len(ok)} passed, {len(bad)} failed")
sys.exit(1 if bad else 0)
