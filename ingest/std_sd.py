"""South Dakota oil & gas permits and wells (DANR / SD Geological Survey) -> data/standard/SD_wells/   (free map service, nightly)
Source: https://gis.usd.edu/arcgis/rest/services/SDGS_Interactive_Data_Map/MapServer/9   (~2.1k records, re-exported by the state)
Download: python ingest/arcgis_dump.py <that url> sd_raw/wells.json 2000
Fields: API_Number ("40 003 05001"), Permit, Operator, Well_Name, County, lat/long, Well_Type_Current (Oil, Gas, Dry Hole[-show],
Water Injection, Air Injection, Salt Water Disposal, Water Supply, None), Well_AdminStatus (Producing, Shut In, Plugged and
Abandoned, Injecting, Temporarily Abandoned, Never drilled, Not Spudded, Converted-...), Date_Issued, Date_Spud, Date_plug,
EXPORT_DATE (when the state last refreshed the layer)."""
import datetime as dt, json, os, sys
sys.path.insert(0, os.path.dirname(__file__))
from std import write_split, kind_of, recent
from tier2_common import clean, ms_day, split_name, api10, write_meta

TYPE = {"OIL": "oil", "GAS": "gas", "WATER INJECTION": "injection", "AIR INJECTION": "injection", "GAS INJECTION": "injection",
        "SALT WATER DISPOSAL": "swd", "WATER SUPPLY": "water_supply"}

def classify(wtype, admin):
    t = "other" if wtype.startswith("DRY HOLE") else TYPE.get(wtype, "unknown")
    if admin.startswith("CONVERTED-"):
        return ("gas" if "GAS" in admin else "water_supply"), "active"
    if admin == "PLUGGED AND ABANDONED": return t, ("dry" if t == "other" else "plugged")
    st = {"PRODUCING": "active", "INJECTING": "active", "SHUT IN": "shut_in", "TEMPORARILY ABANDONED": "temp_abandoned",
          "ABANDONED-NOT REGULATED": "inactive", "NEVER DRILLED": "permit", "NOT SPUDDED": "permit"}.get(admin, "unknown")
    return t, st

def convert(feats):
    best, skipped = {}, {"never drilled": 0, "no API number": 0, "no location": 0, "duplicate api": 0}
    newest = 0
    for f in feats:
        a = f["a"]
        if isinstance(a.get("EXPORT_DATE"), (int, float)): newest = max(newest, a["EXPORT_DATE"])
        t, st = classify(clean(a.get("Well_Type_Current")).upper(), clean(a.get("Well_AdminStatus")).upper())
        permit, spud, plug = (ms_day(a.get(k)) for k in ("Date_Issued", "Date_Spud", "Date_plug"))
        if st == "permit" and not (permit and recent(permit, years=1)): skipped["never drilled"] += 1; continue
        api = api10(clean(a.get("API_Number")), "40")
        if not api: skipped["no API number"] += 1; continue
        try: la, lo = float(a.get("lat")), float(a.get("long"))
        except (TypeError, ValueError):
            try: la, lo = float(f["y"]), float(f["x"])
            except (TypeError, ValueError): skipped["no location"] += 1; continue
        if not (42.4 < la < 46.0 and -104.1 < lo < -96.4): skipped["no location"] += 1; continue
        name = clean(a.get("Well_Name"))
        lease, num = split_name(name.replace("No.", " ").strip())
        kind = kind_of(t, st, False, name)
        if st == "unknown" and kind == "well": kind = "oth"
        row = dict(state="SD", api=api, name=name, lease=lease, well_no=num, operator=clean(a.get("Operator")), county_code=api[3:6],
            county=clean(a.get("County")).title(), field="", lat=round(la, 6), lon=round(lo, 6), type=t, status=st, kind=kind,
            permit_no=clean(a.get("Permit")), permit_date=permit, spud_date=spud, completion_date="",
            plug_date=plug if st in ("plugged", "dry") else "", td="", horizontal=0, source="South Dakota DANR",
            recent=1 if st in ("permit", "drilling") else recent(spud, permit))
        if api in best:
            skipped["duplicate api"] += 1
            if (best[api]["permit_date"] or "") >= (permit or ""): continue
        best[api] = row
    updated = (dt.datetime(1970, 1, 1, tzinfo=dt.timezone.utc) + dt.timedelta(milliseconds=newest)).isoformat(timespec="minutes") if newest else None
    return list(best.values()), skipped, updated

def main(path="sd_raw/wells.json", out="data/standard/SD_wells"):
    rows, skipped, updated = convert(json.load(open(path)))
    if len(rows) < 1200: sys.exit(f"SD wells: only {len(rows)} rows - refusing to overwrite")
    write_meta(out, "SD", "South Dakota DANR", updated=updated, hash_src=None if updated else json.dumps(sorted(json.dumps(r, sort_keys=True) for r in rows)))
    print(f"SD wells: {write_split(rows, out)} rows -> {out} (skipped {skipped})", file=sys.stderr)

if __name__ == "__main__":
    main(*sys.argv[1:])
