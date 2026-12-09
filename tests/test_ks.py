"""Kansas converter: STATUS/STATUS2 mapping, dates, duplicates, no-API rows, NAD27 shift. Made-up wells.
Run: python tests/test_ks.py"""
import os, sys, io, csv, json, glob, zipfile, tempfile, datetime as dt
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "ingest"))
import std_ks
from std import read

ok, bad = [], []
def check(c, m): (ok if c else bad).append(m); print(("PASS " if c else "FAIL ") + m)
soon = (dt.date.today() - dt.timedelta(days=20)).strftime("%d-%b-%Y").upper()
COLS = ["KID", "API_NUMBER", "API_NUM_NODASH", "LEASE", "WELL", "FIELD", "LATITUDE", "LONGITUDE", "CURR_OPERATOR", "ORIG_OPERATOR",
        "DEPTH", "PERMIT", "SPUD", "COMPLETION", "PLUGGING", "MODIFIED", "STATUS", "STATUS2", "LEASE_WELL_NAME"]
BASE = [  # api14, lease, well, field, lat, lon, curr op, orig op, depth, permit, spud, comp, plug, modified, status, status2
    ("15007200130000", "SLEEPER", "1-W", "UNNAMED", 37.40899, -98.47550, "unavailable", "SHENANDOAH OIL CORP", "1349", "06-APR-1967", "17-APR-1967", "28-APR-1967", "10-JAN-1968", "18-APR-2014", "SWD-P&A", "Plugged and Abandoned"),
    ("15009300010000", "KRAFT", "2", "KRAFT-PRUSA", 38.50, -98.80, "MADE UP OIL LLC", "OLD CO", "3300", "01-MAY-1985", "05-MAY-1985", "20-MAY-1985", "", "01-OCT-2025", "OIL", "Producing"),
    ("15007505770000", "Cummings", "1", "UNKNOWN", 37.15755, -98.44152, "unavailable", "SUN RANGE", "", "19-DEC-1977", "", "", "", "18-NOV-2013", "LOC", "Expired Intent to Drill (C-1)"),
    ("15051300020000", "ORPHAN LEASE", "3", "BEMIS-SHUTTS", 38.90, -99.30, "", "GONE OIL", "3500", "", "01-JAN-1950", "", "", "01-JAN-2020", "OIL", "ON LIST"),
    ("15055300030000", "NEW PAD", "1-14H", "", 37.90, -100.80, "EXAMPLE ENERGY", "", "", soon, soon, "", "", soon, "INTENT", "Spudded"),
    ("15167300040000", "DRY ONE", "1", "WILDCAT", 38.90, -98.90, "", "WILDCATTER", "3200", "", "01-JAN-1960", "", "15-JAN-1960", "01-JAN-2000", "D&A", "Plugged and Abandoned"),
    ("15125300050000", "COAL GAS", "4", "CHEROKEE BASIN COAL AREA", 37.20, -95.70, "CBM CO", "", "1100", "", "01-JAN-2005", "", "", "01-JAN-2024", "CBM", "Inactive Well"),
    ("", "NO API", "1", "", 38.0, -98.0, "", "OLD", "", "", "", "", "", "01-JAN-2000", "OIL-P&A", "Plugged and Abandoned"),
    ("15195300070000", "OLD INTENT", "1", "", 39.00, -99.90, "", "SOMEBODY", "", "01-MAR-1999", "", "", "", "01-MAR-1999", "LOC", "Approved Intent to Drill"),
    ("15009700060000", "STRAT", "1", "", 38.51, -98.81, "", "SURVEY", "500", "", "01-JAN-1990", "", "", "01-JAN-2000", "OTHER(STRAT)", ""),
]
def rows(n=15000):
    out = []
    for i in range(n):
        for b in BASE:
            api = b[0] if i == 0 or not b[0] else b[0][:5] + f"{(int(b[0][5:10]) + i) % 100000:05d}" + "0000"
            d = dict(zip(COLS, [str(len(out)), f"{api[:2]}-{api[2:5]}-{api[5:10]}" if api else "", api, b[1], b[2], b[3], str(b[4]), str(b[5]), b[6], b[7], b[8],
                                b[9], b[10], b[11], b[12], b[13], b[14], b[15], f"{b[1]} {b[2]}"]))
            out.append(d)
    out.append(dict(out[1], KID="dup", STATUS="OIL-P&A", STATUS2="Plugged and Abandoned", MODIFIED="01-JAN-2001"))   # older duplicate of KRAFT 2
    return out

with tempfile.TemporaryDirectory() as td:
    buf = io.StringIO(); w = csv.DictWriter(buf, COLS); w.writeheader(); w.writerows(rows())
    zp = os.path.join(td, "ks_wells.zip")
    with zipfile.ZipFile(zp, "w") as z: z.writestr("ks_wells.txt", buf.getvalue())
    out = os.path.join(td, "KS_wells"); std_ks.main(zp, out)
    got = {r["api"]: r for p in glob.glob(out + "/*.csv") for r in read(p)}
    s = got.get("15-007-20013", {})
    check((s.get("type"), s.get("status"), s.get("kind"), s.get("operator"), s.get("field"), s.get("plug_date"), s.get("county")) ==
          ("swd", "plugged", "plug", "SHENANDOAH OIL CORP", "", "1968-01-10", "Barber"), f"plugged SWD, operator falls back to original {s}")
    shift = abs(float(s.get("lon", 0)) - (-98.47550))
    check(shift < 0.002, f"NAD27->83 shift is small ({shift:.5f} deg)")
    k = got.get("15-009-30001", {})
    check((k.get("status"), k.get("type"), k.get("td"), k.get("spud_date"), k.get("field")) == ("active", "oil", "3300", "1985-05-05", "KRAFT-PRUSA"), "producing oil well; newer record beats older duplicate")
    check("15-007-50577" not in got, "expired intent dropped")
    o = got.get("15-051-30002", {})
    check((o.get("kind"), o.get("operator")) == ("orphan", "GONE OIL"), "KCC abandoned-well list (ON LIST) -> orphan")
    n = got.get("15-055-30003", {})
    check((n.get("status"), n.get("recent"), n.get("horizontal")) == ("drilling", "1", "1"), f"intent + spudded -> drilling, 1-14H horizontal {n.get('status'), n.get('horizontal')}")
    d = got.get("15-167-30004", {})
    check((d.get("status"), d.get("kind")) == ("dry", "plug"), "D&A -> dry")
    c = got.get("15-125-30005", {})
    check((c.get("type"), c.get("status")) == ("gas", "inactive"), "inactive CBM well")
    t = got.get("15-009-70006", {})
    check((t.get("type"), t.get("kind")) == ("test", "well"), "OTHER(STRAT) -> test")
    check("15-195-30007" not in got, "1999 intent that never spudded dropped")
    check(len(got) == 7 * 15000, f"row count {len(got)}")

print(f"\n{len(ok)} passed, {len(bad)} failed")
sys.exit(1 if bad else 0)
