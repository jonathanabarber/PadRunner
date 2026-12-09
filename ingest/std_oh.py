"""Ohio DNR Division of Oil and Gas Resources Management wells (free map service) -> data/standard/OH_wells/ (per county)
Source: https://gis.ohiodnr.gov/arcgis/rest/services/DOG_Services/Oilgas_Wells_public/MapServer/0  ("Wells by Type", ~242k)
Download: python ingest/arcgis_dump.py <that url> oh_raw/wells.json 1000
Fields used: API_WELLNO (34CCCUUUUU....), WELL_NM ("LEASE     1"), WELL_NO, CO_NAME (operator), WL_CNTY, WL_STATUS_DESC,
STATUS_REAS (DA = dry and abandoned, DM = domestic), MapSymbol_DESC (oil / gas / injection / dry ...), SLANT (H/D/V/O),
WH_LAT/WH_LONG (surface), BH_LAT/BH_LONG (bottom hole), ProducingFormation1 / ProposedFormation, OrphanWellProgramStatus.
No permit/spud dates in this layer. No "last updated" stamp: freshness = when the data last changed (hash in the meta)."""
import hashlib, json, os, re, sys, datetime as dt
from collections import Counter
sys.path.insert(0, os.path.dirname(__file__))
from std import write_split, kind_of

STATUS = {"producing": "active", "plugged and abandoned": "plugged", "final restoration": "plugged", "storage well": "active",
          "active injection": "active", "well drilled": "inactive", "well permitted": "permit", "drilling": "drilling",
          "orphan well - ready": "inactive", "orphan well - pending": "inactive", "unknown status": "unknown",
          "field inspected, well not found": "unknown"}
DROP = {"expired permit", "permit expired", "cancelled"}
ORPHAN_PROGRAM = ("referred", "traditional program assessing", "traditional program scheduled", "traditional program contracted",
                  "loptp committed", "loptp permitted", "federal program scheduled", "federal program contracted", "emergency")
PLACEHOLDER_OPS = {"UNREGISTERED OWNER", "HISTORIC OWNER", "UNKNOWN OWNER"}

def clean(v):
    s = " ".join(str(v).split()) if v is not None else ""
    return "" if s.upper() in ("NULL", "NONE") else s

def well_type(symbol, status):
    """Map symbol by its main word: 'Plugged gas with oil show' -> gas, 'Dry hole with gas show' -> other."""
    s = symbol.lower().strip()
    if s.startswith("plugged "): s = s[8:]
    base = s.split(" with ")[0].strip()
    if status == "storage well" or "storage" in base: return "storage"
    if status == "active injection" or "injection" in base or "disposal" in base: return "swd"
    if "brine" in base or "solution mining" in base: return "service"
    if "strat" in base: return "test"
    if base.startswith(("dry", "lost hole")) or base.endswith("show"): return "other"
    if base in ("oil and gas", "oil & gas"): return "oil_gas"
    if base == "oil": return "oil"
    if base == "gas": return "gas"
    if "water" in base: return "water_supply"
    return "unknown"

def coord(la, lo, box):
    try: la, lo = float(la), float(lo)
    except (TypeError, ValueError): return None
    if lo > 0: lo = -lo
    return (round(la, 6), round(lo, 6)) if box[0] < la < box[1] and box[2] < lo < box[3] else None

def convert(feats):
    rows, skipped = [], {"expired / cancelled permit": 0, "bad api": 0, "no GPS": 0}
    box = (38.3, 42.4, -84.9, -80.4)                 # Ohio incl. Lake Erie wells
    for f in feats:
        a = f["a"]
        st_raw = clean(a.get("WL_STATUS_DESC")).lower()
        if st_raw in DROP: skipped["expired / cancelled permit"] += 1; continue
        api = re.sub(r"\D", "", clean(a.get("API_WELLNO")))
        if len(api) < 10 or not api.startswith("34"): skipped["bad api"] += 1; continue
        sh = coord(a.get("WH_LAT"), a.get("WH_LONG"), box) or coord(f.get("y"), f.get("x"), box)
        if not sh: skipped["no GPS"] += 1; continue
        bh = coord(a.get("BH_LAT"), a.get("BH_LONG"), box)
        reas = clean(a.get("STATUS_REAS")).upper()
        t = well_type(clean(a.get("MapSymbol_DESC")), st_raw)
        if reas == "DM" and t in ("unknown", "oil_gas"): t = "gas"          # domestic (house-gas) well
        st = STATUS.get(st_raw, "unknown")
        if st == "plugged" and (reas == "DA" or t == "other"): st = "dry"
        program = clean(a.get("OrphanWellProgramStatus")).lower()
        orphan = st not in ("plugged", "dry") and (st_raw.startswith("orphan well") or program.startswith(ORPHAN_PROGRAM))
        parts = re.split(r"\s{2,}", str(a.get("WELL_NM") or "").strip())
        wn = clean(a.get("WELL_NO")) or (parts[-1] if len(parts) > 1 else "")
        lease = clean(" ".join(parts[:-1])) if len(parts) > 1 else clean(parts[0])
        if wn and re.search(r"[\s#]" + re.escape(wn) + r"$", lease): lease = re.sub(r"\s*#?\s*" + re.escape(wn) + r"$", "", lease)
        name = f"{lease} {wn}".strip() if lease != wn else lease
        op = clean(a.get("CO_NAME"))
        kind = kind_of(t, st, orphan, name)
        if st == "unknown" and kind == "well": kind = "oth"
        cc = api[2:5]
        horiz = clean(a.get("SLANT")).upper() == "H"
        rows.append(dict(state="OH", api=f"34-{cc}-{api[5:10]}", name=name, lease=lease, well_no=wn,
            operator="" if op.upper() in PLACEHOLDER_OPS else op, county_code=cc, county=clean(a.get("WL_CNTY")).title(),
            field=clean(a.get("ProducingFormation1")) or clean(a.get("ProposedFormation")).title(),
            lat=sh[0], lon=sh[1], bh_lat=bh[0] if bh and bh != sh else "", bh_lon=bh[1] if bh and bh != sh else "",
            type=t, status=st, kind=kind, horizontal=1 if horiz else 0,
            source="Ohio DNR Division of Oil and Gas Resources Management", recent=1 if st in ("permit", "drilling") else 0))
    names = {}
    for r in rows: names.setdefault(r["county_code"], Counter())[r["county"]] += 1
    for r in rows: r["county"] = names[r["county_code"]].most_common(1)[0][0]
    return rows, skipped

def main(path="oh_raw/wells.json", out="data/standard/OH_wells"):
    feats = json.load(open(path))
    rows, skipped = convert(feats)
    if len(rows) < 10000:
        sys.exit(f"OH wells: only {len(rows)} rows from {path} - refusing to overwrite")
    skip = {"OBJECTID", "Last_Inspection_Date"}
    h = hashlib.sha1(json.dumps(sorted(json.dumps({k: v for k, v in f["a"].items() if k not in skip}, sort_keys=True, default=str)
                                       for f in feats)).encode()).hexdigest()
    try: old = json.load(open(out + ".meta.json"))
    except Exception: old = {}
    upd = old["updated"] if old.get("hash") == h else dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes")
    json.dump({"state": "OH", "name": "OH DNR", "updated": upd, "hash": h}, open(out + ".meta.json", "w"))
    print(f"OH wells: {write_split(rows, out)} rows -> {out} (skipped {skipped}; data {'unchanged' if upd == old.get('updated') else 'changed'})", file=sys.stderr)

if __name__ == "__main__":
    main(*sys.argv[1:])
