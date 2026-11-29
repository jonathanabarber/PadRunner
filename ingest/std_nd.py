"""North Dakota DMR OGD_Wells shapefile (free, rebuilt nightly) -> data/standard/ND_wells.csv
Download: https://gis.dmr.nd.gov/downloads/oilgas/shapefile/OGD_Wells.zip"""
import os, sys, zipfile, tempfile, glob
sys.path.insert(0, os.path.dirname(__file__))
from shp_points import read_points
from std import write, kind_of, iso, recent

TYPE = {"OG": "oil_gas", "SWD": "swd", "WI": "injection", "GI": "injection", "AI": "injection", "CO2I": "injection",
        "INJP": "injection", "SFI": "injection", "MWUI": "injection", "GASD": "gas", "GASC": "gas", "GASN": "gas", "CBM": "gas",
        "WS": "water_supply", "ST": "test", "GS": "storage", "CO2S": "storage", "DF": "other", "DFP": "other", "AGD": "other"}
STATUS = {"A": "active", "IA": "inactive", "PA": "plugged", "PANF": "plugged", "AB": "plugged", "DRY": "dry", "LOC": "permit",
          "LOCR": "permit", "DRL": "drilling", "TA": "temp_abandoned", "TAO": "temp_abandoned", "TASC": "temp_abandoned",
          "TATD": "temp_abandoned", "Confidential": "confidential"}
DROP = {"PNC", "EXP", "NC", "PNS"}        # permits cancelled / expired / never drilled

def county_name(s):
    out = []
    for w in (s or "").split():
        w = w.capitalize()
        if w.startswith("Mc") and len(w) > 2: w = "Mc" + w[2:].capitalize()
        if w == "Lamoure": w = "LaMoure"
        out.append(w)
    return " ".join(out)

def main(zip_path="nd_raw/OGD_Wells.zip", out="data/standard/ND_wells.csv"):
    with tempfile.TemporaryDirectory() as td:
        with zipfile.ZipFile(zip_path) as z: z.extractall(td)
        shp = glob.glob(td + "/**/OGD_Wells.shp", recursive=True)[0]
        info = [i for i in zipfile.ZipFile(zip_path).infolist() if i.filename.endswith("OGD_Wells.dbf")][0]
        names, pts = read_points(shp)
    rows, skipped = [], 0
    for x, y, r in pts:
        st_raw = (r.get("status") or "").strip()
        if st_raw in DROP: skipped += 1; continue
        api14 = (r.get("api") or "").strip()
        if len(api14) < 10 or not api14[:10].isdigit(): skipped += 1; continue
        try: la, lo = float(r.get("latitude") or y), float(r.get("longitude") or x)
        except ValueError: skipped += 1; continue
        if not (45.5 < la < 49.1 and -104.2 < lo < -96.4): skipped += 1; continue
        t = TYPE.get((r.get("well_type") or "").strip(), "unknown")
        st = STATUS.get(st_raw, "unknown")
        name = (r.get("well_name") or "").strip()
        spud = iso(r.get("spud_date"))
        td_ = (r.get("td") or "").strip()
        rows.append(dict(state="ND", api=f"{api14[:2]}-{api14[2:5]}-{api14[5:10]}", name=name, lease=name, well_no="",
            operator=(r.get("operator") or "").strip(), county_code=api14[2:5], county=county_name(r.get("County")),
            field=(r.get("field_name") or "").strip().title(), lat=round(la, 6), lon=round(lo, 6), type=t, status=st,
            kind=kind_of(t, st, False, name), permit_no=(r.get("fileno") or "").strip(), spud_date=spud,
            td=td_ if td_.isdigit() and td_ != "0" else "", horizontal=1 if name.upper().rstrip().endswith("H") else 0,
            source="ND DMR Oil & Gas Division (OGD_Wells)",
            recent=1 if st in ("permit", "drilling", "confidential") else recent(spud)))
    import json, datetime as dt
    from zoneinfo import ZoneInfo
    t = dt.datetime(*info.date_time, tzinfo=ZoneInfo("America/Chicago")).astimezone(dt.timezone.utc)   # ND server time (Central)
    json.dump({"state": "ND", "name": "ND Oil & Gas Div.", "updated": t.isoformat(timespec="minutes")}, open(out[:-4] + ".meta.json", "w"))
    print(f"ND wells: {write(rows, out)} rows -> {out} ({skipped} skipped: cancelled/expired/no GPS)", file=sys.stderr)

if __name__ == "__main__":
    main(*sys.argv[1:])
