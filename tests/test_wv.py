"""West Virginia converter: status/use mapping, placeholder locations, names, orphans. Made-up wells.
Run: python tests/test_wv.py"""
import os, sys, json, glob, tempfile, datetime as dt
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "ingest"))
import std_wv
from std import read

ok, bad = [], []
def check(c, m): (ok if c else bad).append(m); print(("PASS " if c else "FAIL ") + m)
soon = (dt.date.today() - dt.timedelta(days=30)).strftime("%Y/%m/%d")
BASE = [  # api, farm, wellno, operator, status, use, type, issue, comp, formation, lon, lat, wellx, welly
    ("4710302760", "WV CONSERVATION COMMISSION", "MILLS WETZEL 19H", "EQT PRODUCTION COMPANY, LLC", "Active Well", "Gas Production", "Horizontal 6A", "2012/06/13", "2014/07/12", "Marcellus Shale", -80.67, 39.51, 528115.0, 4373430.0),
    ("4700100562", "THORN, KENNETH & DORTHA", "11383", "WV MINERAL GROUP LLC", "Active Well", "Gas Production", "Vertical", "1996/08/12", "1996/12/13", "NA", -79.98, 39.15, 588125.4, 4334087.0),
    ("4700100317", "ATLAS ENGINEERING", "3", "OPERATOR UNKNOWN", "Never Drilled", "Not Available", "Vertical", None, None, "NA", -81.0, 37.05, 500000.0, 4000000.0),
    ("4708510001", "OLD FARM", "1", "OPERATOR UNKNOWN", "Abandoned Well", "Unknown", "Vertical", None, None, "NA", -81.0, 39.2, 500100.0, 4340000.0),
    ("4708520002", "OLD FARM", "2", "SOME OPERATOR LLC", "Abandoned Well", "Oil Production", "Vertical", None, None, "NA", -81.01, 39.21, 500200.0, 4340100.0),
    ("4705100003", "NEW PAD FARM", "NEW PAD 5H", "EXAMPLE GAS", "Permit Issued", "Unknown", "Horizontal 6A", soon, None, "Marcellus Shale", -80.70, 39.90, 525000.0, 4417000.0),
    ("4703900004", "PLANT", "1", "OPERATOR UNKNOWN", "Plugged", "Brine Disposal", "Vertical", "1970/01/01", None, "NA", -81.60, 38.35, 446000.0, 4245000.0),
    ("4708530005", "PLACEHOLDER", "1", "OPERATOR UNKNOWN", "Active Well", "Gas Production", "Vertical", None, None, "NA", -81.0, 37.05, 500000.0, 4000000.0),
]
def feats(n=1800):
    out = []
    for i in range(n):
        for b in BASE:
            api = b[0] if i == 0 else b[0][:5] + f"{(int(b[0][5:]) + i) % 100000:05d}"
            out.append({"a": dict(objectid=len(out) + 1, api=api, farmname=b[1], wellnumber=b[2], respparty=b[3], wellstatus=b[4], welluse=b[5],
                        welltype=b[6], issuedate=b[7], compdate=b[8], formation=b[9], wellx=b[12], welly=b[13], county=api[2:5]), "x": b[10], "y": b[11]})
    # extra permit rows for the first well: an older drill permit and a newer frac permit
    first = dict(out[0]["a"])
    out.append({"a": dict(first, objectid=999001, pkey=1, issuedate="2011/01/05", compdate=None, wellstatus="Permit Issued"), "x": -80.67, "y": 39.51})
    out.append({"a": dict(first, objectid=999002, pkey=2, issuedate="2015/03/01", compdate="2015/06/01", wellnumber="MILLS WETZEL 19H"), "x": -80.67, "y": 39.51})
    return out

with tempfile.TemporaryDirectory() as td:
    src = os.path.join(td, "wells.json"); out = os.path.join(td, "WV_wells")
    json.dump(feats(), open(src, "w")); std_wv.main(src, out)
    got = {r["api"]: r for p in glob.glob(out + "/*.csv") for r in read(p)}
    h = got.get("47-103-02760", {})
    check((h.get("name"), h.get("lease"), h.get("operator"), h.get("county"), h.get("horizontal"), h.get("field"), h.get("type")) ==
          ("MILLS WETZEL 19H", "WV CONSERVATION COMMISSION", "EQT PRODUCTION COMPANY, LLC", "Wetzel", "1", "Marcellus Shale", "gas"), f"horizontal Marcellus well {h}")
    check((h.get("permit_date"), h.get("completion_date"), h.get("status")) == ("2011-01-05", "2015-06-01", "active"), f"permit rows merged: first permit, last completion, newest status {h.get('permit_date'), h.get('completion_date'), h.get('status')}")
    v = got.get("47-001-00562", {})
    check((v.get("name"), v.get("field"), v.get("permit_date")) == ("THORN, KENNETH & DORTHA 11383", "", "1996-08-12"), "numeric well no -> farm + number, NA formation blank")
    check("47-001-00317" not in got, "never drilled dropped")
    check("47-085-30005" not in got, "placeholder location (500000/4000000) dropped")
    o, n = got.get("47-085-10001", {}), got.get("47-085-20002", {})
    check((o.get("kind"), o.get("operator"), n.get("kind"), n.get("status")) == ("orphan", "", "well", "inactive"), "abandoned + unknown operator -> orphan; with operator -> inactive")
    p = got.get("47-051-00003", {})
    check((p.get("status"), p.get("recent"), p.get("horizontal")) == ("permit", "1", "1"), "permit issued -> permit, recent")
    s = got.get("47-039-00004", {})
    check((s.get("type"), s.get("kind"), s.get("county")) == ("swd", "plug", "Kanawha"), "plugged brine disposal -> plug")
    check(len(got) == 6 * 1800, f"row count {len(got)}")

print(f"\n{len(ok)} passed, {len(bad)} failed")
sys.exit(1 if bad else 0)
