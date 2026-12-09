"""Florida DEP permitted oil & gas wells -> data/standard/FL_wells/   (free map service, checked nightly)
Source: https://ags.dep.state.fl.us/arcgis/rest/services/OpenData/OIL_WELLS/MapServer/0   (~1.5k records)
Download: python ingest/arcgis_dump.py <that url> fl_raw/wells.json 1000
Fields: API_NO (10 digits), PERMITNO, WELL_NAME, COMPANY, COUNTY, OIL_FIELD, LATITUDE/LONGITUDE, CURRENT_STATUS
(PROD, P&A, DRY HOLE/P&A, N/D = never drilled, INJ, SWD, TA, JUNKED, PENDING, DRILLING, EXPIRED, DENIED, ... with /P&A or /TA
suffixes), HISTORICAL_STATUS (PRODUCER, DRY HOLE, INJECTION, SWD ...), ISSUE_DATE, SPUD_DATE, COMPLETION_DATE, PLUG_DATE, TVD, MD."""
import json, os, sys
sys.path.insert(0, os.path.dirname(__file__))
from std import write_split, kind_of, recent
from tier2_common import clean, ms_day, depth, split_name, api10, write_meta

DROP = ("EXPIRED", "DENIED", "PERMIT SURRENDERED", "WITHDRAWN", "NOT ISSUED")

def classify(cur, hist):
    """-> (type, status) or None to drop. cur/hist upper-case."""
    if any(d in cur for d in DROP): return None
    if cur in ("N/D", "PENDING"): base, tail = cur, ""
    else: base, _, tail = cur.partition("/")
    both = cur + " " + hist
    if "ANODE" in both: t = "cathodic"
    elif base == "SWD" or (base not in ("PROD", "INJ") and "SWD" in hist): t = "swd"
    elif base == "INJ" or (base not in ("PROD",) and ("INJ" in hist or "WIW" in hist)): t = "injection"
    elif base == "PROD" or "PRODUCER" in hist: t = "oil"
    elif "DRY" in both: t = "other"
    else: t = "unknown"
    if base == "DRY HOLE": return t, "dry"
    if "P&A" in tail or base == "P&A": return t, ("dry" if t == "other" and "DRY" in hist else "plugged")
    if "TA" == tail or base == "TA": return t, "temp_abandoned"
    if base == "JUNKED": return "other", "plugged"
    if base in ("PROD", "INJ", "SWD", "ANODE WELL"): return t, "active"
    if base == "DRILLING": return t, "drilling"
    if base in ("PENDING", "N/D"): return t, "permit"
    return t, "unknown"

def convert(feats):
    best, skipped = {}, {"expired / denied / never drilled": 0, "no API number": 0, "no location": 0, "duplicate api": 0}
    for f in feats:
        a = f["a"]
        c = classify(clean(a.get("CURRENT_STATUS")).upper(), clean(a.get("HISTORICAL_STATUS")).upper())
        if not c: skipped["expired / denied / never drilled"] += 1; continue
        t, st = c
        api = api10(clean(a.get("API_NO")), "09")
        if not api: skipped["no API number"] += 1; continue
        try: la, lo = float(a.get("LATITUDE")), float(a.get("LONGITUDE"))
        except (TypeError, ValueError):
            try: la, lo = float(f["y"]), float(f["x"])
            except (TypeError, ValueError): skipped["no location"] += 1; continue
        if not (24.3 < la < 31.1 and -87.7 < lo < -79.8): skipped["no location"] += 1; continue
        permit, spud, comp, plug = (ms_day(a.get(k)) for k in ("ISSUE_DATE", "SPUD_DATE", "COMPLETION_DATE", "PLUG_DATE"))
        if st == "permit" and not (permit and recent(permit, years=1)): skipped["expired / denied / never drilled"] += 1; continue
        name = clean(a.get("WELL_NAME"))
        lease, num = split_name(name.replace("#", " ").strip())
        field = clean(a.get("OIL_FIELD")).title()
        kind = kind_of(t, st, False, name)
        if st == "unknown" and kind == "well": kind = "oth"
        row = dict(state="FL", api=api, name=name, lease=lease, well_no=num, operator=clean(a.get("COMPANY")), county_code=api[3:6],
            county=clean(a.get("COUNTY")).title(), field="" if field == "Wildcat" else field, lat=round(la, 6), lon=round(lo, 6),
            type=t, status=st, kind=kind, permit_no=clean(a.get("PERMITNO")), permit_date=permit, spud_date=spud,
            completion_date=comp, plug_date=plug if st in ("plugged", "dry") else "", td=depth(a.get("MD"), a.get("TVD")),
            horizontal=0, source="Florida DEP", recent=1 if st in ("permit", "drilling") else recent(spud, permit))
        if api in best:
            skipped["duplicate api"] += 1
            if (best[api]["permit_date"] or "") >= (permit or ""): continue
        best[api] = row
    return list(best.values()), skipped

def main(path="fl_raw/wells.json", out="data/standard/FL_wells"):
    rows, skipped = convert(json.load(open(path)))
    if len(rows) < 800: sys.exit(f"FL wells: only {len(rows)} rows - refusing to overwrite")
    write_meta(out, "FL", "Florida DEP", hash_src=json.dumps(sorted(json.dumps(r, sort_keys=True) for r in rows)))
    print(f"FL wells: {write_split(rows, out)} rows -> {out} (skipped {skipped})", file=sys.stderr)

if __name__ == "__main__":
    main(*sys.argv[1:])
