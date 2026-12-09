"""California CalGEM (WellSTAR) all-wells table (free, rebuilt daily ~09:30 UTC) -> data/standard/CA_wells/
Download (zip with one CSV, "Oil and Gas Wells Table, California"):
  https://gis.conservation.ca.gov/portal/sharing/rest/content/items/0d30c4d9ac8f4f84a53a145e7d68eb6b/data
Fallback (same wells, ArcGIS Hub CSV):
  https://gis-cnra.hub.arcgis.com/api/download/v1/items/ef53080fdf894761858dd1728610b9a0/csv?layers=0
Field definitions: https://www.conservation.ca.gov/calgem/maps/Documents/GIS-metadata-ReadMe.pdf
Columns (WellSTAR/Wells layer): API (10 digits, 04CCCUUUUU), LeaseName, WellNumber, WellDesignation, WellStatus, WellType,
OperatorCode, OperatorName, FieldName, AreaName, District, CountyName, Section, Township, Range, BaseMeridian,
Latitude, Longitude (NAD83), GISSource, isConfidential, isDirectionallyDrilled, SpudDate (MM/DD/YYYY).
Headers are matched loosely (case, spaces, underscores ignored) so "Lease Name" and "LeaseName" both work."""
import csv, io, os, re, sys, json, zipfile, datetime as dt
sys.path.insert(0, os.path.dirname(__file__))
from std import write_split, kind_of, recent

csv.field_size_limit(10 ** 7)
# WellStatus (spaces dropped, lower-case). Canceled = permit cancelled before drilling -> not a well, dropped.
STATUS = {"active": "active", "idle": "inactive", "abeyance": "inactive", "new": "permit", "permitted": "permit",
          "plugged": "plugged", "pluggedonly": "plugged", "unknown": "unknown"}
DROP = {"canceled", "cancelled"}
# WellType codes
TYPE = {"OG": "oil_gas", "SC": "oil_gas",                         # cyclic steam wells are producers between steam cycles
        "GAS": "gas", "DG": "gas", "LG": "gas",
        "INJ": "injection", "WF": "injection", "SF": "injection", "PM": "injection", "AI": "injection",
        "WD": "swd", "GD": "swd",
        "WS": "water_supply", "GS": "storage", "GES": "storage",
        "OB": "test", "CH": "test", "STR": "test",
        "DH": "other", "MULTI": "other", "UNK": "unknown"}

def key(s): return re.sub(r"[^a-z0-9]", "", (s or "").lower())

def spud(v):
    """'02/17/1988', '2/7/1988 12:00:00 AM', '1988-02-17', epoch ms -> '1988-02-17'; '' if not a date."""
    s = str(v or "").strip()
    if not s or s.lower() == "null": return ""
    m = re.match(r"(\d{1,2})/(\d{1,2})/(\d{4})", s)
    if m: y, mo, d = int(m[3]), int(m[1]), int(m[2])
    elif (m := re.match(r"(\d{4})-(\d{2})-(\d{2})", s)): y, mo, d = int(m[1]), int(m[2]), int(m[3])
    elif s.isdigit() and len(s) >= 11:
        t = dt.datetime.fromtimestamp(int(s) / 1000, dt.timezone.utc); y, mo, d = t.year, t.month, t.day
    else: return ""
    if not (1880 < y < 2100 and 1 <= mo <= 12 and 1 <= d <= 31): return ""
    return f"{y:04d}-{mo:02d}-{d:02d}"

def open_table(path):
    """Text stream for the wells CSV, from a .zip (largest .csv inside) or a plain .csv."""
    if zipfile.is_zipfile(path):
        z = zipfile.ZipFile(path)
        name = max((i for i in z.infolist() if i.filename.lower().endswith(".csv")), key=lambda i: i.file_size).filename
        return io.TextIOWrapper(z.open(name), encoding="utf-8-sig", errors="replace", newline="")
    return open(path, encoding="utf-8-sig", errors="replace", newline="")

def updated_time(path):
    """CalGEM portal item 'modified' (saved by the workflow as item.json next to the download), else the file time."""
    try:
        ms = json.load(open(os.path.join(os.path.dirname(path), "item.json")))["modified"]
        return dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc)
    except Exception:
        return dt.datetime.fromtimestamp(os.path.getmtime(path), dt.timezone.utc)

def convert(rows_in):
    rows, skipped = [], {"canceled": 0, "bad api": 0, "no GPS": 0}
    for raw in rows_in:
        r = {key(k): (v or "").strip() for k, v in raw.items() if k}
        st_raw = key(r.get("wellstatus"))
        if st_raw in DROP: skipped["canceled"] += 1; continue
        api = re.sub(r"\D", "", r.get("api", ""))
        if len(api) == 8: api = "04" + api
        if len(api) < 10 or not api.startswith("04"): skipped["bad api"] += 1; continue
        try: la, lo = float(r.get("latitude")), float(r.get("longitude"))
        except (TypeError, ValueError): skipped["no GPS"] += 1; continue
        if lo > 0: lo = -lo
        if not (32.4 < la < 42.1 and -125.5 < lo < -114.0): skipped["no GPS"] += 1; continue   # state + offshore state waters
        ty_raw = r.get("welltype", "").upper()
        t = TYPE.get(ty_raw, "unknown")
        st = STATUS.get(st_raw, "unknown")
        if ty_raw == "DH" and st in ("plugged", "unknown"): st = "dry"
        lease = r.get("leasename", ""); wn = r.get("wellnumber", "")
        if lease.lower() == "null": lease = ""
        if wn.lower() == "null": wn = ""
        name = r.get("welldesignation", "")
        if not name or name.lower() == "null" or name == wn: name = f"{lease} {wn}".strip()
        kind = kind_of(t, st, False, name)
        if st == "unknown" and kind == "well": kind = "oth"     # mostly pre-1976 records with no status: "Other" (off by default)
        sp = spud(r.get("spuddate"))
        field = r.get("fieldname", "")
        conf = r.get("isconfidential", "").upper() == "Y"
        rows.append(dict(state="CA", api=f"{api[:2]}-{api[2:5]}-{api[5:10]}", name=name, lease=lease or name, well_no=wn,
            operator=r.get("operatorname", ""), county_code=api[2:5], county=r.get("countyname", "").title(),
            field="" if field.lower() == "null" else field, lat=round(la, 6), lon=round(lo, 6), type=t, status=st, kind=kind,
            spud_date=sp, horizontal=0, source="CalGEM WellSTAR (All Wells)",
            recent=1 if st == "permit" or (conf and st not in ("plugged", "dry")) else recent(sp)))
    return rows, skipped

def main(path="ca_raw/AllWells_table.zip", out="data/standard/CA_wells"):
    with open_table(path) as f:
        rows, skipped = convert(csv.DictReader(f))
    if len(rows) < 1000:
        sys.exit(f"CA wells: only {len(rows)} rows read from {path} - refusing to overwrite (headers changed?)")
    json.dump({"state": "CA", "name": "CA CalGEM", "updated": updated_time(path).isoformat(timespec="minutes")}, open(out + ".meta.json", "w"))
    print(f"CA wells: {write_split(rows, out)} rows -> {out} (skipped {skipped})", file=sys.stderr)

if __name__ == "__main__":
    main(*sys.argv[1:])
