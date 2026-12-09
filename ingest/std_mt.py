"""Montana Board of Oil and Gas Conservation wells -> data/standard/MT_wells/ (one CSV per county)
Main input: the Board's GIS well file (free, rebuilt about monthly; NAD83 lon/lat points):
  https://bogfiles.dnrc.mt.gov/GISData/WellSurface/Wells.zip   (wells.shp/.dbf)
Fallback input: mt_raw/wells.json from mt_download.py (the Board's ArcGIS map service, same fields, refreshed less often).
Fields used: API_WellNo (14 digits, 25CCCUUUUU....), Well_Nm ("Lease  Number", two spaces), CoName, Status, Type,
Completed (MM/DD/YYYY), DTD (total depth), Prod_Field, Reg_Field. There is no spud or permit date in either.
Freshness: Wells.zip -> its server time (curl -R); map service -> when the data last changed (hash kept in the meta)."""
import glob, hashlib, json, os, re, sys, tempfile, zipfile, datetime as dt
sys.path.insert(0, os.path.dirname(__file__))
from std import write_split, kind_of, recent
from shp_points import read_points

DBF_KEYS = {"API_WellNo": "apiwellnumber", "CoName": "companyname", "Well_Nm": "wellname", "Status": "status", "Type": "type",
            "Completed": "completed", "DTD": "dtd", "Prod_Field": "productionfield", "Reg_Field": "reg_field"}

def read_zip(path):
    """Wells.zip -> same feature list as mt_download.py ({"a": attrs with map-service names, "x": lon, "y": lat})."""
    with tempfile.TemporaryDirectory() as td:
        with zipfile.ZipFile(path) as z: z.extractall(td)
        shp = [p for p in glob.glob(td + "/**/*.shp", recursive=True) if os.path.basename(p).lower() == "wells.shp"]
        _, pts = read_points(shp[0])
    return [{"a": {DBF_KEYS.get(k, k): v for k, v in r.items()}, "x": x, "y": y} for x, y, r in pts]

COUNTY = {"001": "Beaverhead", "003": "Big Horn", "005": "Blaine", "007": "Broadwater", "009": "Carbon", "011": "Carter",
          "013": "Cascade", "015": "Chouteau", "017": "Custer", "019": "Daniels", "021": "Dawson", "023": "Deer Lodge",
          "025": "Fallon", "027": "Fergus", "029": "Flathead", "031": "Gallatin", "033": "Garfield", "035": "Glacier",
          "037": "Golden Valley", "039": "Granite", "041": "Hill", "043": "Jefferson", "045": "Judith Basin", "047": "Lake",
          "049": "Lewis and Clark", "051": "Liberty", "053": "Lincoln", "055": "McCone", "057": "Madison", "059": "Meagher",
          "061": "Mineral", "063": "Missoula", "065": "Musselshell", "067": "Park", "069": "Petroleum", "071": "Phillips",
          "073": "Pondera", "075": "Powder River", "077": "Powell", "079": "Prairie", "081": "Ravalli", "083": "Richland",
          "085": "Roosevelt", "087": "Rosebud", "089": "Sanders", "091": "Sheridan", "093": "Silver Bow", "095": "Stillwater",
          "097": "Sweet Grass", "099": "Teton", "101": "Toole", "103": "Treasure", "105": "Valley", "107": "Wheatland",
          "109": "Wibaux", "111": "Yellowstone"}
STATUS = {"producing": "active", "completed": "active", "active injection": "active", "domestic": "active",
          "shut in": "shut_in", "temporarily abandoned": "temp_abandoned",
          "p&a - approved": "plugged", "abandoned": "plugged", "abandoned - unapproved": "plugged",
          "permit to drill": "permit", "permitted injection well": "permit", "spudded": "drilling",
          "not completed": "inactive", "revoked inj. permit": "inactive",
          "water well, completed": "active", "water well, released": "active",     # handed over to the landowner as a water well
          "other": "unknown", "unknown": "unknown"}
DROP = {"expired, not released"}                                                 # expired permits, never drilled
TYPE = {"oil": "oil", "gas": "gas", "coal bed methane": "gas", "injection - disposal": "swd", "injection, eor": "injection",
        "injection, indian lands": "injection", "gas storage": "storage", "monitor/observation": "test",
        "stratigraphic test": "test", "water source": "water_supply", "domestic water": "water_supply",
        "dry hole": "other", "unknown": "unknown"}

def mdy(s):
    m = re.match(r"\s*(\d{1,2})/(\d{1,2})/(\d{4})", str(s or ""))
    if not m: return ""
    y, mo, d = int(m[3]), int(m[1]), int(m[2])
    return f"{y:04d}-{mo:02d}-{d:02d}" if 1880 < y < 2100 and 1 <= mo <= 12 and 1 <= d <= 31 else ""

def clean(v):
    s = "" if v is None else str(v).strip().strip('"').strip()
    return "" if s.lower() == "null" else s

def convert(feats):
    rows, skipped = [], {"expired permit": 0, "bad api": 0, "no GPS": 0}
    for f in feats:
        a = f["a"]
        st_raw = clean(a.get("status")).lower()
        if st_raw in DROP: skipped["expired permit"] += 1; continue
        api = re.sub(r"\D", "", clean(a.get("apiwellnumber")))
        if len(api) < 10 or not api.startswith("25"): skipped["bad api"] += 1; continue
        try: la, lo = float(f["y"]), float(f["x"])
        except (TypeError, ValueError): skipped["no GPS"] += 1; continue
        if not (44.3 < la < 49.1 and -116.2 < lo < -103.9): skipped["no GPS"] += 1; continue
        ty_raw = clean(a.get("type")).lower()
        t = TYPE.get(ty_raw, "unknown")
        if st_raw.startswith("water well"): t = "water_supply"
        st = STATUS.get(st_raw, "unknown")
        if ty_raw == "dry hole" and st in ("plugged", "unknown", "active") and not st_raw.startswith("water well"): st = "dry"
        name = " ".join(clean(a.get("wellname")).split())
        parts = re.split(r"\s{2,}", clean(a.get("wellname")))
        lease, wn = (" ".join(parts[:-1]).strip(), parts[-1].strip()) if len(parts) > 1 else (name, "")
        kind = kind_of(t, st, False, name)
        if st == "unknown" and kind == "well": kind = "oth"     # old records with no status: "Other" (off by default)
        comp = mdy(a.get("completed"))
        try: td = int(float(a.get("dtd") or 0))
        except (TypeError, ValueError): td = 0
        td = str(td) if td > 0 else ""
        cc = api[2:5]
        rows.append(dict(state="MT", api=f"{api[:2]}-{cc}-{api[5:10]}", name=name, lease=lease, well_no=wn,
            operator=clean(a.get("companyname")), county_code=cc, county=COUNTY.get(cc, cc),
            field=clean(a.get("productionfield")) or clean(a.get("reg_field")), lat=round(la, 6), lon=round(lo, 6),
            type=t, status=st, kind=kind, completion_date=comp, td=td,
            horizontal=1 if re.search(r"H[XR\d]?$", wn.upper().replace(" ", "")) else 0,     # 1-2H, 2-15-2HX, AH
            source="Montana Board of Oil & Gas Conservation", recent=1 if st in ("permit", "drilling") else recent(comp)))
    return rows, skipped

def main(path="mt_raw/Wells.zip", out="data/standard/MT_wells"):
    is_zip = zipfile.is_zipfile(path)
    feats = read_zip(path) if is_zip else json.load(open(path))
    rows, skipped = convert(feats)
    if len(rows) < 1000:
        sys.exit(f"MT wells: only {len(rows)} rows from {path} - refusing to overwrite")
    h = hashlib.sha1(json.dumps(sorted(json.dumps(f["a"], sort_keys=True, default=str) + f"{f['x']},{f['y']}" for f in feats)).encode()).hexdigest()
    try: old = json.load(open(out + ".meta.json"))
    except Exception: old = {}
    if is_zip: upd = dt.datetime.fromtimestamp(os.path.getmtime(path), dt.timezone.utc).isoformat(timespec="minutes")
    else: upd = old["updated"] if old.get("hash") == h else dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes")
    json.dump({"state": "MT", "name": "MT Board of O&G", "updated": upd, "hash": h}, open(out + ".meta.json", "w"))
    print(f"MT wells: {write_split(rows, out)} rows -> {out} (skipped {skipped}; data {'unchanged' if upd == old.get('updated') else 'changed'})", file=sys.stderr)

if __name__ == "__main__":
    main(*sys.argv[1:])
