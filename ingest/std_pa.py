"""Pennsylvania DEP Office of Oil and Gas Management wells (free map service, current to the day) -> data/standard/PA_wells/
Source: https://gis.dep.pa.gov/depgisprd/rest/services/OilGas/OilGasAllStrayGas/MapServer/3  ("Oil and Gas Wells All", ~225k)
Download: python ingest/arcgis_dump.py <that url> pa_raw/wells.json 1000
PA has no separate API field: the DEP permit number IS the API without the state code (083-02072 -> 37-083-02072).
Fields used: PERMIT_NUMBER, WELL_NAME, OPERATOR, WELL_TYPE, WELL_STATUS, COUNTY, LATITUDE/LONGITUDE, PERMIT_DATE, SPUD_DATE,
DATE_PLUGGED (epoch ms; 1800-01-01 = unknown), WELL_CONFIG_CODE (Horizontal Well), UNCONVENTIONAL_IND, WELL_PAD_NAME.
No "last updated" stamp: the freshness label shows when the data last changed (hash kept in the meta)."""
import hashlib, json, os, re, sys, datetime as dt
from collections import Counter
sys.path.insert(0, os.path.dirname(__file__))
from std import write_split, kind_of, recent

STATUS = {"active": "active", "plugged og well": "plugged", "dep plugged": "plugged", "plugged unverified": "plugged",
          "dep abandoned list": "inactive", "dep orphan list": "inactive", "abandoned": "inactive",
          "regulatory inactive status": "inactive", "cannot be located": "unknown"}
ORPHAN = {"dep abandoned list", "dep orphan list", "abandoned"}      # no responsible operator, not plugged
DROP = {"operator reported not drilled", "proposed but never materialized", "duplicate", "uncharted mined through"}
TYPE = {"gas": "gas", "coalbed methane": "gas", "oil": "oil", "comb. oil&gas": "oil_gas", "injection": "injection",
        "waste disposal": "swd", "storage well": "storage", "observation": "test", "test well": "test", "dry hole": "other",
        "undetermined": "unknown", "multiple well bore type": "unknown"}

def day(ms):
    if not isinstance(ms, (int, float)): return ""
    d = (dt.datetime(1970, 1, 1) + dt.timedelta(milliseconds=ms, hours=12)).date()
    return d.isoformat() if 1900 < d.year and d <= dt.date.today() + dt.timedelta(days=31) else ""

def clean(v): return " ".join(str(v).split()) if v is not None else ""

def split_name(name):
    """'WOMMER 06' -> ('WOMMER', '06'); 'SMITH UNIT 5H' -> ('SMITH UNIT', '5H'); no number -> (name, '')"""
    m = re.match(r"(.*\S)\s+(\S*\d\S*)$", name)
    return (m[1], m[2]) if m else (name, "")

def convert(feats):
    rows, skipped = [], {"never drilled / duplicate": 0, "bad permit #": 0, "no GPS": 0}
    for f in feats:
        a = f["a"]
        st_raw = clean(a.get("WELL_STATUS")).lower()
        if st_raw in DROP: skipped["never drilled / duplicate"] += 1; continue
        m = re.match(r"\s*(\d{3})-(\d{5})", clean(a.get("PERMIT_NUMBER")))
        if not m: skipped["bad permit #"] += 1; continue
        la, lo = a.get("LATITUDE"), a.get("LONGITUDE")
        if not isinstance(la, (int, float)) or not la: la, lo = f.get("y"), f.get("x")
        try: la, lo = float(la), float(lo)
        except (TypeError, ValueError): skipped["no GPS"] += 1; continue
        if lo > 0: lo = -lo
        if not (39.6 < la < 42.4 and -80.7 < lo < -74.6): skipped["no GPS"] += 1; continue
        ty_raw = clean(a.get("WELL_TYPE")).lower()
        t = TYPE.get(ty_raw, "unknown")
        st = STATUS.get(st_raw, "unknown")
        spud, permit, plug = day(a.get("SPUD_DATE")), day(a.get("PERMIT_DATE")), day(a.get("DATE_PLUGGED"))
        if st == "plugged" and ty_raw == "dry hole": st = "dry"
        if st == "active" and not spud and permit and recent(permit, years=2): st = "permit"   # permitted, not yet spudded
        name = clean(a.get("WELL_NAME"))
        lease, wn = split_name(name)
        kind = kind_of(t, st, st_raw in ORPHAN, name)
        if st == "unknown" and kind == "well": kind = "oth"
        cc, seq = m[1], m[2]
        rows.append(dict(state="PA", api=f"37-{cc}-{seq}", name=name, lease=lease, well_no=wn, operator=clean(a.get("OPERATOR")),
            county_code=cc, county=clean(a.get("COUNTY")).title(), field=clean(a.get("WELL_PAD_NAME")),
            lat=round(la, 6), lon=round(lo, 6), type=t, status=st, kind=kind,
            permit_date=permit, spud_date=spud, plug_date=plug if st in ("plugged", "dry") else "",
            horizontal=1 if clean(a.get("WELL_CONFIG_CODE")).lower().startswith("horizontal") else 0,
            source="Pennsylvania DEP Office of Oil and Gas Management",
            recent=1 if st == "permit" else recent(spud, permit)))
    names = {}                                       # one county name per county code
    for r in rows: names.setdefault(r["county_code"], Counter())[r["county"]] += 1
    for r in rows: r["county"] = names[r["county_code"]].most_common(1)[0][0]
    return rows, skipped

def main(path="pa_raw/wells.json", out="data/standard/PA_wells"):
    feats = json.load(open(path))
    rows, skipped = convert(feats)
    if len(rows) < 10000:
        sys.exit(f"PA wells: only {len(rows)} rows from {path} - refusing to overwrite")
    skip = {"OBJECTID", "PRMRY_FID", "SITE_ID"}
    h = hashlib.sha1(json.dumps(sorted(json.dumps({k: v for k, v in f["a"].items() if k not in skip}, sort_keys=True, default=str)
                                       for f in feats)).encode()).hexdigest()
    try: old = json.load(open(out + ".meta.json"))
    except Exception: old = {}
    upd = old["updated"] if old.get("hash") == h else dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes")
    json.dump({"state": "PA", "name": "PA DEP", "updated": upd, "hash": h}, open(out + ".meta.json", "w"))
    print(f"PA wells: {write_split(rows, out)} rows -> {out} (skipped {skipped}; data {'unchanged' if upd == old.get('updated') else 'changed'})", file=sys.stderr)

if __name__ == "__main__":
    main(*sys.argv[1:])
