"""Illinois State Geological Survey (ILOIL) wells -> data/standard/IL_wells/   (free map service, refreshed ~weekly)
Source: https://maps.isgs.illinois.edu/arcgis/rest/services/ILOIL/Wells/MapServer/8  (~207k)
Download: python ingest/arcgis_dump.py <that url> il_raw/wells.json 2000
Fields: API_NUMBER (12 digits 12CCCUUUUUSS), STATUS / STATUS_TEXT ('Oil Producer, Plugged' ...), COMPANY_NAME, FARM_NAME,
FARM_NUM, TOTAL_DEPTH, PERMIT_DATE, COMP_DATE, LATITUDE/LONGITUDE."""
import json, os, re, sys
from collections import Counter
sys.path.insert(0, os.path.dirname(__file__))
from std import write_split, kind_of, recent
from tier2_common import clean, ms_day, depth, api10, write_meta

def classify(text):
    t = text.lower()
    plugged = "plugged" in t
    if t.startswith("dry and abandoned") or t.startswith("junked"): typ, st = "other", "dry"
    elif "oil producer" in t or t.startswith("oil and gas") or "oil well" in t: typ, st = ("oil_gas" if "gas" in t else "oil"), "active"
    elif "gas producer" in t or "coal mine methane" in t or "coal bed methane" in t: typ, st = "gas", "active"
    elif "salt water disposal" in t or "disposal" in t: typ, st = "swd", "active"
    elif "injection" in t: typ, st = "injection", "active"
    elif "gas storage" in t: typ, st = "storage", "active"
    elif "water supply" in t or "water source" in t: typ, st = "water_supply", "active"
    elif "observation" in t or "stratigraphic" in t or "structure test" in t: typ, st = "test", "active"
    elif "permit" in t: typ, st = "unknown", "permit"
    elif "temporarily abandoned" in t: typ, st = "unknown", "temp_abandoned"
    elif "confidential" in t: typ, st = "unknown", "drilling"
    else: typ, st = "unknown", "unknown"
    if plugged: st = "dry" if st == "dry" or typ == "other" else "plugged"
    return typ, st

def convert(feats):
    best, skipped = {}, {"bad api": 0, "no GPS": 0, "stale permit": 0, "duplicate api": 0}
    for f in feats:
        a = f["a"]
        api = api10(clean(a.get("API_NUMBER")), "12")
        if not api: skipped["bad api"] += 1; continue
        try: la, lo = float(a.get("LATITUDE") or f["y"]), float(a.get("LONGITUDE") or f["x"])
        except (TypeError, ValueError): skipped["no GPS"] += 1; continue
        if not (36.9 < la < 42.6 and -91.6 < lo < -87.0): skipped["no GPS"] += 1; continue
        typ, st = classify(clean(a.get("STATUS_TEXT")))
        permit, comp = ms_day(a.get("PERMIT_DATE")), ms_day(a.get("COMP_DATE"))
        if st == "permit" and not recent(permit, years=1): skipped["stale permit"] += 1; continue
        farm, num = clean(a.get("FARM_NAME")), clean(a.get("FARM_NUM"))
        name = f"{farm} {num}".strip()
        kind = kind_of(typ, st, False, name)
        if st == "unknown" and kind == "well": kind = "oth"
        row = dict(state="IL", api=api, name=name, lease=farm, well_no=num, operator=clean(a.get("COMPANY_NAME")),
            county_code=api[3:6], county="", field="", lat=round(la, 6), lon=round(lo, 6), type=typ, status=st, kind=kind,
            permit_no=clean(a.get("PERMIT_NUMBER")), permit_date=permit, completion_date=comp, td=depth(a.get("TOTAL_DEPTH")),
            horizontal=1 if re.search(r"\dH\d?$", num.upper()) else 0, source="Illinois State Geological Survey (ILOIL)",
            recent=1 if st in ("permit", "drilling") else recent(permit, comp))
        if api in best:
            skipped["duplicate api"] += 1
            if (best[api]["permit_date"] or "") >= (permit or ""): continue
        best[api] = row
    return list(best.values()), skipped

IL_COUNTY = dict(zip([f"{n:03d}" for n in range(1, 205, 2)], (
    "Adams Alexander Bond Boone Brown Bureau Calhoun Carroll Cass Champaign Christian Clark Clay Clinton Coles Cook Crawford "
    "Cumberland DeKalb DeWitt Douglas DuPage Edgar Edwards Effingham Fayette Ford Franklin Fulton Gallatin Greene Grundy Hamilton "
    "Hancock Hardin Henderson Henry Iroquois Jackson Jasper Jefferson Jersey JoDaviess Johnson Kane Kankakee Kendall Knox Lake "
    "LaSalle Lawrence Lee Livingston Logan McDonough McHenry McLean Macon Macoupin Madison Marion Marshall Mason Massac Menard "
    "Mercer Monroe Montgomery Morgan Moultrie Ogle Peoria Perry Piatt Pike Pope Pulaski Putnam Randolph Richland RockIsland "
    "St.Clair Saline Sangamon Schuyler Scott Shelby Stark Stephenson Tazewell Union Vermilion Wabash Warren Washington Wayne "
    "White Whiteside Will Williamson Winnebago Woodford").split()))
FIX = {"JoDaviess": "Jo Daviess", "RockIsland": "Rock Island", "St.Clair": "St. Clair"}

def main(path="il_raw/wells.json", out="data/standard/IL_wells"):
    feats = json.load(open(path))
    rows, skipped = convert(feats)
    for r in rows: r["county"] = FIX.get(IL_COUNTY.get(r["county_code"], ""), IL_COUNTY.get(r["county_code"], r["county_code"]))
    if len(rows) < 10000: sys.exit(f"IL wells: only {len(rows)} rows - refusing to overwrite")
    write_meta(out, "IL", "IL State Geol. Survey", hash_src=json.dumps(sorted(json.dumps(r, sort_keys=True) for r in rows)))
    print(f"IL wells: {write_split(rows, out)} rows -> {out} (skipped {skipped})", file=sys.stderr)

if __name__ == "__main__":
    main(*sys.argv[1:])
