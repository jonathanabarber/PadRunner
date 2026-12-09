"""Kentucky Geological Survey oil & gas well records -> data/standard/KY_wells/   (free map service, refreshed nightly)
Source: https://kgs.uky.edu/arcgis/rest/services/KYOilGas/KYOilGasWells_SZ_OneLayer/MapServer/0   (~194k records)
Download: python ingest/arcgis_dump.py <that url> ky_raw/wells.json 10000
Fields: API_Number, farm_name, well_number, most_recent_operator / operator, county_name, north_latitude83 / west_longitude83,
bogus_location (-1 = location not trusted), original_result_symbol (OIL, GAS, O&G, CBM, D&A, LOC, TRM, SRV, STR, MSC),
plugged (-1 = yes), date_permit_issued, date_spudded, date_completed, date_plugged, total_depth, pool_name, bore_type (V/H/D).
KGS keeps the drilling result, not a current producing status: unplugged producers show as active."""
import json, os, re, sys
from collections import Counter
sys.path.insert(0, os.path.dirname(__file__))
from std import write_split, kind_of, recent
from tier2_common import clean, ms_day, depth, api10, write_meta

RESULT = {"OIL": "oil", "GAS": "gas", "O&G": "oil_gas", "CBM": "gas", "D&A": "other", "SRV": "injection", "STR": "test",
          "MSC": "other", "LOC": "unknown"}

def convert(feats):
    best, skipped = {}, {"terminated / stale permit": 0, "no API number": 0, "no or untrusted location": 0, "duplicate api": 0}
    for f in feats:
        a = f["a"]
        res = clean(a.get("original_result_symbol")).upper()
        if res == "TRM": skipped["terminated / stale permit"] += 1; continue
        api = api10(clean(a.get("API_Number")), "16")
        if not api: skipped["no API number"] += 1; continue
        if a.get("bogus_location") == -1: skipped["no or untrusted location"] += 1; continue
        la, lo = a.get("north_latitude83"), a.get("west_longitude83")
        try: la, lo = float(la), -abs(float(lo))
        except (TypeError, ValueError):
            try: la, lo = float(f["y"]), float(f["x"])
            except (TypeError, ValueError): skipped["no or untrusted location"] += 1; continue
        if not (36.4 < la < 39.2 and -89.6 < lo < -81.9): skipped["no or untrusted location"] += 1; continue
        t = RESULT.get(res, "unknown")
        permit, spud, comp, plug = (ms_day(a.get(k)) for k in ("date_permit_issued", "date_spudded", "date_completed", "date_plugged"))
        plugged = a.get("plugged") == -1
        if res == "LOC":
            if spud or comp: st = "drilling" if recent(spud or comp) else "unknown"
            elif permit and recent(permit, years=1): st = "permit"
            else: skipped["terminated / stale permit"] += 1; continue
        elif res == "D&A": st = "dry"
        else: st = "plugged" if plugged else "active"
        if plugged and st not in ("dry",): st = "plugged"
        farm, num = clean(a.get("farm_name")), clean(a.get("well_number"))
        name = f"{farm} {num}".strip()
        op = clean(a.get("most_recent_operator")) or clean(a.get("operator"))
        kind = kind_of(t, st, False, name)
        if st == "unknown" and kind == "well": kind = "oth"
        row = dict(state="KY", api=api, name=name, lease=farm, well_no=num, operator=op, county_code=api[3:6],
            county=clean(a.get("county_name")).title(), field=clean(a.get("pool_name")).title(), lat=round(la, 6), lon=round(lo, 6),
            type=t, status=st, kind=kind, permit_no=clean(a.get("permit")), permit_date=permit, spud_date=spud, completion_date=comp,
            plug_date=plug if st in ("plugged", "dry") else "", td=depth(a.get("total_depth"), a.get("measured_depth")),
            horizontal=1 if clean(a.get("bore_type")).upper() == "H" else 0, source="Kentucky Geological Survey",
            recent=1 if st in ("permit", "drilling") else recent(spud, permit))
        if api in best:
            skipped["duplicate api"] += 1
            if (best[api]["permit_date"] or best[api]["spud_date"] or "") >= (permit or spud or ""): continue
        best[api] = row
    rows = list(best.values())
    names = {}
    for r in rows:
        if r["county"] and r["county"] != "Unknown": names.setdefault(r["county_code"], Counter())[r["county"]] += 1
    for r in rows: r["county"] = names[r["county_code"]].most_common(1)[0][0] if r["county_code"] in names else r["county"]
    return rows, skipped

def main(path="ky_raw/wells.json", out="data/standard/KY_wells"):
    rows, skipped = convert(json.load(open(path)))
    if len(rows) < 10000: sys.exit(f"KY wells: only {len(rows)} rows - refusing to overwrite")
    write_meta(out, "KY", "KY Geological Survey", hash_src=json.dumps(sorted(json.dumps(r, sort_keys=True) for r in rows)))
    print(f"KY wells: {write_split(rows, out)} rows -> {out} (skipped {skipped})", file=sys.stderr)

if __name__ == "__main__":
    main(*sys.argv[1:])
