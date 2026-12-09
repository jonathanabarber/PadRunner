"""Kansas wells (Kansas Geological Survey master list, from KCC/KDOR records; free, rebuilt ~monthly) -> data/standard/KS_wells/
Download: https://www.kgs.ku.edu/PRS/Ora_Archive/ks_wells.zip  (ks_wells.txt, comma-delimited, ~520k rows)
Format:   https://www.kgs.ku.edu/PRS/file_format.html
Fields used: API_NUMBER (15-CCC-UUUUU), LEASE, WELL, LEASE_WELL_NAME, FIELD, LATITUDE/LONGITUDE (NAD27 -> converted to NAD83),
CURR_OPERATOR / ORIG_OPERATOR, DEPTH, PERMIT / SPUD / COMPLETION / PLUGGING / MODIFIED ('DD-MON-YYYY'), STATUS (type +
'-P&A', e.g. OIL, OIL-P&A, D&A, SWD, EOR, OTHER(STRAT)), STATUS2 (KCC detail: Producing, Inactive Well, ON LIST ...).
Records without an API number are skipped (the app is keyed on API). Several KIDs can share an API: newest MODIFIED wins."""
import csv, io, os, re, sys, zipfile, json, datetime as dt
sys.path.insert(0, os.path.dirname(__file__))
from std import write_split, kind_of, recent

COUNTY = dict(zip([f"{n:03d}" for n in range(1, 210, 2)], (
    "Allen Anderson Atchison Barber Barton Bourbon Brown Butler Chase Chautauqua Cherokee Cheyenne Clark Clay Cloud Coffey "
    "Comanche Cowley Crawford Decatur Dickinson Doniphan Douglas Edwards Elk Ellis Ellsworth Finney Ford Franklin Geary Gove "
    "Graham Grant Gray Greeley Greenwood Hamilton Harper Harvey Haskell Hodgeman Jackson Jefferson Jewell Johnson Kearny Kingman "
    "Kiowa Labette Lane Leavenworth Lincoln Linn Logan Lyon McPherson Marion Marshall Meade Miami Mitchell Montgomery Morris "
    "Morton Nemaha Neosho Ness Norton Osage Osborne Ottawa Pawnee Phillips Pottawatomie Pratt Rawlins Reno Republic Rice Riley "
    "Rooks Rush Russell Saline Scott Sedgwick Seward Shawnee Sheridan Sherman Smith Stafford Stanton Stevens Sumner Thomas "
    "Trego Wabaunsee Wallace Washington Wichita Wilson Woodson Wyandotte").split()))
BASE = {"OIL": "oil", "GAS": "gas", "O&G": "oil_gas", "CBM": "gas", "EOR": "injection", "INJ": "injection", "SWD": "swd",
        "D&A": "other", "LOC": "unknown", "INTENT": "unknown"}
OTHER = {"STRAT": "test", "COREHOLE": "test", "OBS": "test", "MONITOR": "test", "CATH": "cathodic", "WATER": "water_supply",
         "GAS-INJ": "injection", "OIL&GAS-INJ": "injection", "INJ OR EOR": "injection", "GAS-STG": "storage", "LH": "other"}
DROP2 = {"expired intent to drill (c-1)", "cancelled api number", "uic application dismissed", "uic application withdrawn",
         "uic application denied"}
MON = {m: i for i, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split(), 1)}

def dmy(s):
    m = re.match(r"\s*(\d{1,2})-([A-Z]{3})-(\d{4})", str(s or "").upper())
    if not m or m[2] not in MON: return ""
    y, mo, d = int(m[3]), MON[m[2]], int(m[1])
    v = f"{y:04d}-{mo:02d}-{d:02d}"
    return v if 1880 < y and v <= (dt.date.today() + dt.timedelta(days=31)).isoformat() else ""

def nad27_to_83():
    """lon/lat NAD27 -> NAD83 with pyproj (NADCON grids when PROJ_NETWORK is on). Without pyproj: unchanged (~30 m off)."""
    try:
        from pyproj import Transformer
        t = Transformer.from_crs("EPSG:4267", "EPSG:4269", always_xy=True)
        return lambda lo, la: t.transform(lo, la)
    except Exception:
        print("WARNING: pyproj not available - Kansas coordinates left in NAD27 (~30 m off)", file=sys.stderr)
        return lambda lo, la: (lo, la)

def classify(status, status2):
    """('OIL-P&A', 'Plugged and Abandoned') -> (type, status, orphan)"""
    s, s2 = status.upper().strip(), status2.lower().strip()
    pa = "-P&A" in s
    m = re.match(r"OTHER(?:-P&A)?\((.*)\)", s)
    if m:
        sub = m[1].strip().upper()
        t = OTHER.get(sub, "unknown")
        st = "temp_abandoned" if sub == "TA" else "active" if t not in ("unknown", "other") else "unknown"
    else:
        t = BASE.get(s.replace("-P&A", ""), "unknown")
        st = "dry" if s == "D&A" else "permit" if s in ("LOC", "INTENT") else "active"
    if pa: st = "dry" if t == "other" else "plugged"
    orphan = False
    if "plugged" in s2 or "fee fund plugging" in s2 or "re-plugged" in s2: st = "dry" if st == "dry" or t == "other" else "plugged"
    elif s2 == "inactive well" or s2.startswith("approved for plugging") or s2 == "injection authorization terminated": st = "inactive" if st not in ("plugged", "dry") else st
    elif s2 == "on list" or s2 == "federal plugging project": orphan = st not in ("plugged", "dry")
    elif s2 == "spudded": st = "drilling"
    # "Approved Intent to Drill" on a drilled well's record (OIL, GAS...) is history, not a new permit: keep its base status
    return t, st, orphan

def convert(lines, to83):
    best, skipped = {}, {"expired intent / cancelled": 0, "no API number": 0, "no GPS": 0}
    for r in csv.DictReader(lines):
        s2 = (r.get("STATUS2") or "").strip()
        if s2.lower() in DROP2: skipped["expired intent / cancelled"] += 1; continue
        api = re.sub(r"\D", "", r.get("API_NUM_NODASH") or r.get("API_NUMBER") or "")
        if len(api) < 10 or not api.startswith("15"): skipped["no API number"] += 1; continue
        try: la, lo = float(r["LATITUDE"]), float(r["LONGITUDE"])
        except (TypeError, ValueError, KeyError): skipped["no GPS"] += 1; continue
        if not (36.9 < la < 40.1 and -102.1 < lo < -94.5): skipped["no GPS"] += 1; continue
        lo, la = to83(lo, la)
        t, st, orphan = classify(r.get("STATUS") or "", s2)
        permit, spud, comp, plug = dmy(r.get("PERMIT")), dmy(r.get("SPUD")), dmy(r.get("COMPLETION")), dmy(r.get("PLUGGING"))
        if st == "permit":                           # intents (C-1) expire after 6 months
            if spud: st = "drilling" if recent(spud) else "inactive"
            elif not (permit and recent(permit, years=1)): skipped["stale intent, never spudded"] = skipped.get("stale intent, never spudded", 0) + 1; continue
        lease, wn = " ".join((r.get("LEASE") or "").split()), " ".join((r.get("WELL") or "").split())
        name = " ".join((r.get("LEASE_WELL_NAME") or "").split()) or f"{lease} {wn}".strip()
        op = (r.get("CURR_OPERATOR") or "").strip()
        if not op or op.lower() == "unavailable": op = (r.get("ORIG_OPERATOR") or "").strip()
        field = (r.get("FIELD") or "").strip()
        kind = kind_of(t, st, orphan, name)
        if st == "unknown" and kind == "well": kind = "oth"
        cc = api[2:5]
        try: depth = int(float(r.get("DEPTH") or 0))
        except ValueError: depth = 0
        row = dict(state="KS", api=f"15-{cc}-{api[5:10]}", name=name, lease=lease, well_no=wn, operator=op,
            county_code=cc, county=COUNTY.get(cc, cc), field="" if field.upper() in ("UNNAMED", "UNKNOWN", "WILDCAT") else field,
            lat=round(la, 6), lon=round(lo, 6), type=t, status=st, kind=kind, permit_date=permit, spud_date=spud,
            completion_date=comp, plug_date=plug if st in ("plugged", "dry") else "", td=str(depth) if 0 < depth < 40000 else "",
            horizontal=1 if re.search(r"\dH\d?$", wn.upper().replace(" ", "")) else 0, source="Kansas Geological Survey / KCC",
            recent=1 if st in ("permit", "drilling") else recent(spud, permit))
        mod = dmy(r.get("MODIFIED"))
        key = row["api"]
        if key in best:
            skipped["duplicate api (older record)"] = skipped.get("duplicate api (older record)", 0) + 1
            if best[key][0] >= mod: continue
        best[key] = (mod, row)
    rows = [r for _, r in best.values()]
    return rows, skipped

def main(path="ks_raw/ks_wells.zip", out="data/standard/KS_wells"):
    to83 = nad27_to_83()
    with zipfile.ZipFile(path) as z:
        name = max(z.infolist(), key=lambda i: i.file_size).filename
        with z.open(name) as fh:
            rows, skipped = convert(io.TextIOWrapper(fh, encoding="latin-1", newline=""), to83)
    if len(rows) < 100000:
        sys.exit(f"KS wells: only {len(rows)} rows from {path} - refusing to overwrite")
    upd = dt.datetime.fromtimestamp(os.path.getmtime(path), dt.timezone.utc).isoformat(timespec="minutes")
    json.dump({"state": "KS", "name": "KS Geological Survey", "updated": upd}, open(out + ".meta.json", "w"))
    print(f"KS wells: {write_split(rows, out)} rows -> {out} (skipped {skipped})", file=sys.stderr)

if __name__ == "__main__":
    main(*sys.argv[1:])
