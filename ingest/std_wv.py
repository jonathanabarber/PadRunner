"""West Virginia DEP Office of Oil and Gas wells (free map service, current to the day) -> data/standard/WV_wells/ (per county)
Source: https://tagis.dep.wv.gov/arcgis/rest/services/WVDEP_enterprise/oil_gas/MapServer/7  ("All DEP Wells", ~154k)
Download: python ingest/arcgis_dump.py <that url> wv_raw/wells.json 3000
The layer has one row per permit (drill, frac, plug, rework...): rows are merged per API, newest permit wins for status/name.
Fields used: api (4700100317), county (code), farmname (lease/landowner), wellnumber, respparty (operator), wellstatus,
welluse, welltype (Vertical / Horizontal / Horizontal 6A / Coal Bed Methane Well), issuedate / compdate ('YYYY/MM/DD'),
formation, wellx/welly (UTM 17N; 500000/4000000 = placeholder "no location") and the point geometry (NAD83 lon/lat).
No "last updated" stamp: the freshness label shows when the data last changed (hash kept in the meta)."""
import hashlib, json, os, re, sys, datetime as dt
sys.path.insert(0, os.path.dirname(__file__))
from std import write_split, kind_of, recent

COUNTY = {"001": "Barbour", "003": "Berkeley", "005": "Boone", "007": "Braxton", "009": "Brooke", "011": "Cabell", "013": "Calhoun",
          "015": "Clay", "017": "Doddridge", "019": "Fayette", "021": "Gilmer", "023": "Grant", "025": "Greenbrier", "027": "Hampshire",
          "029": "Hancock", "031": "Hardy", "033": "Harrison", "035": "Jackson", "037": "Jefferson", "039": "Kanawha", "041": "Lewis",
          "043": "Lincoln", "045": "Logan", "047": "McDowell", "049": "Marion", "051": "Marshall", "053": "Mason", "055": "Mercer",
          "057": "Mineral", "059": "Mingo", "061": "Monongalia", "063": "Monroe", "065": "Morgan", "067": "Nicholas", "069": "Ohio",
          "071": "Pendleton", "073": "Pleasants", "075": "Pocahontas", "077": "Preston", "079": "Putnam", "081": "Raleigh",
          "083": "Randolph", "085": "Ritchie", "087": "Roane", "089": "Summers", "091": "Taylor", "093": "Tucker", "095": "Tyler",
          "097": "Upshur", "099": "Wayne", "101": "Webster", "103": "Wetzel", "105": "Wirt", "107": "Wood", "109": "Wyoming"}
STATUS = {"active well": "active", "plugged": "plugged", "abandoned well": "inactive", "shutin": "shut_in",
          "permit issued": "permit", "permit application": "permit", "under construction": "drilling",
          "future use": "inactive", "unlocatable": "unknown", "reverted mine vent": "unknown"}
DROP = {"never drilled", "never issued", "duplicate api"}
USE = {"gas production": "gas", "house gas": "gas", "cbm - articulate": "gas", "oil production": "oil",
       "2r production well": "oil", "production": "oil_gas", "fluid injection": "injection", "storage": "storage",
       "brine disposal": "swd", "observation": "test", "solution mining": "service", "solution mining production well": "service",
       "vent": "service", "water well": "water_supply"}

def ymd(s):
    m = re.match(r"\s*(\d{4})[/-](\d{1,2})[/-](\d{1,2})", str(s or ""))
    if not m: return ""
    y, mo, d = int(m[1]), int(m[2]), int(m[3])
    if not (1900 < y and 1 <= mo <= 12 and 1 <= d <= 31): return ""
    v = f"{y:04d}-{mo:02d}-{d:02d}"
    return v if v <= (dt.date.today() + dt.timedelta(days=31)).isoformat() else ""

def clean(v):
    s = " ".join(str(v).split()) if v is not None else ""
    return "" if s.lower() in ("na", "not available", "null") else s

def convert(feats):
    best, skipped = {}, {"never drilled / duplicate": 0, "bad api": 0, "no location": 0, "older permit rows (same well)": 0}
    for f in feats:
        a = f["a"]
        st_raw = clean(a.get("wellstatus")).lower()
        if st_raw in DROP: skipped["never drilled / duplicate"] += 1; continue
        api = re.sub(r"\D", "", clean(a.get("api")))
        if len(api) < 10 or not api.startswith("47"): skipped["bad api"] += 1; continue
        if (a.get("wellx"), a.get("welly")) == (500000.0, 4000000.0): skipped["no location"] += 1; continue
        try: la, lo = float(f["y"]), float(f["x"])
        except (TypeError, ValueError): skipped["no location"] += 1; continue
        if not (37.1 < la < 40.7 and -82.7 < lo < -77.6): skipped["no location"] += 1; continue
        use = clean(a.get("welluse")).lower()
        wtype = clean(a.get("welltype")).lower()
        t = USE.get(use, "gas" if "coal bed" in wtype else "unknown")
        st = STATUS.get(st_raw, "unknown")
        issue, comp = ymd(a.get("issuedate")), ymd(a.get("compdate"))
        if st == "permit" and comp: st = "drilling"
        op = clean(a.get("respparty"))
        orphan = st_raw == "abandoned well" and (not op or "UNKNOWN" in op.upper())
        farm, wn = clean(a.get("farmname")), clean(a.get("wellnumber"))
        name = wn if re.search(r"[A-Za-z]{3}", wn) else f"{farm} {wn}".strip()
        kind = kind_of(t, st, orphan, name)
        if st == "unknown" and kind == "well": kind = "oth"
        cc = api[2:5]
        form = clean(a.get("formation"))
        row = dict(state="WV", api=f"47-{cc}-{api[5:10]}", name=name, lease=farm, well_no=wn,
            operator="" if op.upper() == "OPERATOR UNKNOWN" else op, county_code=cc, county=COUNTY.get(cc, cc),
            field=form.replace("'", ""), lat=round(la, 6), lon=round(lo, 6), type=t, status=st, kind=kind,
            permit_date=issue, completion_date=comp, horizontal=1 if wtype.startswith("horizontal") else 0,
            source="West Virginia DEP Office of Oil and Gas",
            recent=1 if st in ("permit", "drilling") else recent(issue, comp))
        rank = (issue or "0000", a.get("pkey") or 0)
        prev = best.get(row["api"])
        if prev:                                     # one row per permit: newest permit gives status/name; merge the dates
            first = min(filter(None, [prev[1]["permit_date"], issue]), default="")
            last = max(filter(None, [prev[1]["completion_date"], comp]), default="")
            horiz = max(prev[1]["horizontal"], row["horizontal"])
            if rank < prev[0]: row = prev[1]; rank = prev[0]
            row.update(permit_date=first, completion_date=last, horizontal=horiz)
            row["recent"] = 1 if row["status"] in ("permit", "drilling") else recent(first, last)
            skipped["older permit rows (same well)"] += 1
        best[row["api"]] = (rank, row)
    return [r for _, r in best.values()], skipped

def main(path="wv_raw/wells.json", out="data/standard/WV_wells"):
    feats = json.load(open(path))
    rows, skipped = convert(feats)
    if len(rows) < 10000:
        sys.exit(f"WV wells: only {len(rows)} rows from {path} - refusing to overwrite")
    skip = {"objectid", "link", "webmap"}
    h = hashlib.sha1(json.dumps(sorted(json.dumps({k: v for k, v in f["a"].items() if k not in skip}, sort_keys=True, default=str)
                                       for f in feats)).encode()).hexdigest()
    try: old = json.load(open(out + ".meta.json"))
    except Exception: old = {}
    upd = old["updated"] if old.get("hash") == h else dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes")
    json.dump({"state": "WV", "name": "WV DEP", "updated": upd, "hash": h}, open(out + ".meta.json", "w"))
    print(f"WV wells: {write_split(rows, out)} rows -> {out} (skipped {skipped}; data {'unchanged' if upd == old.get('updated') else 'changed'})", file=sys.stderr)

if __name__ == "__main__":
    main(*sys.argv[1:])
