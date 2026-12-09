"""New Mexico Oil Conservation Division (OCD) wells -> data/standard/NM_wells/ (one CSV per county)
Source: OCD's public "New Mexico Oil and Gas Wells" feature service (free, no key; from the OCD permitting database):
  https://gis.emnrd.nm.gov/arcgis/rest/services/OCDView/Wells_Public/FeatureServer/0
Download: python ingest/arcgis_dump.py <that url> nm_raw/wells.json 6000
Fields used: id (API 30-CCC-UUUUU), name ("LEASE #NNN"), type, status, ogrid_name (operator), county, latitude/longitude
(NAD83), directional_status (H/V/D), spud_date / plug_date (epoch ms, 9999-12-31 = none), measured_vertical_depth /
true_vertical_depth (99999 = none), pool_id_list ("[71599] BASIN DAKOTA (PRORATED GAS)").
The service has no "last updated" stamp, so the freshness label shows when the well data last changed (hash in the meta)."""
import hashlib, json, os, re, sys, datetime as dt
sys.path.insert(0, os.path.dirname(__file__))
from std import write_split, kind_of, recent

STATUS = {"active": "active", "new": "permit", "plugged (site released)": "plugged", "plugged (not released)": "plugged",
          "zone plugged (permanent)": "plugged", "temporary abandonment": "temp_abandoned",
          "temporary abandonment (expired)": "temp_abandoned", "zone plugged (temporary)": "temp_abandoned",
          "reclamation fund approved": "inactive", "reclamation fund pending": "inactive", "dry hole": "dry"}
ORPHANISH = {"reclamation fund approved", "reclamation fund pending"}   # state plugging fund = abandoned by the operator
DROP = {"cancelled", "never drilled"}                                    # permits never drilled
TYPE = {"oil": "oil", "gas": "gas", "injection": "injection", "salt water disposal": "swd", "co2": "other", "c02": "other",
        "miscellaneous": "other", "water": "water_supply"}

def day(ms):
    """Epoch ms (OCD stores local midnight) -> 'YYYY-MM-DD'; '' for none / the 9999-12-31 placeholder."""
    if not isinstance(ms, (int, float)): return ""
    d = (dt.datetime(1970, 1, 1) + dt.timedelta(milliseconds=ms, hours=12)).date()
    return d.isoformat() if 1900 < d.year <= dt.date.today().year + 1 else ""      # 1900-01-01 is OCD's "unknown"

def depth(*vals):
    for v in vals:
        if isinstance(v, (int, float)) and 0 < v < 40000: return str(int(v))
    return ""

def clean(v): return " ".join(str(v).split()) if v is not None else ""

def convert(feats):
    rows, skipped = [], {"never drilled": 0, "bad api": 0, "no GPS": 0}
    for f in feats:
        a = f["a"]
        st_raw = clean(a.get("status")).lower()
        if st_raw in DROP: skipped["never drilled"] += 1; continue
        api = re.sub(r"\D", "", clean(a.get("id")))
        if len(api) < 10 or not api.startswith("30"): skipped["bad api"] += 1; continue
        la, lo = a.get("latitude"), a.get("longitude")
        if not isinstance(la, (int, float)) or not isinstance(lo, (int, float)): la, lo = f.get("y"), f.get("x")
        try: la, lo = float(la), float(lo)
        except (TypeError, ValueError): skipped["no GPS"] += 1; continue
        if not (31.2 < la < 37.1 and -109.2 < lo < -102.9): skipped["no GPS"] += 1; continue
        ty_raw = clean(a.get("type")).lower()
        t = TYPE.get(ty_raw, "unknown")
        st = STATUS.get(st_raw, "unknown")
        spud, plug = day(a.get("spud_date")), day(a.get("plug_date"))
        if st == "permit" and spud:                                   # "New" = permitted, being drilled, or drilled but never produced
            st = "drilling" if recent(spud) else "inactive"
        name = clean(a.get("name"))
        m = re.match(r"(.*?)\s*#\s*(\S.*)$", name)
        lease, wn = (m[1], m[2]) if m else (name, "")
        pool = re.sub(r"^\[\d+\]\s*", "", clean(a.get("pool_id_list")).split(",")[0].split(";")[0]).strip()
        kind = kind_of(t, st, st_raw in ORPHANISH, name)
        cc = api[2:5]
        rows.append(dict(state="NM", api=f"{api[:2]}-{cc}-{api[5:10]}", name=name, lease=lease, well_no=wn,
            operator=clean(a.get("ogrid_name")), county_code=cc, county=clean(a.get("county")), field=pool,
            lat=round(la, 6), lon=round(lo, 6), type=t, status=st, kind=kind, spud_date=spud,
            plug_date=plug if st in ("plugged", "dry") else "",
            td=depth(a.get("measured_vertical_depth"), a.get("true_vertical_depth")),
            horizontal=1 if clean(a.get("directional_status")).upper() == "H" else 0,
            source="New Mexico Oil Conservation Division", recent=1 if st in ("permit", "drilling") else recent(spud)))
    return rows, skipped

def main(path="nm_raw/wells.json", out="data/standard/NM_wells"):
    feats = json.load(open(path))
    rows, skipped = convert(feats)
    if len(rows) < 10000:
        sys.exit(f"NM wells: only {len(rows)} rows from {path} - refusing to overwrite")
    skip = {"OBJECTID", "GlobalID", "details", "files"}          # ids change when OCD reloads the layer; links never matter
    h = hashlib.sha1(json.dumps(sorted(json.dumps({k: v for k, v in f["a"].items() if k not in skip}, sort_keys=True, default=str)
                                       for f in feats)).encode()).hexdigest()
    try: old = json.load(open(out + ".meta.json"))
    except Exception: old = {}
    upd = old["updated"] if old.get("hash") == h else dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes")
    json.dump({"state": "NM", "name": "NM OCD", "updated": upd, "hash": h}, open(out + ".meta.json", "w"))
    print(f"NM wells: {write_split(rows, out)} rows -> {out} (skipped {skipped}; data {'unchanged' if upd == old.get('updated') else 'changed'})", file=sys.stderr)

if __name__ == "__main__":
    main(*sys.argv[1:])
