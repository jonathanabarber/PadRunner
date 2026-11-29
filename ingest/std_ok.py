"""Oklahoma Corporation Commission RBDMS wells (free, nightly CSV) -> data/standard/OK_wells.csv
Download: https://www.oklahoma.gov/content/dam/ok/en/occ/documents/og/ogdatafiles/rbdms-wells.csv"""
import csv, gzip, os, sys, json, datetime as dt
sys.path.insert(0, os.path.dirname(__file__))
from std import write_split, kind_of

STATUS = {"AC": "active", "ACRT": "active", "PA": "plugged", "PAFF": "plugged", "PASF": "plugged", "PASUR": "plugged",
          "PASURSF": "plugged", "TA": "temp_abandoned", "ND": "permit", "SP": "drilling", "OR": "inactive",
          "STFD": "inactive", "SIFORDER": "inactive", "SFFO": "inactive", "SFAW": "inactive", "TM": "inactive", "NE": "unknown"}
ORPHANISH = {"OR", "STFD", "SIFORDER", "SFFO", "SFAW"}        # orphan + state-funded plugging (abandoned wells)
DROP = {"EX"}                                                 # expired permits, never drilled
TYPE = {"OIL": "oil", "GAS": "gas", "OG": "oil_gas", "DUC": "oil_gas", "INJ": "injection", "2RIn": "injection", "2RIN": "injection",
        "2R": "injection", "2RSI": "injection", "WIW": "injection", "SWD": "swd", "2DNC": "swd", "2DCm": "swd", "2D": "swd",
        "SW": "swd", "LPSW": "swd", "WSW": "water_supply", "GSW": "storage", "OBS": "other", "SCO": "other", "TM": "other"}

def cname(s):
    out = []
    for w in (s or "").split():
        w = w.capitalize()
        if w.startswith("Mc") and len(w) > 2: w = "Mc" + w[2:].capitalize()
        out.append(w)
    return " ".join(out)

def main(path="ok_raw/rbdms-wells.csv", out="data/standard/OK_wells"):
    op = gzip.open if path.endswith(".gz") else open
    rows, skipped = [], 0
    with op(path, "rt", newline="", encoding="utf-8", errors="replace") as f:
        for r in csv.DictReader(f):
            st_raw = (r.get("WELLSTATUS") or "").strip()
            api = (r.get("API") or "").strip()
            if st_raw in DROP or len(api) < 10 or not api[:10].isdigit(): skipped += 1; continue
            try: la, lo = float(r["SH_LAT"]), float(r["SH_LON"])
            except (KeyError, ValueError): skipped += 1; continue
            if lo > 0: lo = -lo
            if not (33.5 < la < 37.1 and -103.1 < lo < -94.3): skipped += 1; continue
            ty_raw = (r.get("WELLTYPE") or "").strip()
            t = TYPE.get(ty_raw, "unknown")
            st = STATUS.get(st_raw, "unknown")
            if ty_raw == "DRY" and st in ("plugged", "unknown"): st = "dry"
            lease = (r.get("WELL_NAME") or "").strip(); wn = (r.get("WELL_NUM") or "").strip().lstrip("#").strip()
            kind = kind_of(t, st, st_raw in ORPHANISH, lease)
            if st_raw == "NE" and kind == "well": kind = "oth"     # old records with no status: keep under "Other" (off by default)
            if st_raw == "TM" and kind == "well": kind = "oth"
            rows.append(dict(state="OK", api=f"{api[:2]}-{api[2:5]}-{api[5:10]}", name=f"{lease}{' #' + wn if wn else ''}", lease=lease,
                well_no=wn, operator=(r.get("OPERATOR") or "").strip(), county_code=api[2:5], county=cname(r.get("COUNTY")),
                field="", lat=round(la, 6), lon=round(lo, 6), type=t, status=st, kind=kind,
                horizontal=1 if wn.upper().endswith(("H", "HX", "HM", "HMC", "HW")) or "H" in wn.upper().split("-")[-1] else 0,
                source="Oklahoma Corporation Commission (RBDMS)", recent=1 if st in ("permit", "drilling") else 0))
    t = dt.datetime.fromtimestamp(os.path.getmtime(path), dt.timezone.utc)      # curl -R keeps the server's file time
    json.dump({"state": "OK", "name": "OK Corp. Comm.", "updated": t.isoformat(timespec="minutes")}, open(out + ".meta.json", "w"))
    print(f"OK wells: {write_split(rows, out)} rows -> {out} ({skipped} skipped: expired permits / no GPS)", file=sys.stderr)

if __name__ == "__main__":
    main(*sys.argv[1:])
