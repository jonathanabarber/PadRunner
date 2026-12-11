"""PadRunner standard well table: every state's converter writes these columns
(data/standard/<STATE>_<source>.csv); build_app.py turns them into the files the app loads.

state            TX, ND, OK, CA, MT, NM, LA, PA, WV, OH, KS, UT, AK, IL, NY, MI, KY, ...
api              SS-CCC-UUUUU  (state code, county code, unique number)
name             display name as the state shows it (lease + well no)
lease, well_no   lease/unit name and well number (well_no may be empty when the state gives one combined name)
operator, county_code, county, field
lat, lon         surface location, WGS84/NAD83 decimal degrees
bh_lat, bh_lon   bottom hole (horizontal/directional), blank if none
type             oil | gas | oil_gas | injection | swd | water_supply | cathodic | storage | service | test | other | unknown
status           permit | drilling | active | shut_in | inactive | temp_abandoned | plugged | dry | confidential | unknown
kind             app map category: well | swd | ws | oth | plug | orphan
permit_no, permit_date, spud_date, completion_date, plug_date   (dates YYYY-MM-DD or YYYY-MM)
td               total depth, feet
horizontal       1/0
source           which state file it came from
recent           1 = new well (permit / drilling / spud in the last 3 years)
"""
import csv, os, datetime as dt

COLUMNS = ["state", "api", "name", "lease", "well_no", "operator", "county_code", "county", "field", "lat", "lon",
           "bh_lat", "bh_lon", "type", "status", "kind", "permit_no", "permit_date", "spud_date", "completion_date",
           "plug_date", "td", "horizontal", "source", "recent"]
STATE_CODE = {"TX": "42", "ND": "33", "OK": "35", "CA": "04", "MT": "25", "NM": "30", "LA": "17", "PA": "37", "WV": "47", "OH": "34", "KS": "15", "UT": "43", "AK": "50", "IL": "12", "NY": "31", "MI": "21", "KY": "16", "FL": "09", "SD": "40", "CO": "05", "WY": "49"}
TYPES = ["oil", "gas", "oil_gas", "injection", "swd", "water_supply", "cathodic", "storage", "service", "test", "other", "unknown"]
STATUSES = ["permit", "drilling", "active", "shut_in", "inactive", "temp_abandoned", "plugged", "dry", "confidential", "unknown"]

def kind_of(type_, status, orphan=False, name=""):
    if orphan: return "orphan"
    if status in ("plugged", "dry"): return "plug"
    if type_ in ("swd", "injection") or " SWD" in f" {name.upper()} " or "DISPOSAL" in name.upper(): return "swd"
    if type_ == "water_supply": return "ws"
    if type_ in ("cathodic", "storage", "service"): return "oth"
    return "well"

def iso(d):
    """YYYYMMDD / YYYY-MM-DD / YYYYMM -> YYYY-MM-DD or YYYY-MM; '' if not a real date."""
    s = str(d or "").strip().replace("-", "")
    if len(s) >= 6 and s[:6].isdigit() and "1880" < s[:4] < "2100" and s[4:6] != "00":
        return f"{s[:4]}-{s[4:6]}" + (f"-{s[6:8]}" if len(s) >= 8 and s[6:8].isdigit() and s[6:8] != "00" else "")
    return ""

def recent(*dates, years=3):
    cut = (dt.date.today() - dt.timedelta(days=365 * years)).isoformat()
    return 1 if any(d and d >= cut[:len(d)] for d in dates) else 0

def write(rows, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    rows = sorted(rows, key=lambda r: r["api"])
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, COLUMNS, extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({k: ("" if r.get(k) is None else " ".join(r[k].split()) if isinstance(r.get(k), str) else r.get(k)) for k in COLUMNS})
    return len(rows)

def read(path):
    with open(path, newline="") as f:
        yield from csv.DictReader(f)

def write_split(rows, folder):
    """Big states: one CSV per county (data/standard/<STATE>_<source>/<county>.csv) - stays under GitHub's
    file size limit and keeps nightly changes small."""
    import shutil, collections
    shutil.rmtree(folder, ignore_errors=True); os.makedirs(folder)
    by = collections.defaultdict(list)
    for r in rows: by[r["county_code"]].append(r)
    for cc, lst in by.items(): write(lst, os.path.join(folder, f"{cc}.csv"))
    return len(rows)
