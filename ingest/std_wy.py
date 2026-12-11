"""Wyoming wells (WOGCC well header, as republished by the Wyoming State Geological Survey) -> data/standard/WY_wells/
Source: https://portal.wsgs.wyo.gov/ags/rest/services/OilGas/SDE_All_WOGCCWells/FeatureServer/5   (~208k wells)
WOGCC's own site refuses automated downloads, so this uses WSGS's public copy. It is a snapshot "as of the noted date"
(newest spud in it: January 2025); the nightly job picks up a newer copy whenever WSGS republishes one.
Download: python ingest/arcgis_dump.py <that url> wy_raw/wells.json 5000
Fields: CAPINO (49-001-05001), COMPANY, UNIT_LEASE, WN, FIELD_NAME (WC = wildcat), COUNTYTXT, LAT/LON, BLAT/BLON, HORIZ_DIR (N/H/D),
WELL_CLASS (O oil, G gas, GO gas+oil, I injector, D disposal, WS water supply, MW/M monitor, ST strat test, S/GS storage ...),
STATUS (PO/PG producing oil/gas, PR/PS/PH/PL/FL/GL producing by lift type, SI shut in, TA temp. abandoned, PA plugged,
SR subsequent report of abandonment, DH dry hole, AI active injector, WD water disposal, WS water source, MW monitor, AP permit,
DR drilling, SP spudded, DU drilled uncompleted, SO suspended ops, NI notice of intent to abandon, NR no report,
WP permit waiting on approval, EP expired permit, NO permit denied, ND not drilled), STATUSDATE / FIRSTSPUD / FIRSTCOMP (YYYYMMDD), TD (ft)."""
import datetime as dt, json, os, re, sys
sys.path.insert(0, os.path.dirname(__file__))
from std import write_split, kind_of, recent, iso
from tier2_common import clean, write_meta

TYPE = {"O": "oil", "OO": "oil", "G": "gas", "GO": "oil_gas", "CB": "gas", "I": "injection", "IO": "injection", "AI": "injection",
        "D": "swd", "DO": "swd", "WS": "water_supply", "MW": "service", "M": "service", "MO": "service", "ST": "test",
        "S": "storage", "GS": "storage"}
ACTIVE = {"PO", "PG", "PR", "PS", "PH", "PL", "FL", "GL", "AI", "WD", "WS", "MW", "GS"}

def classify(status, cls, sdate):
    t = TYPE.get(cls, "unknown")
    if status in ("EP", "NO", "ND"): return None
    if status in ("PA", "SR"): return t, ("dry" if cls in ("", "NA") and status == "PA" and t == "unknown" else "plugged")
    if status == "DH": return "other", "dry"
    if status in ACTIVE: return t, "active"
    if status == "SI": return t, "shut_in"
    if status == "TA": return t, "temp_abandoned"
    if status in ("NI", "SO", "NR", "DU"): return t, "inactive"
    if status in ("DR", "SP"): return t, ("drilling" if recent(sdate, years=1) else "inactive")
    if status in ("AP", "WP"): return (t, "permit") if recent(sdate, years=2) else None      # WP: application waiting on approval
    return t, "unknown"

def convert(feats):
    best, skipped = {}, {"expired / denied / not drilled": 0, "no API": 0, "no location": 0, "duplicate api": 0}
    today = dt.date.today().isoformat()
    newest = ""
    for f in feats:
        a = f["a"]
        d = lambda k: (lambda v: v if v and v <= today else "")(iso(a.get(k)))
        sdate, spud, comp = d("STATUSDATE"), d("FIRSTSPUD"), d("FIRSTCOMP")
        newest = max(newest, spud, comp)
        c = classify(clean(a.get("STATUS")).upper(), clean(a.get("WELL_CLASS")).upper(), sdate)
        if not c: skipped["expired / denied / not drilled"] += 1; continue
        t, st = c
        m = re.fullmatch(r"49-(\d{3})-(\d{5})", clean(a.get("CAPINO")))
        if not m: skipped["no API"] += 1; continue
        api = f"49-{m[1]}-{m[2]}"
        try: la, lo = float(a.get("LAT")), float(a.get("LON"))
        except (TypeError, ValueError): la = lo = 0
        if not (40.9 < la < 45.1 and -111.1 < lo < -104.0):
            try: la, lo = float(f["y"]), float(f["x"])
            except (TypeError, ValueError): pass
        if not (40.9 < la < 45.1 and -111.1 < lo < -104.0): skipped["no location"] += 1; continue
        try: bla, blo = float(a.get("BLAT") or 0), float(a.get("BLON") or 0)
        except (TypeError, ValueError): bla = blo = 0
        horiz = clean(a.get("HORIZ_DIR")).upper() in ("H", "D")
        has_bh = horiz and 40.9 < bla < 45.1 and -111.1 < blo < -104.0
        lease, num = clean(a.get("UNIT_LEASE")), clean(a.get("WN"))
        name = clean(f"{lease} {num}")
        field = clean(a.get("FIELD_NAME")).title()
        kind = kind_of(t, st, False, name)
        if st == "unknown" and kind == "well": kind = "oth"
        td = a.get("TD")
        row = dict(state="WY", api=api, name=name, lease=lease, well_no=num, operator=clean(a.get("COMPANY")), county_code=m[1],
            county=clean(a.get("COUNTYTXT")).title(), field="" if field in ("Wc", "Wildcat", "") else field, lat=round(la, 6), lon=round(lo, 6),
            bh_lat=round(bla, 6) if has_bh else "", bh_lon=round(blo, 6) if has_bh else "", type=t, status=st, kind=kind,
            permit_no="", permit_date=sdate if st == "permit" else "", spud_date=spud, completion_date=comp,
            plug_date=sdate if st in ("plugged", "dry") else "", td=str(td) if isinstance(td, int) and 0 < td < 40000 else "",
            horizontal=1 if clean(a.get("HORIZ_DIR")).upper() == "H" else 0, source="Wyoming OGCC (via WSGS)",
            recent=1 if st in ("permit", "drilling") else recent(spud, comp))
        if api in best:
            skipped["duplicate api"] += 1
            if (best[api]["spud_date"] or "") >= (spud or ""): continue
        best[api] = row
    rows = list(best.values())
    names = {}
    for r in rows: names.setdefault(r["county_code"], {}).setdefault(r["county"], 0); names[r["county_code"]][r["county"]] += 1
    for r in rows: r["county"] = max(names[r["county_code"]].items(), key=lambda kv: kv[1])[0]
    return rows, skipped, newest

def main(path="wy_raw/wells.json", out="data/standard/WY_wells"):
    rows, skipped, newest = convert(json.load(open(path)))
    if len(rows) < 100000: sys.exit(f"WY wells: only {len(rows)} rows - refusing to overwrite")
    # 'updated' = how current the snapshot is (its newest spud / completion), not when we fetched it
    write_meta(out, "WY", "Wyoming OGCC (via WSGS)", updated=(newest + "T00:00+00:00") if newest else None,
               hash_src=None if newest else json.dumps(sorted(r["api"] + r["status"] for r in rows)))
    print(f"WY wells: {write_split(rows, out)} rows -> {out} (skipped {skipped}, newest date {newest})", file=sys.stderr)

if __name__ == "__main__":
    main(*sys.argv[1:])
