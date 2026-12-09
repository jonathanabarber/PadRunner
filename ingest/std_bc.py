"""BC Energy Regulator well surface holes -> data/standard/BC_wells/   (free map service, updated daily; BCER Open Data Licence)
Source: https://geoweb-ags.bc-er.ca/arcgis/rest/services/PASR/PASR_WELL_SURFACE_STATE_PT/MapServer/0   (~35k wells)
Download: python ingest/arcgis_dump.py <that url> bc_raw/wells.json 2000
Fields: WELL_AUTHORITY_NUMBER (WA, the id everyone in BC uses), OPERATOR_ABBREVIATION, WELL_SURFACE_LOCATION (NTS 'D- 080-H/092-G-03'
or DLS '04-27-079-15'), WELL_AREA_NAME, WELL_NAME, WELL_ACTIVITY (ABAN, ABNZ, ACT, CANC, CASE, COMP, DRIL, DSUS, GAST, PRES, PSPD,
SUSP, WAG = well authorization granted), BORE_FLUID_TYPE (GAS, OIL, MGAS, MOIL, MOG, WATR, AGAS, SOLV, UND), OPERATION_TYPE (PROD,
INJ, DISP, OBS, SRC, STOR, CYCL, UND), STATUS_EFFECTIVE_DATE, WELL_AUTHORIZATION_GRANT_DATE.
Code meanings: https://www.bc-er.ca/files/gis/WELLCODE_METADATA.pdf"""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(__file__))
from std import write_split, kind_of, recent
from tier2_common import clean, ms_day, write_meta
from ca_common import area, fill_area_names

def well_type(fluid, op):
    if op == "INJ" or op == "CYCL": return "injection"
    if op == "DISP": return "swd"
    if op == "SRC": return "water_supply"
    if op == "STOR": return "storage"
    if op == "OBS": return "service"
    return {"GAS": "gas", "MGAS": "gas", "AGAS": "gas", "OIL": "oil", "MOIL": "oil", "MOG": "oil_gas", "WATR": "water_supply"}.get(fluid, "unknown")

def status(act, fluid, op, sdate, grant):
    if act == "CANC": return None
    if act == "ABAN": return "dry" if fluid == "UND" and op == "UND" else "plugged"
    if act == "ACT": return "active"
    if act in ("SUSP", "ABNZ", "GAST"): return "inactive"
    if act in ("CASE", "COMP"): return "drilling" if recent(sdate, years=1) else "inactive"
    if act in ("DRIL", "DSUS", "PRES", "PSPD"): return "drilling"
    if act == "WAG": return "permit" if recent(grant, years=2) else None      # authorizations expire after 2 years unless drilled
    return "unknown"

def convert(feats):
    best, skipped = {}, {"cancelled / expired authorization": 0, "no location": 0, "duplicate WA": 0}
    for f in feats:
        a = f["a"]
        act, fluid, op = (clean(a.get(k)).upper() for k in ("WELL_ACTIVITY", "BORE_FLUID_TYPE", "OPERATION_TYPE"))
        sdate, grant = ms_day(a.get("STATUS_EFFECTIVE_DATE")), ms_day(a.get("WELL_AUTHORIZATION_GRANT_DATE"))
        st = status(act, fluid, op, sdate, grant)
        if st is None: skipped["cancelled / expired authorization"] += 1; continue
        try: la, lo = float(f["y"]), float(f["x"])
        except (TypeError, ValueError, KeyError): skipped["no location"] += 1; continue
        if not (48.2 < la < 60.1 and -139.1 < lo < -114.0): skipped["no location"] += 1; continue
        wa = clean(a.get("WELL_AUTHORITY_NUMBER"))
        if not wa: skipped["no location"] += 1; continue
        wa = wa.zfill(5) if wa.isdigit() else wa
        t = well_type(fluid, op)
        loc = clean(a.get("WELL_SURFACE_LOCATION"))
        code, aname = area(loc, la, lo, default_mer=6)
        full = clean(a.get("WELL_NAME"))
        name = clean(full.replace(clean(loc), "")) if loc else full
        name = re.sub(r"\s+", " ", name).strip(" ,") or full
        kind = kind_of(t, st, False, name)
        if st == "unknown" and kind == "well": kind = "oth"
        row = dict(state="BC", api=wa, name=full, lease=name, well_no="", operator=clean(a.get("OPERATOR_ABBREVIATION")), county_code=code,
            county=aname, field="", lat=round(la, 6), lon=round(lo, 6), type=t, status=st,
            kind=kind, permit_no=loc, permit_date=grant, spud_date="", completion_date="",
            plug_date=sdate if st in ("plugged", "dry") else "", td="", horizontal=1 if re.search(r"\b(HZ|HORIZ)\b", full.upper()) else 0, source="BC Energy Regulator",
            recent=1 if st in ("permit", "drilling") else recent(grant))
        if wa in best: skipped["duplicate WA"] += 1; continue
        best[wa] = row
    rows = list(best.values())
    fill_area_names(rows)
    return rows, skipped

def main(path="bc_raw/wells.json", out="data/standard/BC_wells"):
    rows, skipped = convert(json.load(open(path)))
    if len(rows) < 15000: sys.exit(f"BC wells: only {len(rows)} rows - refusing to overwrite")
    write_meta(out, "BC", "BC Energy Regulator", hash_src=json.dumps(sorted(json.dumps(r, sort_keys=True) for r in rows)))
    print(f"BC wells: {write_split(rows, out)} rows -> {out} (skipped {skipped})", file=sys.stderr)

if __name__ == "__main__":
    main(*sys.argv[1:])
