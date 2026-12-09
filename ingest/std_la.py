"""Louisiana DENR Office of Conservation wells (SONRIS, free map service, rebuilt daily) -> data/standard/LA_wells/ (per parish)
Source: https://sonris-gis.dnr.la.gov/arcgis/rest/services/DNRSvc/OC/MapServer/0  ("Oil/Gas Wells", ~247k records)
Download: python ingest/arcgis_dump.py <that url> la_raw/wells.json 1000
Fields used: API_NUM (14 digits 17PPPUUUUU....), WELL_SERIAL_NUM (Louisiana's own well number -> permit_no, shown on the card),
WELL_NAME + WELL_NUM, ORG_OPER_NAME, PARISH_NAME, FIELD_NAME, LEGEND_DESC ("<STATUS>  <PRODUCT>", e.g. "ACTIVE - PRODUCING  OIL"),
ORPHANED_FLAG, PERMIT_DATE / SPUD_DATE / ORIGINAL_COMPLETION_DATE / WELL_STATUS_DATE (epoch ms, local midnight),
MEASURED_DEPTH / TRUE_VERTICAL_DEPTH, SURFACE_LAT_DEC_DEG / SURFACE_LONG_DEC_DEG (NAD83), GIS_UPD_DATE (daily rebuild time).
Several records can share a 10-digit API (sidetracks, re-permits, dual completions): the one with the latest status date wins."""
import json, os, re, sys, datetime as dt
from collections import Counter
sys.path.insert(0, os.path.dirname(__file__))
from std import write_split, kind_of, recent

# LEGEND_DESC status part -> standard status. Checked in order, first prefix that matches wins.
STATUS = [("ACTIVE - PRODUCING", "active"), ("ACTIVE PRODUCING", "active"), ("ACTIVE- INJECTION", "active"), ("ACTIVE-INJECTION", "active"),
          ("SHUT-IN PRODUCTIVE -FUTURE UTILITY", "shut_in"), ("SHUT-IN DRY HOLE -FUTURE UTILITY", "shut_in"),
          ("SHUT-IN PRODUCTIVE -NO FUTURE UTILITY", "inactive"), ("SHUT-IN", "shut_in"),
          ("PLUGGED AND ABANDONED", "plugged"), ("P&A PER INSPECTION", "plugged"), ("DRY AND PLUGGED", "dry"),
          ("PLUGGED BACK", "inactive"), ("INACTIVE WELL, NO RESP", "inactive"),
          ("TEMPORARILY ABANDONED", "temp_abandoned"), ("PA-35 TEMPORARY INACTIVE", "inactive"),
          ("ACT 404 ORPHAN", "inactive"), ("PERMITTED", "permit"), ("APPROVAL TO CONSTRUCT", "permit"),
          ("RVRTD", "active"), ("WATER", "active"), ("UNABLE TO LOCATE", "unknown")]
DROP = ("PERMIT EXPIRED", "VIRTUAL/BAD DATA")
INJ = [("SALT WATER", "swd"), ("SWD", "swd"), ("STORAGE", "storage"), ("STO ", "storage"), ("ER --", "injection"),
       ("ENHANCED", "injection"), ("CYCLIC", "oil")]
ORPHAN = ("ACT 404 ORPHAN", "INACTIVE WELL, NO RESP")
# non-oilfield injection (aquifer remediation, solution mining, industrial waste, monitors) -> "service" = Other on the map

def day(ms):
    if not isinstance(ms, (int, float)): return ""
    d = (dt.datetime(1970, 1, 1) + dt.timedelta(milliseconds=ms, hours=12)).date()
    return d.isoformat() if 1900 < d.year and d <= dt.date.today() + dt.timedelta(days=31) else ""

def depth(*vals):
    for v in vals:
        if isinstance(v, (int, float)) and 0 < v < 40000: return str(int(v))
    return ""

def clean(v): return " ".join(str(v).split()) if v is not None else ""

def classify(desc):
    """'ACTIVE - PRODUCING  OIL' -> (status, type, orphan)"""
    d = desc.upper()
    st = next((s for p, s in STATUS if d.startswith(p)), "unknown")
    if "INJECTION" in d.split("  ")[0] or d.startswith("ACTIVE- INJECTION") or "INJCT" in d:
        t = next((v for k, v in INJ if k in d), "service")
    elif d.startswith(("RVRTD", "WATER")) or "FRESH WATER" in d: t = "water_supply"
    elif d.endswith(" OIL"): t = "oil"
    elif d.endswith((" GAS", "CONDENSATE)", " DRY GAS")) or "GAS &" in d: t = "gas"
    elif "DRY HOLE" in d: t = "other"
    else: t = "unknown"
    if d.startswith("ACT 404 ORPHAN WELL-INJECTION AND MINING"): t = "service"
    return st, t, d.startswith(ORPHAN)

def convert(feats):
    best, skipped = {}, {"expired permit / bad record": 0, "no API number": 0, "other-state API": 0, "no GPS": 0}
    for f in feats:
        a = f["a"]
        desc = clean(a.get("LEGEND_DESC")).upper()
        if desc.startswith(DROP): skipped["expired permit / bad record"] += 1; continue
        api = re.sub(r"\D", "", clean(a.get("API_NUM")))
        if len(api) < 10 or not api.strip("0"): skipped["no API number"] += 1; continue     # pre-API wells: 00000000000000
        if not api.startswith("17"): skipped["other-state API"] += 1; continue
        la, lo = a.get("SURFACE_LAT_DEC_DEG"), a.get("SURFACE_LONG_DEC_DEG")
        if not isinstance(la, (int, float)) or not la: la, lo = f.get("y"), f.get("x")
        try: la, lo = float(la), float(lo)
        except (TypeError, ValueError): skipped["no GPS"] += 1; continue
        if lo > 0: lo = -lo
        if not (28.5 < la < 33.1 and -94.1 < lo < -88.7): skipped["no GPS"] += 1; continue   # incl. state waters
        st, t, orphan_status = classify(desc)
        spud, comp, permit = day(a.get("SPUD_DATE")), day(a.get("ORIGINAL_COMPLETION_DATE")), day(a.get("PERMIT_DATE"))
        if st == "permit" and spud: st = "drilling" if recent(spud) else "inactive"
        orphan = (orphan_status or clean(a.get("ORPHANED_FLAG")).upper() == "Y") and st not in ("plugged", "dry")
        lease, wn = clean(a.get("WELL_NAME")), clean(a.get("WELL_NUM"))
        name = f"{lease} {wn}".strip()
        kind = kind_of(t, st, orphan, name)
        if st == "unknown" and kind == "well": kind = "oth"
        key = api[:10]
        sdate = a.get("WELL_STATUS_DATE") or 0
        if key in best and best[key][0] >= sdate: continue
        best[key] = (sdate, dict(state="LA", api=f"{api[:2]}-{api[2:5]}-{api[5:10]}", name=name, lease=lease, well_no=wn,
            operator=clean(a.get("ORG_OPER_NAME")), county_code=api[2:5], county=clean(a.get("PARISH_NAME")).title(),
            field=clean(a.get("FIELD_NAME")), lat=round(la, 6), lon=round(lo, 6), type=t, status=st, kind=kind,
            permit_no=clean(a.get("WELL_SERIAL_NUM")), permit_date=permit, spud_date=spud, completion_date=comp,
            plug_date=day(a.get("WELL_STATUS_DATE")) if st in ("plugged", "dry") else "",
            td=depth(a.get("MEASURED_DEPTH"), a.get("TRUE_VERTICAL_DEPTH"), a.get("SCOUT_MEASURED_DEPTH")),
            horizontal=1 if re.search(r"\s(HU|HC|H)(\s|$)", f" {lease} ") or re.search(r"\dH$", wn) else 0,
            source="Louisiana DENR Office of Conservation (SONRIS)",
            recent=1 if st in ("permit", "drilling") else recent(spud, permit)))
    skipped["duplicate api (older record)"] = sum(1 for _ in feats) - sum(skipped.values()) - len(best)
    rows = [r for _, r in best.values()]
    names = {}                                   # a few records' parish name disagrees with the API's parish code: use the usual one
    for r in rows: names.setdefault(r["county_code"], Counter())[r["county"]] += 1
    for r in rows: r["county"] = names[r["county_code"]].most_common(1)[0][0]
    return rows, skipped

def updated(feats):
    ms = max((f["a"].get("GIS_UPD_DATE") or 0 for f in feats), default=0)
    if ms: return dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc).isoformat(timespec="minutes")
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes")

def main(path="la_raw/wells.json", out="data/standard/LA_wells"):
    feats = json.load(open(path))
    rows, skipped = convert(feats)
    if len(rows) < 10000:
        sys.exit(f"LA wells: only {len(rows)} rows from {path} - refusing to overwrite")
    json.dump({"state": "LA", "name": "LA SONRIS", "updated": updated(feats)}, open(out + ".meta.json", "w"))
    print(f"LA wells: {write_split(rows, out)} rows -> {out} (skipped {skipped})", file=sys.stderr)

if __name__ == "__main__":
    main(*sys.argv[1:])
