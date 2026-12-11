"""Colorado ECMC (formerly COGCC) wells -> data/standard/CO_wells/   (free download, rebuilt daily by ECMC)
Source: https://ecmc.state.co.us/documents/data/downloads/gis/WELLS_SHP.ZIP   (~125k wells, shapefile, UTM 13 NAD83)
Read:   python ingest/std_co.py co_raw/WELLS_SHP.ZIP [last-modified]   (pyogrio)
Fields: API_Label (05-123-24638), API_County, Operator, Well_Num, Well_Name, Spud_Date, Max_MD, Field_Name, Facil_Stat (PR producing,
SI shut in, TA temp. abandoned, PA plugged, IJ injecting, AC active, AP approved permit, DG drilling, WO waiting on completion,
SO suspended ops, AL abandoned location = never built, EP expired permit), Well_Class (OW oil, GW gas, CBM, DA dry & abandoned,
LO location only, ERI injection, DSP disposal, STO storage, OBW observation, STR strat test ...), Stat_Date, Latitude, Longitude."""
import os, re, sys, json, glob, zipfile, tempfile
sys.path.insert(0, os.path.dirname(__file__))
from std import write_split, kind_of, recent, iso
from tier2_common import clean, write_meta
from ca_common import http_date

COUNTY = {"001": "Adams", "003": "Alamosa", "005": "Arapahoe", "007": "Archuleta", "009": "Baca", "011": "Bent", "013": "Boulder",
    "014": "Broomfield", "015": "Chaffee", "017": "Cheyenne", "019": "Clear Creek", "021": "Conejos", "023": "Costilla", "025": "Crowley",
    "027": "Custer", "029": "Delta", "031": "Denver", "033": "Dolores", "035": "Douglas", "037": "Eagle", "039": "Elbert", "041": "El Paso",
    "043": "Fremont", "045": "Garfield", "047": "Gilpin", "049": "Grand", "051": "Gunnison", "053": "Hinsdale", "055": "Huerfano",
    "057": "Jackson", "059": "Jefferson", "061": "Kiowa", "063": "Kit Carson", "065": "Lake", "067": "La Plata", "069": "Larimer",
    "071": "Las Animas", "073": "Lincoln", "075": "Logan", "077": "Mesa", "079": "Mineral", "081": "Moffat", "083": "Montezuma",
    "085": "Montrose", "087": "Morgan", "089": "Otero", "091": "Ouray", "093": "Park", "095": "Phillips", "097": "Pitkin", "099": "Prowers",
    "101": "Pueblo", "103": "Rio Blanco", "105": "Rio Grande", "107": "Routt", "109": "Saguache", "111": "San Juan", "113": "San Miguel",
    "115": "Sedgwick", "117": "Summit", "119": "Teller", "121": "Washington", "123": "Weld", "125": "Yuma"}
TYPE = {"OW": "oil", "GW": "gas", "CBM": "gas", "DM": "gas", "ERI": "injection", "DSP": "swd", "STO": "storage", "OBW": "service",
        "STR": "test", "CO2": "other", "HE": "other", "GEO": "other", "DA": "other"}

def classify(stat, cls, sdate):
    """-> (type, status) or None to drop."""
    t = TYPE.get(cls, "unknown")
    if stat in ("AL", "XX"): return None                          # abandoned location: permitted, never built
    if stat == "EP": return (t, "permit") if recent(sdate, years=1) else None
    if stat == "AP": return (t, "permit") if recent(sdate, years=2) else None
    if stat == "PA" or stat == "AB": return t, ("dry" if cls == "DA" else "plugged")
    if cls == "DA": return t, "dry"
    st = {"PR": "active", "AC": "active", "IJ": "active", "CM": "active", "SI": "shut_in", "TA": "temp_abandoned", "SO": "inactive",
          "DG": "drilling", "WO": "drilling", "DM": "active", "CL": "inactive"}.get(stat, "unknown")
    if st == "drilling" and not recent(sdate, years=1): st = "inactive"
    return t, st

def convert(recs):
    best, skipped = {}, {"never built / expired": 0, "no API": 0, "no location": 0, "duplicate api": 0}
    for a in recs:
        stat, cls = clean(a.get("Facil_Stat")).upper(), clean(a.get("Well_Class")).upper()
        sdate, spud = iso(a.get("Stat_Date")), iso(a.get("Spud_Date"))
        c = classify(stat, cls, sdate)
        if not c: skipped["never built / expired"] += 1; continue
        t, st = c
        m = re.fullmatch(r"05-(\d{3})-(\d{5})", clean(a.get("API_Label")))
        if not m: skipped["no API"] += 1; continue
        api = f"05-{m[1]}-{m[2]}"
        try: la, lo = float(a.get("Latitude")), float(a.get("Longitude"))
        except (TypeError, ValueError): skipped["no location"] += 1; continue
        if not (36.9 < la < 41.1 and -109.1 < lo < -102.0): skipped["no location"] += 1; continue
        lease, num = clean(a.get("Well_Name")), clean(a.get("Well_Num"))
        name = clean(f"{lease} {num}")
        field = clean(a.get("Field_Name")).title()
        kind = kind_of(t, st, False, name)
        if st == "unknown" and kind == "well": kind = "oth"
        md = a.get("Max_MD")
        row = dict(state="CO", api=api, name=name, lease=lease, well_no=num, operator=clean(a.get("Operator")), county_code=m[1],
            county=COUNTY.get(m[1], m[1]), field="" if field.startswith("Wildcat") else field, lat=round(la, 6), lon=round(lo, 6),
            type=t, status=st, kind=kind, permit_no="", permit_date=sdate if st == "permit" else "", spud_date=spud, completion_date="",
            plug_date=sdate if st in ("plugged", "dry") else "", td=str(int(md)) if isinstance(md, (int, float)) and 0 < md < 40000 else "",
            horizontal=1 if re.search(r"\d+H[NZC]?$|-H$|\bHZ\b", num.upper()) else 0, source="Colorado ECMC",
            recent=1 if st in ("permit", "drilling") else recent(spud))
        if api in best:
            skipped["duplicate api"] += 1
            if (best[api]["spud_date"] or "") >= (spud or ""): continue
        best[api] = row
    return list(best.values()), skipped

def read_zip(path):
    import pyogrio
    tmp = tempfile.mkdtemp(); zipfile.ZipFile(path).extractall(tmp)
    shp = sorted(glob.glob(os.path.join(tmp, "**", "*.shp"), recursive=True))[0]
    meta, _, _, data = pyogrio.raw.read(shp, read_geometry=False)
    cols = list(meta["fields"])
    for vals in zip(*data):
        a = {c: (v.item() if hasattr(v, "item") else v) for c, v in zip(cols, vals)}
        for k in ("Spud_Date", "Stat_Date"):
            v = a.get(k); a[k] = str(v)[:10] if v is not None and str(v)[:4].isdigit() else ""
        yield a

def main(path="co_raw/WELLS_SHP.ZIP", updated=None, out="data/standard/CO_wells"):
    rows, skipped = convert(read_zip(path))
    if len(rows) < 60000: sys.exit(f"CO wells: only {len(rows)} rows - refusing to overwrite")
    updated = http_date(updated)
    write_meta(out, "CO", "Colorado ECMC", updated=updated, hash_src=None if updated else json.dumps(sorted(r["api"] + r["status"] for r in rows)))
    print(f"CO wells: {write_split(rows, out)} rows -> {out} (skipped {skipped})", file=sys.stderr)

if __name__ == "__main__":
    main(*sys.argv[1:])
