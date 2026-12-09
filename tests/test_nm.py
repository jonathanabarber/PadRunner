"""New Mexico converter: status/type mapping, dates, depth, name split, dropped rows. Made-up wells.
Run: python tests/test_nm.py"""
import os, sys, json, glob, tempfile, datetime as dt
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "ingest"))
import std_nm
from std import read

ok, bad = [], []
def check(c, m): (ok if c else bad).append(m); print(("PASS " if c else "FAIL ") + m)
NONE = 253402239600000                      # 9999-12-31, OCD's "no date"
def ms(d): return int((dt.datetime.fromisoformat(d) + dt.timedelta(hours=7)).timestamp() * 1000) - int(dt.datetime(1970, 1, 1).timestamp() * 1000) if d else NONE
soon = (dt.date.today() - dt.timedelta(days=20)).isoformat()
BASE = [  # api, name, type, status, operator, county, lat, lon, dir, spud, plug, md, tvd, pools
    ("30-025-41234", "SAMPLE STATE COM #702H", "Oil", "Active", "MADE UP ENERGY LLC", "Lea", 32.45, -103.55, "H", "2019-05-04", None, 21500, 10900, "[98097] WC-025 G-09 S243532M; BONE SPRING"),
    ("30-015-58569", "NEW PAD 20 FEDERAL COM #090H", "Oil", "New", "EXAMPLE OIL", "Eddy", 32.30, -104.10, "H", soon, None, 0, 99999, ""),
    ("30-015-50000", "PERMIT ONLY #001", "Gas", "New", "EXAMPLE OIL", "Eddy", 32.31, -104.11, "V", None, None, 0, 0, ""),
    ("30-015-40000", "STALE NEW #001", "Oil", "New", "EXAMPLE OIL", "Eddy", 32.32, -104.12, "V", "2012-03-01", None, 0, 0, ""),
    ("30-045-08708", "DUSTIN #001", "Gas", "Plugged (site released)", "OLD GAS CO", "San Juan", 36.75, -108.14, "V", "1961-02-28", "2004-06-11", 6130, 6130, "[71599] BASIN DAKOTA (PRORATED GAS)"),
    ("30-025-30000", "DISPOSAL #001", "Salt Water Disposal", "Active", "WATER MOVERS", "Lea", 32.70, -103.20, "V", "1900-01-01", None, 5000, 5000, ""),
    ("30-005-61101", "ORPHAN FEDERAL #001", "Gas", "Reclamation Fund Approved", "GONE LLC", "Chaves", 33.65, -104.26, "V", None, None, 5000, 5000, ""),
    ("30-015-99999", "NEVER #001", "Oil", "Cancelled", "EXAMPLE OIL", "Eddy", 32.33, -104.13, "H", None, None, 0, 0, ""),
]
def feats(n=1500):
    out = []
    for i in range(n):
        for b in BASE:
            api = b[0] if i == 0 else b[0][:7] + f"{(int(b[0][7:]) + i) % 100000:05d}"
            out.append({"a": dict(OBJECTID=len(out) + 1, id=api, name=b[1], type=b[2], status=b[3], ogrid_name=b[4], county=b[5],
                        latitude=b[6], longitude=b[7], directional_status=b[8], spud_date=ms(b[9]), plug_date=ms(b[10]),
                        measured_vertical_depth=b[11], true_vertical_depth=b[12], pool_id_list=b[13], GlobalID=f"{{{len(out)}}}"),
                        "x": b[7], "y": b[6]})
    return out

with tempfile.TemporaryDirectory() as td:
    src = os.path.join(td, "wells.json"); out = os.path.join(td, "NM_wells")
    json.dump(feats(), open(src, "w")); std_nm.main(src, out)
    got = {r["api"]: r for p in glob.glob(out + "/*.csv") for r in read(p)}
    a = got.get("30-025-41234", {})
    check((a.get("lease"), a.get("well_no"), a.get("horizontal"), a.get("spud_date"), a.get("td"), a.get("field"), a.get("status"), a.get("kind")) ==
          ("SAMPLE STATE COM", "702H", "1", "2019-05-04", "21500", "WC-025 G-09 S243532M", "active", "well"), f"active horizontal oil well {a}")
    n = got.get("30-015-58569", {})
    check((n.get("status"), n.get("recent"), n.get("td")) == ("drilling", "1", ""), f"New + recent spud -> drilling, 99999 depth blank {n.get('status'), n.get('td')}")
    p = got.get("30-015-50000", {})
    check((p.get("status"), p.get("recent")) == ("permit", "1"), "New without spud -> permit")
    s = got.get("30-015-40000", {})
    check((s.get("status"), s.get("recent")) == ("inactive", "0"), "New with 2012 spud -> inactive, not recent")
    g = got.get("30-045-08708", {})
    check((g.get("status"), g.get("kind"), g.get("plug_date"), g.get("spud_date"), g.get("field")) == ("plugged", "plug", "2004-06-11", "1961-02-28", "BASIN DAKOTA (PRORATED GAS)"), f"plugged gas well dates {g}")
    w = got.get("30-025-30000", {})
    check((w.get("type"), w.get("kind"), w.get("spud_date")) == ("swd", "swd", ""), "SWD, 1900-01-01 spud blank")
    o = got.get("30-005-61101", {})
    check((o.get("kind"), o.get("status"), o.get("county")) == ("orphan", "inactive", "Chaves"), "reclamation fund -> orphan")
    check("30-015-99999" not in got, "cancelled permit dropped")
    check(len(got) == 7 * 1500, f"row count {len(got)}")
    m = json.load(open(out + ".meta.json")); m["updated"] = "2026-01-01T00:00+00:00"; json.dump(m, open(out + ".meta.json", "w"))
    f2 = feats()
    for k, f in enumerate(f2): f["a"]["OBJECTID"] += 900000; f["a"]["GlobalID"] = f"x{k}"
    json.dump(f2, open(src, "w")); std_nm.main(src, out)
    check(json.load(open(out + ".meta.json"))["updated"] == "2026-01-01T00:00+00:00", "reloaded layer (new ids, same data) -> timestamp kept")
    f2[0]["a"]["status"] = "Plugged (not released)"; json.dump(f2, open(src, "w")); std_nm.main(src, out)
    check(json.load(open(out + ".meta.json"))["updated"] != "2026-01-01T00:00+00:00", "changed data -> timestamp moves")

print(f"\n{len(ok)} passed, {len(bad)} failed")
sys.exit(1 if bad else 0)
