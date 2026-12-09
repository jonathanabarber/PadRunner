"""Canadian converters (AB, SK, BC, MB) and the app build for non-API well ids, on made-up wells.
Run: python tests/test_canada.py"""
import os, sys, json, glob, tempfile, subprocess, datetime as dt
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "ingest"))
import std_ab, std_sk, std_bc, std_mb
from std import write_split

ok, bad = [], []
def check(c, m): (ok if c else bad).append(m); print(("PASS " if c else "FAIL ") + m)
def ms(d): return int((dt.datetime.fromisoformat(d) - dt.datetime(1970, 1, 1)).total_seconds() * 1000) if d else None
soon = (dt.date.today() - dt.timedelta(days=30))
by = lambda rows: {r["api"]: r for r in rows}

# ---- Saskatchewan
def sk(cwi, uwi, ws, cur, comp, traj="Vertical", lic=None, rm="Pense (160)", bore="B001", la=50.39, lo=-105.16):
    return {"a": dict(WELL_CWI=cwi, WELLBORE_CWI=cwi + bore, WELLBORE_UWI=uwi, LEGACYWELLNAME="CPEC WEYBURN 6-31", WELLLICENCENUMBER="12A345",
        WELLLICENCEISSUEDATE=ms(lic or "1990-01-01"), WELLLICENCEBUSINESSASSOCIATE="WHITECAP RESOURCES INC. [A1B2]", WELLDRILLINGTRAJECTORY=traj,
        WELLSTATUS=ws, WELLDERIVEDSPUDDATE=ms("1990-02-01") if ws != "Planned" else None, RURALMUNICIPALITY=rm, SURFACELATITUDE=la,
        SURFACELONGITUDE=lo, SURFACELANDLOCATION="06-31-016-23W2", BOTTOMHOLELATITUDE=la + 0.01, BOTTOMHOLELONGITUDE=lo,
        WELLBORE_BH_MEASUREDDEPTH="1000.00 mkb", WELLBORECOMP_CURRENTSTATUS=cur, WELLBORECOMP_CURRENTCOMPTYPE=comp,
        WELLDATAEXTRACTDATE=ms("2026-12-08")), "x": lo, "y": la}
rows, skipped, upd = std_sk.convert([
    sk("SK1", "SK-WI-101063101623W200", "Active", "OIL-ACTIVE-PROD-N/A", "Oil Well (10)"),
    sk("SK2", "SK-WI-102063101623W200", "Abandoned", "N/A-ABAN-N/A-N/A", "Stratigraphic Test Well (00)"),
    sk("SK3", "SK-WI-103063101623W200", "Planned (Cancelled)", "N/A-CANCELLED-N/A-N/A", "Oil Well (10)"),
    sk("SK4", "SK-WI-104063101623W200", "Planned", "N/A-N/A-N/A-N/A", "Oil Well (10)", lic=soon.isoformat()),
    sk("SK5", "SK-WI-105063101623W200", "Active", "WATER-ACTIVE-DISP-N/A", "Disposal Well (34)"),
    sk("SK6", "SK-WI-106063101623W200", "Suspended", "GAS-SUSP-PROD-N/A", "Gas Well (20)", rm=""),
    sk("SK7", "SK-WI-107063101623W200", "Active", "OIL-SUSP-PROD-BOSS", "Oil Well (10)", traj="Horizontal", bore="B002"),
    sk("SK7", "SK-WI-107063101623W200", "Active", "OIL-ACTIVE-PROD-BOSS", "Oil Well (10)", traj="Horizontal", bore="B001"),
    sk("SK8", "SK-WI-108063101623W200", "Active", "OIL-ACTIVE-PROD-N/A", "Permanent Oil / Steam Injection (65)")])
g = by(rows)
a = g.get("101/06-31-016-23W2/00", {})
check((a.get("status"), a.get("type"), a.get("county"), a.get("county_code"), a.get("operator"), a.get("td")) ==
      ("active", "oil", "RM Pense", "R160", "WHITECAP RESOURCES INC.", "3281"), f"SK producer, UWI, RM, metres->feet {a}")
check(g.get("102/06-31-016-23W2/00", {}).get("kind") == "plug", "SK abandoned strat test is a plug")
check("103/06-31-016-23W2/00" not in g, "SK cancelled plan dropped")
check(g.get("104/06-31-016-23W2/00", {}).get("status") == "permit", "SK recent licence kept as permit")
check(g.get("105/06-31-016-23W2/00", {}).get("kind") == "swd", "SK disposal well")
s6 = g.get("106/06-31-016-23W2/00", {})
check((s6.get("status"), s6.get("type"), s6.get("county")) == ("inactive", "gas", "Twp 16-18 Rge 22-24 W2"), f"SK suspended gas, township area when no RM {s6}")
s7 = g.get("107/06-31-016-23W2/00", {})
check((s7.get("status"), s7.get("horizontal"), len(rows)) == ("active", 1, 7), f"SK one row per well, active completion wins {s7}")
check(g.get("108/06-31-016-23W2/00", {}).get("type") == "oil", "SK oil/steam producer stays oil")
check((upd or "").startswith("2026-12-08"), "SK freshness from extract date")

# ---- Manitoba
def mb(lic, status, sd="1990-01-01", loc="01-35-06-23 W1", dev="V"):
    return dict(LICENCE=lic, NAME="Tundra Daly Sinclair", LOCATION=loc, COMPANY="Tundra Oil & Gas", DEVIATION_=dev, STATUS=status,
                STATUS_DAT=sd, lat=49.5, lon=-100.9)
rows, _ = std_mb.convert([mb(1, "COOP"), mb(2, "ABD D"), mb(3, "ABD P"), mb(4, "CAN"), mb(5, "LOC", sd=soon.isoformat()), mb(6, "LOC"),
                          mb(7, "SUSP WIW"), mb(8, "COMP", sd="2001-01-01"), mb(9, "SWD", dev="H")])
g = by(rows)
check((g.get("1", {}).get("status"), g.get("1", {}).get("type"), g.get("1", {}).get("permit_no"), g.get("1", {}).get("county")) ==
      ("active", "oil", "01-35-06-23 W1", "Twp 4-6 Rge 22-24 W1"), f"MB producer {g.get('1')}")
check(g.get("2", {}).get("status") == "dry" and g.get("3", {}).get("status") == "plugged", "MB dry hole and abandoned producer")
check("4" not in g and "6" not in g and g.get("5", {}).get("status") == "permit", "MB cancelled and stale location dropped, new location kept")
check((g.get("7", {}).get("status"), g.get("7", {}).get("type")) == ("inactive", "injection"), "MB suspended injector")
check(g.get("8", {}).get("status") == "inactive", "MB stale 'completing' status -> inactive")
check((g.get("9", {}).get("kind"), g.get("9", {}).get("horizontal")) == ("swd", 1), "MB horizontal SWD")

# ---- British Columbia
def bc(wa, act, fluid="GAS", op="PROD", grant="2015-01-01", loc="D- 080-H/094-A-13", x=-120.5, y=56.4):
    return {"a": dict(WELL_AUTHORITY_NUMBER=wa, OPERATOR_ABBREVIATION="ARC", WELL_SURFACE_LOCATION=loc, WELL_NAME=f"ARC DAWSON {loc}",
        WELL_ACTIVITY=act, BORE_FLUID_TYPE=fluid, OPERATION_TYPE=op, STATUS_EFFECTIVE_DATE=ms("2020-01-01"),
        WELL_AUTHORIZATION_GRANT_DATE=ms(grant)), "x": x, "y": y}
rows, _ = std_bc.convert([bc("108", "ACT", loc="A- 001-A/094-A-13 HZ"), bc("101", "ACT"), bc("102", "ABAN", "UND", "UND"), bc("103", "CANC"), bc("104", "WAG", grant=soon.isoformat()),
                          bc("105", "WAG"), bc("106", "SUSP", "WATR", "DISP", loc="04-27-079-15"), bc("107", "ACT", "OIL", "PROD")])
g = by(rows)
w = g.get("00101", {})
check((w.get("status"), w.get("type"), w.get("county"), w.get("lease"), w.get("permit_no")) == ("active", "gas", "NTS 94-A-13", "ARC DAWSON", "D- 080-H/094-A-13"), f"BC active gas, NTS area {w}")
check(g.get("00102", {}).get("status") == "dry", "BC abandoned undefined well = dry hole")
check("00103" not in g and "00105" not in g and g.get("00104", {}).get("status") == "permit", "BC cancelled / expired authorization dropped, new one kept")
w = g.get("00106", {})
check((w.get("kind"), w.get("status"), w.get("county")) == ("swd", "inactive", "Twp 79-81 Rge 13-15 W6"), f"BC suspended disposal, DLS area {w}")
check(g.get("00107", {}).get("type") == "oil", "BC oil producer")
check(g.get("00108", {}).get("horizontal") == 1 and g.get("00101", {}).get("horizontal") == 0, "BC HZ in the well name = horizontal")

# ---- Alberta
SH = lambda lic, stat, spud="19900101", ldate="01/15/1990", loc="08-09-051-25W4", la=53.3866, lo=-113.6179: dict(Well_Licence_Number=lic,
    Licensee="Cenovus Energy Inc.", Licence_Status=stat, Licence_Status_Date=ldate, Spud_Date=spud, Most_Recent_Final_Drill_Date=spud,
    Licence_Surface_Location_Label=loc, SH_Actual_Latitude=la, SH_Actual_Longitude=lo)
BH = lambda lic, uwi, td=1317.3, la=53.3866, lo=-113.6179: dict(Well_Licence_Number=lic, Well_UWI=uwi, Well_Name="113198REDWATER NO. 2,", Final_Total_Depth=td, BH_Latitude=la, BH_Longitude=lo)
PS = lambda lic, fluid, mode, typ="Not Applicable": dict(Well_Licence_Number=" " + lic, Status_Fluid=str(fluid), Status_Mode=mode + "   ", Status_Type=typ, Well_Name="CVE REDWATER 8-9-51-25")
recent_ldate = soon.strftime("%m/%d/%Y")
sh = [SH("0000001", "Issued"), SH("0000002", "Abandoned"), SH("0000003", "RecCertified"), SH("0000004", "Cancelled"),
      SH("0000005", "Issued", spud="", ldate=recent_ldate), SH("0000006", "Issued", spud="", ldate="01/01/2001"),
      SH("0000007", "Suspension"), SH("0000008", "Issued"), SH("0000009", "Abandoned")]
bh = [BH("0000001", "00/08-09-051-25W4/0"), BH("0000001", "02/08-09-051-25W4/0", td=1500), BH("0000002", "00/09-09-051-25W4/0"),
      BH("0000003", "00/10-09-051-25W4/0"), BH("0000007", "00/11-09-051-25W4/0"), BH("0000008", "00/12-09-051-25W4/0", la=53.40, lo=-113.6179)]
ps = [PS("0000001", 1, "PUMPING"), PS("0000002", 2, "ABANDONED"), PS("0000007", 2, "SUSPENDED"), PS("0000008", 6, "Not Applicable", "DISPOSAL"), PS("0000009", 0, "ABANDONED")]
rows, skipped = std_ab.convert(sh, bh, ps)
g = {r["permit_no"]: r for r in rows}
a = g.get("0000001", {})
check((a.get("api"), a.get("status"), a.get("type"), a.get("county"), a.get("name"), a.get("td")) ==
      ("100/08-09-051-25W4/00", "active", "oil", "Twp 49-51 Rge 25-27 W4", "CVE REDWATER 8-9-51-25", "4921"), f"AB pumping oil well, UWI, area, deepest leg {a}")
check(g.get("0000002", {}).get("status") == "plugged" and g.get("0000003", {}).get("status") == "plugged" and g.get("0000009", {}).get("status") == "dry",
      "AB abandoned gas well and reclaimed well with no status plugged; abandoned with no fluid ever = dry")
check("0000004" not in g and "0000006" not in g, "AB cancelled licence and stale undrilled licence dropped")
p = g.get("0000005", {})
check((p.get("status"), p.get("api")) == ("permit", "Licence 0000005"), f"AB new licence kept as permit {p}")
check((g.get("0000007", {}).get("status"), g.get("0000007", {}).get("type")) == ("inactive", "gas"), "AB suspended gas well")
d = g.get("0000008", {})
check((d.get("kind"), d.get("horizontal"), d.get("bh_lat")) == ("swd", 1, 53.4), f"AB disposal well with far bottom hole = horizontal {d}")

# ---- app build keeps Canadian ids whole
with tempfile.TemporaryDirectory() as td:
    std, out = os.path.join(td, "std"), os.path.join(td, "out")
    ab_rows = [r for r in rows if r["status"] != "permit"]
    write_split(ab_rows, os.path.join(std, "AB_wells"))
    json.dump({"state": "AB", "name": "Alberta Energy Regulator", "updated": "2026-12-03T13:13+00:00"}, open(os.path.join(std, "AB_wells.meta.json"), "w"))
    subprocess.run([sys.executable, os.path.join(ROOT, "ingest", "build_app.py"), "--std", std, "--out", out], check=True, capture_output=True)
    f = json.load(open(glob.glob(os.path.join(out, "c", "AB*.json"))[0]))
    check(f.get("id") == 1 and f["st"] == "AB" and any(r[0] == "100/08-09-051-25W4/00" for r in f["r"]), "app build keeps the full UWI and flags the file")
    idx = json.load(open(os.path.join(out, "c", "index.json")))
    check(any(v[7] == "AB" and v[6].startswith("Twp ") for v in idx.values()), "app index names the township area")
    check("AB" in json.load(open(os.path.join(out, "sources.json"))), "sources lists Alberta")

print(f"\n{len(ok)} passed, {len(bad)} failed")
sys.exit(1 if bad else 0)
