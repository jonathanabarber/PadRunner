"""New York DEC Division of Mineral Resources wells (data.ny.gov, updated nightly Mon-Fri) -> data/standard/NY_wells/
Download: https://data.ny.gov/api/views/szye-wmt3/rows.csv?accessType=DOWNLOAD   ("Oil, Gas, & Other Regulated Wells: Beginning 1860")
Columns: API Well Number (31CCCUUUUUSSCC), Well Name, Company Name, Well Type (OD, GD, IW, ST, DH ...), 'Well Status ' (AC, PA,
IN, UN, EX ...), Permit Issued Date, Date Spudded, Date Well Completed, Date Well Plugged (MM/DD/YYYY), Slant, County,
Producing Field, Surface/Bottom Hole Latitude/Longitude, True Vertical / Measured / Drilled Depth."""
import csv, os, re, sys, datetime as dt
sys.path.insert(0, os.path.dirname(__file__))
from std import write_split, kind_of, recent
from tier2_common import clean, mdy, depth, api10, split_name, write_meta

TYPE = {"OD": "oil", "OW": "oil", "OE": "oil", "GD": "gas", "GW": "gas", "GE": "service", "IW": "injection", "DS": "swd",
        "ST": "storage", "LP": "storage", "BR": "service", "SG": "test", "MS": "test", "MM": "test", "MB": "test", "TH": "service",
        "DH": "other", "DW": "other", "NL": "unknown"}
STATUS = {"AC": "active", "PA": "plugged", "VP": "plugged", "IN": "inactive", "SI": "shut_in", "TA": "temp_abandoned",
          "PM": "permit", "PI": "permit", "DG": "drilling", "DC": "drilling", "DD": "drilling", "PB": "inactive",
          "UL": "unknown", "UM": "unknown", "UN": "unknown", "NR": "unknown", "RW": "active", "TR": "inactive", "RE": "unknown",
          "CO": "drilling"}
DROP = {"EX", "CA", "AR"}            # expired / cancelled permits, applications

def convert(lines):
    best, skipped = {}, {"expired / cancelled": 0, "bad api": 0, "no GPS": 0, "sidetrack / older record": 0}
    for r in csv.DictReader(lines):
        r = {k.strip(): (v or "").strip() for k, v in r.items() if k}
        st_raw = r.get("Well Status", "").upper()
        if st_raw in DROP: skipped["expired / cancelled"] += 1; continue
        api = api10(r.get("API Well Number"), "31")
        if not api: skipped["bad api"] += 1; continue
        try: la, lo = float(r["Surface Latitude"]), float(r["Surface Longitude"])
        except (KeyError, ValueError): skipped["no GPS"] += 1; continue
        if lo > 0: lo = -lo
        if not (40.4 < la < 45.1 and -79.9 < lo < -71.8): skipped["no GPS"] += 1; continue
        ty = r.get("Well Type", "").upper()
        t = TYPE.get(ty, "unknown")
        st = STATUS.get(st_raw, "unknown")
        if st == "plugged" and t == "other": st = "dry"
        permit, spud, comp, plug = mdy(r.get("Permit Issued Date")), mdy(r.get("Date Spudded")), mdy(r.get("Date Well Completed")), mdy(r.get("Date Well Plugged"))
        if st == "permit" and spud: st = "drilling" if recent(spud) else "inactive"
        if st == "permit" and not recent(permit, years=2): skipped["expired / cancelled"] += 1; continue
        name = clean(r.get("Well Name"))
        lease, wn = split_name(name)
        kind = kind_of(t, st, False, name)
        if st == "unknown" and kind == "well": kind = "oth"
        try: bla, blo = float(r.get("Bottom Hole Latitude") or 0), float(r.get("Bottom Hole Longitude") or 0)
        except ValueError: bla = blo = 0
        if blo > 0: blo = -blo
        bh = 40.4 < bla < 45.1 and -79.9 < blo < -71.8 and (round(bla, 5), round(blo, 5)) != (round(la, 5), round(lo, 5))
        row = dict(state="NY", api=api, name=name, lease=lease, well_no=wn, operator=clean(r.get("Company Name")),
            county_code=api[3:6], county=clean(r.get("County")).title(), field=clean(r.get("Producing Field")).title(),
            lat=round(la, 6), lon=round(lo, 6), bh_lat=round(bla, 6) if bh else "", bh_lon=round(blo, 6) if bh else "",
            type=t, status=st, kind=kind, permit_date=permit, spud_date=spud, completion_date=comp,
            plug_date=plug if st in ("plugged", "dry") else "",
            td=depth(r.get("Measured Depth, ft"), r.get("Drilled Depth, ft"), r.get("True Vertical Depth, ft")),
            horizontal=1 if r.get("Slant", "").lower().startswith("horiz") else 0, source="New York DEC Division of Mineral Resources",
            recent=1 if st in ("permit", "drilling") else recent(spud, permit))
        digits = re.sub(r"\D", "", r.get("API Well Number", ""))
        main = digits[10:12] in ("", "00")
        if api in best:
            skipped["sidetrack / older record"] += 1
            if best[api][0] and not main: continue
            if best[api][0] == main and (best[api][1]["permit_date"] or "") >= (permit or ""): continue
        best[api] = (main, row)
    return [r for _, r in best.values()], skipped

def main(path="ny_raw/wells.csv", out="data/standard/NY_wells"):
    with open(path, encoding="utf-8-sig", errors="replace", newline="") as f:
        rows, skipped = convert(f)
    if len(rows) < 5000: sys.exit(f"NY wells: only {len(rows)} rows - refusing to overwrite")
    write_meta(out, "NY", "NY DEC", updated=dt.datetime.fromtimestamp(os.path.getmtime(path), dt.timezone.utc).isoformat(timespec="minutes"))
    print(f"NY wells: {write_split(rows, out)} rows -> {out} (skipped {skipped})", file=sys.stderr)

if __name__ == "__main__":
    main(*sys.argv[1:])
