"""Alaska Oil and Gas Conservation Commission wells (AOGCC public map service) -> data/standard/AK_wells/ (per API area code)
Source: https://maps.commerce.alaska.gov/server/rest/services/AOGCC/AOGCC_SQL_Test/MapServer
        surface-hole layers 1 (exploration), 5 (development), 9 (service/injection)
Download: python ingest/arcgis_dump.py <layer url> ak_raw/<1|5|9>.json 2000   (one file per layer)
Fields: API ('50-009-20006-90-00'), WellName, Permit, WellStatus (P&A, 1-OIL, 1-GAS, SUSP, SI, WAGIN ...), WellClass, Latitude/Longitude.
No operator or dates in this service (the AOGCC Data Miner has them but refuses scripted downloads).
Sidetracks share the surface hole and the 10-digit API: the original bore (suffix 00) wins, else the first seen.
Freshness: when the data last changed (hash kept in the meta)."""
import glob, hashlib, json, os, re, sys, datetime as dt
sys.path.insert(0, os.path.dirname(__file__))
from std import write_split, kind_of

LAYER_KIND = {"1": "exploration", "5": "development", "9": "service"}

def classify(status, layer):
    s = status.upper().strip()
    if s in ("P&A", "PA"): return "plugged", None
    if s.startswith("SUSP"): return "inactive", None
    if s in ("SI", "SHUT-IN"): return "shut_in", None
    if s == "OBSW": return "active", "test"
    if s in ("WTRSP", "WSW"): return "active", "water_supply"
    if s in ("GSTOR",) or s.endswith("G-GS"): return "active", "storage"
    if s == "GEOTH": return "active", "service"
    if s in ("SPLUG",): return "plugged", None
    if "DSPL" in s or "DISP" in s: return "active", "swd"
    if "INJ" in s or s in ("WAGIN", "MWAG"): return "active", "injection"
    if "OIL" in s or s.endswith("O"): return "active", "oil"
    if "GAS" in s: return "active", "gas"
    if "WS" in s or "WATER" in s: return "active", "water_supply"
    return "unknown", None

def borough(api):
    return api[2:5]

def convert(files):
    best, skipped = {}, {"bad api": 0, "no GPS": 0, "sidetrack (same surface hole)": 0}
    for path in sorted(files):
        layer = re.sub(r"\D", "", os.path.basename(path)) or "5"
        for f in json.load(open(path)):
            a = f["a"]
            digits = re.sub(r"\D", "", a.get("API") or "")
            if len(digits) < 10 or not digits.startswith("50"): skipped["bad api"] += 1; continue
            la, lo = a.get("Latitude"), a.get("Longitude")
            if not isinstance(la, (int, float)): la, lo = f.get("y"), f.get("x")
            try: la, lo = float(la), float(lo)
            except (TypeError, ValueError): skipped["no GPS"] += 1; continue
            if not (51 < la < 71.6 and (-180 < lo < -129 or 172 < lo < 180)): skipped["no GPS"] += 1; continue
            st, t = classify(a.get("WellStatus") or "", layer)
            if t is None: t = "injection" if layer == "9" else "unknown"
            if st == "plugged" and LAYER_KIND.get(layer) == "exploration" and t == "unknown": t = "other"
            name = " ".join(str(a.get("WellName") or "").split())
            m = re.match(r"(.*\S)\s+(\S+)$", name)
            lease, wn = (m[1], m[2]) if m else (name, "")
            kind = kind_of(t, st, False, name)
            if st == "unknown" and kind == "well": kind = "oth"
            key = digits[:10]
            main_bore = digits[10:12] in ("", "00")
            row = dict(state="AK", api=f"50-{key[2:5]}-{key[5:10]}", name=name, lease=lease, well_no=wn, operator="",
                county_code=borough(key), county="", field="", lat=round(la, 6), lon=round(lo, 6), type=t, status=st, kind=kind,
                permit_no=str(a.get("Permit") or ""), source="Alaska Oil and Gas Conservation Commission", recent=0)
            if key in best:
                skipped["sidetrack (same surface hole)"] += 1
                if not main_bore or best[key][0]: continue
            best[key] = (main_bore, row)
    return [r for _, r in best.values()], skipped

def area(la, lo):
    """AOGCC API 'county' codes are not boroughs: name the area by location instead."""
    if la >= 68: return "North Slope"
    if 59 <= la < 62.5 and -154.5 <= lo <= -148.5: return "Cook Inlet / Kenai"
    return "Interior & other"

def main(folder="ak_raw", out="data/standard/AK_wells"):
    files = glob.glob(os.path.join(folder, "*.json"))
    rows, skipped = convert(files)
    for r in rows: r["county"] = area(r["lat"], r["lon"])
    if len(rows) < 2000:
        sys.exit(f"AK wells: only {len(rows)} rows from {folder} - refusing to overwrite")
    h = hashlib.sha1(json.dumps(sorted(json.dumps(r, sort_keys=True) for r in rows)).encode()).hexdigest()
    try: old = json.load(open(out + ".meta.json"))
    except Exception: old = {}
    upd = old["updated"] if old.get("hash") == h else dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes")
    json.dump({"state": "AK", "name": "AK AOGCC", "updated": upd, "hash": h}, open(out + ".meta.json", "w"))
    print(f"AK wells: {write_split(rows, out)} rows -> {out} (skipped {skipped})", file=sys.stderr)

if __name__ == "__main__":
    main(*sys.argv[1:])
