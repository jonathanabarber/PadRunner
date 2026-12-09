"""Michigan EGLE (Geologic Resources Management Division) wells -> data/standard/MI_wells/  (free map service, nightly from RBDMS)
Source: https://gisagoegle.state.mi.us/arcgis/rest/services/EGLE/GrmdOpenData/MapServer/10  ("Well Surface Hole Locations", ~93k)
Download: python ingest/arcgis_dump.py <that url> mi_raw/wells.json 2000
Fields: api_num (14 digits 21CCCUUUUUSSCC), WellNameFull / WellName / WellNumber, CompanyName, CountyName, WellType, WellStatus,
Slant (V/D/H), DTD / TVD, FieldName, ProducingFormation, PermitDate, PluggingDate, Y/X (lat/lon NAD83).
"Part 625" wells are mineral wells (test holes, brine, solution mining): kept as Other."""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(__file__))
from std import write_split, kind_of, recent
from tier2_common import clean, ms_day, depth, api10, write_meta

STATUS = {"producing": "active", "active": "active", "plugging approved": "plugged", "plugging completed": "plugged",
          "plugging approved - part 616": "plugged", "plugging completed- part 616": "plugged", "shut_in": "shut_in",
          "temporarily abandoned": "temp_abandoned", "orphan": "inactive", "owner abandoned": "inactive",
          "permitted well": "permit", "plugged back": "inactive", "well completed": "active", "drilling completed": "drilling",
          "injection suspended": "inactive", "suspended operations": "inactive", "water supply": "active"}
DROP = {"terminated permit", "sump"}

def wtype(s):
    s = s.lower()
    if s.startswith("part 625"): return "service"
    if "storage" in s: return "storage"
    if "disposal" in s: return "swd"
    if "injection" in s: return "injection"
    if "observation" in s: return "test"
    if s in ("dry hole", "lost hole"): return "other"
    if s == "oil well": return "oil"
    if "gas" in s: return "gas"
    if "water supply" in s: return "water_supply"
    return "unknown"

def convert(feats):
    best, skipped = {}, {"terminated permit": 0, "bad api": 0, "no GPS": 0, "sidetrack / older record": 0}
    for f in feats:
        a = f["a"]
        st_raw = clean(a.get("WellStatus")).lower()
        if st_raw in DROP: skipped["terminated permit"] += 1; continue
        api = api10(clean(a.get("api_num")), "21")
        if not api: skipped["bad api"] += 1; continue
        try: la, lo = float(a.get("Y") or f["y"]), float(a.get("X") or f["x"])
        except (TypeError, ValueError): skipped["no GPS"] += 1; continue
        if not (41.6 < la < 48.4 and -90.5 < lo < -82.1): skipped["no GPS"] += 1; continue
        t = wtype(clean(a.get("WellType")))
        st = STATUS.get(st_raw, "unknown")
        if st == "plugged" and t == "other": st = "dry"
        permit, plug = ms_day(a.get("PermitDate")), ms_day(a.get("PluggingDate"))
        if st == "permit" and not recent(permit, years=2): skipped["terminated permit"] += 1; continue
        name = clean(a.get("WellNameFull")) or f"{clean(a.get('WellName'))} {clean(a.get('WellNumber'))}".strip()
        kind = kind_of(t, st, st_raw in ("orphan", "owner abandoned"), name)
        if st == "unknown" and kind == "well": kind = "oth"
        row = dict(state="MI", api=api, name=name, lease=clean(a.get("WellName")), well_no=clean(a.get("WellNumber")),
            operator="" if clean(a.get("CompanyName")).upper() == "UNKNOWN" else " ".join(clean(a.get("CompanyName")).split()),
            county_code=api[3:6], county=clean(a.get("CountyName")).title(),
            field=clean(a.get("FieldName")).title() or clean(a.get("ProducingFormation")).title(),
            lat=round(la, 6), lon=round(lo, 6), type=t, status=st, kind=kind, permit_no=clean(a.get("PermitNumber")),
            permit_date=permit, plug_date=plug if st in ("plugged", "dry") else "", td=depth(a.get("DTD"), a.get("TVD")),
            horizontal=1 if clean(a.get("Slant")).upper() == "H" else 0, source="Michigan EGLE Geologic Resources Management Division",
            recent=1 if st in ("permit", "drilling") else recent(permit))
        if api in best:
            skipped["sidetrack / older record"] += 1
            if (best[api]["permit_date"] or "") >= (permit or ""): continue
        best[api] = row
    rows = list(best.values())
    from collections import Counter
    names = {}
    for r in rows:
        if r["county"]: names.setdefault(r["county_code"], Counter())[r["county"]] += 1
    for r in rows:
        if not r["county"] and r["county_code"] in names: r["county"] = names[r["county_code"]].most_common(1)[0][0]
    return rows, skipped

def main(path="mi_raw/wells.json", out="data/standard/MI_wells"):
    rows, skipped = convert(json.load(open(path)))
    if len(rows) < 10000: sys.exit(f"MI wells: only {len(rows)} rows - refusing to overwrite")
    write_meta(out, "MI", "MI EGLE", hash_src=json.dumps(sorted(json.dumps(r, sort_keys=True) for r in rows)))
    print(f"MI wells: {write_split(rows, out)} rows -> {out} (skipped {skipped})", file=sys.stderr)

if __name__ == "__main__":
    main(*sys.argv[1:])
