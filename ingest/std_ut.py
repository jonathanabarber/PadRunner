"""Utah Division of Oil, Gas and Mining wells (via UGRC's SGID feature service, rebuilt nightly from DOGM) -> data/standard/UT_wells/
Source: https://services.arcgis.com/ZzrwjTRez6FJiOq4/arcgis/rest/services/viewAGRC_WellData_Surf/FeatureServer/0  (~40k)
Download: python ingest/arcgis_dump.py <that url> ut_raw/wells.json 2000   (+ the layer's ?f=json saved as ut_raw/layer.json)
Fields used: API (10 digits, 43CCCUUUUU), WellName ("Tanner 1-27"), Operator, FieldName, County, Latitude/Longitude (NAD83),
WellStatus, WellType, Dir_Horiz (Y/N), OrigComplDate, AbandonDate, Confidential.
Freshness: the layer's own editingInfo.dataLastEditDate (falls back to the download time)."""
import json, os, re, sys, datetime as dt
sys.path.insert(0, os.path.dirname(__file__))
from std import write_split, kind_of, recent

STATUS = {"producing": "active", "active": "active", "plugged & abandoned": "plugged", "shut-in": "shut_in",
          "approved permit": "permit", "new permit": "permit", "inactive": "inactive", "drilling": "drilling",
          "drilling operations suspended": "inactive", "drilling operations suspended conductor": "inactive",
          "temporarily-abandoned": "temp_abandoned", "test well or monitor well": "active"}
DROP = {"location abandoned - apd rescinded", "returned apd (unapproved)"}

def wtype(s):
    s = s.lower()
    if "disposal" in s: return "swd"
    if "injection" in s: return "injection"
    if "storage" in s: return "storage"
    if "water source" in s: return "water_supply"
    if "test" in s: return "test"
    if s == "dry hole": return "other"
    if "combined oil and gas" in s: return "oil_gas"
    if s.startswith("oil"): return "oil"
    if s.startswith("gas"): return "gas"
    if any(k in s for k in ("lithium", "potash", "helium", "carbon dioxide")): return "service"
    return "unknown"

def day(ms):
    if not isinstance(ms, (int, float)): return ""
    d = (dt.datetime(1970, 1, 1) + dt.timedelta(milliseconds=ms, hours=12)).date()
    return d.isoformat() if 1900 < d.year and d <= dt.date.today() + dt.timedelta(days=31) else ""

def clean(v): return " ".join(str(v).split()) if v is not None else ""

def convert(feats):
    rows, skipped = [], {"rescinded / returned permit": 0, "bad api": 0, "no GPS": 0}
    for f in feats:
        a = f["a"]
        st_raw = clean(a.get("WellStatus")).lower()
        if st_raw in DROP: skipped["rescinded / returned permit"] += 1; continue
        api = re.sub(r"\D", "", clean(a.get("API")))
        if len(api) < 10 or not api.startswith("43"): skipped["bad api"] += 1; continue
        la, lo = a.get("Latitude"), a.get("Longitude")
        if not isinstance(la, (int, float)) or not la: la, lo = f.get("y"), f.get("x")
        try: la, lo = float(la), float(lo)
        except (TypeError, ValueError): skipped["no GPS"] += 1; continue
        if not (36.9 < la < 42.1 and -114.2 < lo < -108.9): skipped["no GPS"] += 1; continue
        ty_raw = clean(a.get("WellType"))
        t = wtype(ty_raw)
        st = STATUS.get(st_raw, "unknown")
        if st == "plugged" and t == "other": st = "dry"
        comp, plug = day(a.get("OrigComplDate")), day(a.get("AbandonDate"))
        name = clean(a.get("WellName"))
        m = re.match(r"(.*\S)\s+(\S*\d\S*)$", name)
        lease, wn = (m[1], m[2]) if m else (name, "")
        kind = kind_of(t, st, False, name)
        if st == "unknown" and kind == "well": kind = "oth"
        field = clean(a.get("FieldName"))
        conf = clean(a.get("Confidential")).lower() == "yes"
        cc = api[2:5]
        rows.append(dict(state="UT", api=f"43-{cc}-{api[5:10]}", name=name, lease=lease, well_no=wn, operator=clean(a.get("Operator")),
            county_code=cc, county=clean(a.get("County")).title(), field="" if field.upper() in ("WILDCAT", "UNDESIGNATED") else field.title(),
            lat=round(la, 6), lon=round(lo, 6), type=t, status=st, kind=kind, completion_date=comp,
            plug_date=plug if st in ("plugged", "dry") else "", horizontal=1 if clean(a.get("Dir_Horiz")).upper() == "Y" else 0,
            source="Utah Division of Oil, Gas and Mining (UGRC)",
            recent=1 if st in ("permit", "drilling") or (conf and st not in ("plugged", "dry")) else recent(comp)))
    return rows, skipped

def updated(path):
    try:
        ms = json.load(open(os.path.join(os.path.dirname(path), "layer.json")))["editingInfo"]["dataLastEditDate"]
        return dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc).isoformat(timespec="minutes")
    except Exception:
        return dt.datetime.fromtimestamp(os.path.getmtime(path), dt.timezone.utc).isoformat(timespec="minutes")

def main(path="ut_raw/wells.json", out="data/standard/UT_wells"):
    rows, skipped = convert(json.load(open(path)))
    if len(rows) < 5000:
        sys.exit(f"UT wells: only {len(rows)} rows from {path} - refusing to overwrite")
    json.dump({"state": "UT", "name": "UT DOGM", "updated": updated(path)}, open(out + ".meta.json", "w"))
    print(f"UT wells: {write_split(rows, out)} rows -> {out} (skipped {skipped})", file=sys.stderr)

if __name__ == "__main__":
    main(*sys.argv[1:])
