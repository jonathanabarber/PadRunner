"""Manitoba Petroleum Branch well locations -> data/standard/MB_wells/   (free shapefile, checked nightly)
Source: https://www.gov.mb.ca/iem/petroleum/gis/wells.zip   (~12k wells; the zip has no .shx, so GDAL rebuilds it)
Read:   python ingest/std_mb.py mb_raw/wells.zip   (pyogrio + pyproj)
Fields: LICENCE, NAME, LOCATION ('01-35-06-23 W1'), COMPANY, DEVIATION_ (V/H/D), STATUS (COOP, ABD P, ABD D, WIW, CAN, SUSP COOP,
SWD, LOC, COMP, ABD PTH, ABD STH, WSW, ... - see https://www.gov.mb.ca/iem/petroleum/reports/well_status.pdf), STATUS_DAT,
EASTING/NORTHING (UTM zone 14, NAD83). Manitoba wells are keyed by licence number."""
import datetime as dt, json, os, sys
sys.path.insert(0, os.path.dirname(__file__))
from std import write_split, kind_of, recent
from tier2_common import clean, write_meta
from ca_common import area, fill_area_names, http_date

def classify(code):
    """STATUS code -> (type, status) or None to drop."""
    c = " ".join(code.upper().split())
    if c in ("CAN", "NOT ISSUED"): return None
    plugged = c.startswith("ABD ") and c != "ABDG"
    susp = c.startswith("SUSP ")
    base = c.split(" ", 1)[1] if (plugged or susp or c.startswith("RESUMED ")) else c
    t = {"P": "oil", "COOP": "oil", "PROD GAS": "gas", "WIW": "injection", "GIW": "injection", "WAG": "injection", "SWD": "swd",
         "WSW": "water_supply", "SSW": "other", "PTH": "test", "STH": "test", "DUAL": "oil", "D": "other", "J": "other",
         "ST": "unknown", "COMINGLED": "oil"}.get(base, "unknown")
    if plugged: return t, ("dry" if base == "D" else "plugged")
    if susp: return t, "inactive"
    if c in ("COOP", "RESUMED COOP", "PROD GAS", "WIW", "GIW", "WAG", "SWD", "RESUMED SWD", "RESUMED WIW", "WSW", "RESUMED WSW",
             "SSW", "COMINGLED", "RECOMPLETED"): return t, "active"
    if c == "LOC": return "unknown", "permit"
    if c == "ST": return "unknown", "inactive"
    if c in ("PTH", "STH"): return "test", "inactive"
    if c == "ABDG": return "unknown", "inactive"
    return "unknown", "drilling"     # COMP, DR, CSG, LOG, WOC, WOSR ... = a rig or service crew is on it

def convert(recs):
    """recs: dicts with the shapefile fields plus 'lat'/'lon' (already converted from UTM)."""
    best, skipped = {}, {"cancelled / stale location": 0, "no location": 0, "duplicate licence": 0}
    for a in recs:
        c = classify(clean(a.get("STATUS")))
        if not c: skipped["cancelled / stale location"] += 1; continue
        t, st = c
        sd = clean(a.get("STATUS_DAT"))[:10]
        if st == "permit" and not (sd and recent(sd, years=1)): skipped["cancelled / stale location"] += 1; continue
        if st == "drilling" and not (sd and recent(sd, years=1)): st = "inactive"     # an old 'completing' status was never updated
        la, lo = a.get("lat"), a.get("lon")
        if not (isinstance(la, float) and 48.9 < la < 60.1 and -102.1 < lo < -88.9): skipped["no location"] += 1; continue
        lic = str(a.get("LICENCE") or "").strip()
        if not lic or lic == "0": skipped["no location"] += 1; continue
        loc = clean(a.get("LOCATION"))
        code, aname = area(loc, la, lo)
        name = clean(a.get("NAME"))
        kind = kind_of(t, st, False, name)
        if st == "unknown" and kind == "well": kind = "oth"
        row = dict(state="MB", api=lic, name=name, lease=name, well_no="", operator=clean(a.get("COMPANY")), county_code=code,
            county=aname, field="", lat=round(la, 6), lon=round(lo, 6), type=t, status=st, kind=kind, permit_no=loc,
            permit_date=sd if st == "permit" else "", spud_date="", completion_date="", plug_date=sd if st in ("plugged", "dry") else "",
            td="", horizontal=1 if clean(a.get("DEVIATION_")).upper() == "H" else 0, source="Manitoba Petroleum Branch",
            recent=1 if st in ("permit", "drilling") else 0)
        if lic in best: skipped["duplicate licence"] += 1; continue
        best[lic] = row
    rows = list(best.values())
    fill_area_names(rows)
    return rows, skipped

def read_zip(path):
    import pyogrio, pyproj
    pyogrio.set_gdal_config_options({"SHAPE_RESTORE_SHX": "YES"})
    if path.endswith(".zip"):          # unzip: GDAL can only rebuild the missing .shx next to a real file
        import zipfile, tempfile, glob
        tmp = tempfile.mkdtemp(); zipfile.ZipFile(path).extractall(tmp)
        path = sorted(glob.glob(os.path.join(tmp, "**", "*.shp"), recursive=True))[0]
    meta, _, _, data = pyogrio.raw.read(path, read_geometry=False)
    cols = list(meta["fields"])
    tr = pyproj.Transformer.from_crs("EPSG:26914", "EPSG:4326", always_xy=True)
    recs = []
    for vals in zip(*data):
        a = dict(zip(cols, vals))
        a = {k: (v.item() if hasattr(v, "item") else v) for k, v in a.items()}
        if a.get("STATUS_DAT") is not None: a["STATUS_DAT"] = str(a["STATUS_DAT"])[:10]
        try: lo, la = tr.transform(float(a["EASTING"]), float(a["NORTHING"])); a["lat"], a["lon"] = float(la), float(lo)
        except (TypeError, ValueError, KeyError): pass
        recs.append(a)
    return recs

def main(path="mb_raw/wells.zip", out="data/standard/MB_wells", updated=None):
    recs = json.load(open(path)) if path.endswith(".json") else read_zip(path)
    rows, skipped = convert(recs)
    updated = http_date(updated) if updated else None
    if len(rows) < 6000: sys.exit(f"MB wells: only {len(rows)} rows - refusing to overwrite")
    write_meta(out, "MB", "Manitoba Petroleum Branch", updated=updated,
               hash_src=None if updated else json.dumps(sorted(json.dumps(r, sort_keys=True) for r in rows)))
    print(f"MB wells: {write_split(rows, out)} rows -> {out} (skipped {skipped})", file=sys.stderr)

if __name__ == "__main__":
    main(*sys.argv[1:])
