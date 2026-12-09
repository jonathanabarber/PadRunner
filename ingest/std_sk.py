"""Saskatchewan Ministry of Energy and Resources wells -> data/standard/SK_wells/   (free map service, extracted daily)
Source: https://gis.saskatchewan.ca/arcgis/rest/services/Economy/Petroleum/MapServer  layers 0 (Vertical Wells, ~120k records)
and 1 (Non Vertical Wells, ~69k records: one record per wellbore leg / completion). Licence: Government of Saskatchewan
Standard Unrestricted Use Data Licence v2.0.
Download: python ingest/arcgis_dump.py <service>/0 sk_raw/vertical.json 2000; same for /1 -> sk_raw/nonvertical.json
One well per WELL_CWI (SK0000001). Fields used: WELLBORE_UWI (SK-WI-199060105005W200), LEGACYWELLNAME, WELLLICENCENUMBER,
WELLLICENCEISSUEDATE, WELLLICENCEBUSINESSASSOCIATE ("NAME [code]"), WELLDRILLINGTRAJECTORY, WELLSTATUS (Active, Suspended,
Abandoned, Planned, Planned (Cancelled), Completed, Cased, Drilling, Preset, Downhole Abandoned ...), WELLDERIVEDSPUDDATE,
WELLFINISHDRILLDATE, WELLABANDONEDDATE, RURALMUNICIPALITY ("Pense (160)"), SURFACELATITUDE/LONGITUDE, SURFACELANDLOCATION,
BOTTOMHOLELATITUDE/LONGITUDE, WELLBORE_BH_MEASUREDDEPTH ("472.70 mkb"), WELLBORECOMP_CURRENTSTATUS ("OIL-ACTIVE-PROD-N/A"),
WELLBORECOMP_CURRENTCOMPTYPE ("Oil Well (10)"), INITIALCOMPLETIONDATE, WELLDATAEXTRACTDATE."""
import datetime as dt, json, os, re, sys
sys.path.insert(0, os.path.dirname(__file__))
from std import write_split, kind_of, recent
from tier2_common import clean, ms_day, write_meta
from ca_common import feet, uwi_sk, area, fill_area_names

def comp_type(cur, comp):
    """Current completion status ('OIL-ACTIVE-PROD-N/A') and type ('Oil Well (10)') -> standard type."""
    fluid, _, rest = cur.partition("-")
    op = rest.split("-")[1] if rest.count("-") >= 1 else ""
    c = comp.upper()
    if op.startswith("PROD") and fluid in ("OIL", "GAS"): return fluid.lower()
    if fluid in ("WATER", "WASTE") and "DISP" in op or "DISPOSAL" in c: return "swd"
    if fluid in ("WATER", "PLYMR", "WAG", "STEAM", "SOLVENT", "CO2", "AIR") and "INJ" in op or "INJECT" in c and "PRODUCER" not in c: return "injection"
    if fluid == "WATER" and "SOURCE" in op or "WATER SOURCE" in c: return "water_supply"
    if fluid == "OIL" or c.startswith("OIL WELL") or "OIL PRODUCER" in c or "OIL /" in c: return "oil"
    if fluid == "GAS" or c.startswith("GAS WELL"): return "gas"
    if "STORAGE" in c: return "storage"
    if "OBSERVATION" in c: return "service"
    if "STRATIGRAPHIC" in c or "TEST" in c: return "test"
    if fluid in ("HELIUM", "POTASH") or "POTASH" in c or "HELIUM" in c: return "other"
    return "unknown"

ACTIVE_WORDS = ("ACTIVE",)

def well_status(ws, cur, spud, lic):
    w = ws.upper()
    if "CANCELLED" in w: return None
    if w.startswith("ABANDONED") or w.startswith("DOWNHOLE ABANDONED"): return "plugged"
    if w == "ACTIVE": return "shut_in" if "-SUSP" in cur or "MINISTRY SUSPENDED" in cur else "active"
    if w == "SUSPENDED": return "inactive"
    if w in ("DRILLING", "PRESET"): return "drilling"
    if w in ("COMPLETED", "CASED", "DEEPENED (REENTERED)"): return "drilling" if recent(spud, years=1) else "inactive"
    if w == "PLANNED": return "permit" if lic and recent(lic, years=2) else None
    return "unknown"

RANK = {"active": 0, "drilling": 1, "shut_in": 2, "inactive": 3, "permit": 4, "unknown": 5, "plugged": 6}

def convert(feats):
    wells, skipped = {}, {"cancelled / stale plan": 0, "no location": 0, "extra wellbore / completion": 0}
    newest = 0
    for f in feats:
        a = f["a"]
        if isinstance(a.get("WELLDATAEXTRACTDATE"), (int, float)): newest = max(newest, a["WELLDATAEXTRACTDATE"])
        cwi = clean(a.get("WELL_CWI"))
        if not cwi: continue
        cur = clean(a.get("WELLBORECOMP_CURRENTSTATUS")).upper()
        spud, lic = ms_day(a.get("WELLDERIVEDSPUDDATE")), ms_day(a.get("WELLLICENCEISSUEDATE"))
        st = well_status(clean(a.get("WELLSTATUS")), cur, spud, lic)
        if st is None: skipped["cancelled / stale plan"] += 1; continue
        try: la, lo = float(a.get("SURFACELATITUDE")), float(a.get("SURFACELONGITUDE"))
        except (TypeError, ValueError):
            try: la, lo = float(f["y"]), float(f["x"])
            except (TypeError, ValueError): skipped["no location"] += 1; continue
        if not (48.9 < la < 60.1 and -110.1 < lo < -101.3): skipped["no location"] += 1; continue
        t = comp_type(cur, clean(a.get("WELLBORECOMP_CURRENTCOMPTYPE")))
        if st == "plugged" and t in ("unknown", "test") and not re.match(r"(OIL|GAS|WATER)", cur): st_out = "dry" if t == "unknown" else "plugged"
        else: st_out = st
        # completion-level 'active' beats a suspended sibling; the boss bore (lowest wellbore id) gives the UWI
        rank = (RANK.get(st, 9), clean(a.get("WELLBORE_CWI")), clean(a.get("WELLBORECOMPLETION_CWI")))
        cur_best = wells.get(cwi)
        if cur_best is not None:
            skipped["extra wellbore / completion"] += 1
            if cur_best["_rank"] <= rank:
                if not cur_best["horizontal"] and clean(a.get("WELLDRILLINGTRAJECTORY")).upper() not in ("", "VERTICAL"): cur_best["horizontal"] = 1
                continue
        name = clean(a.get("LEGACYWELLNAME"))
        op = re.sub(r"\s*\[[^\]]*\]\s*$", "", clean(a.get("WELLLICENCEBUSINESSASSOCIATE")))
        loc = clean(a.get("SURFACELANDLOCATION"))
        rm = re.match(r"(.*?)\s*\((\d+)\)", clean(a.get("RURALMUNICIPALITY")))
        code, aname = (f"R{int(rm[2]):03d}", f"RM {rm[1]}") if rm else area(loc, la, lo)
        try: bla, blo = float(a.get("BOTTOMHOLELATITUDE")), float(a.get("BOTTOMHOLELONGITUDE"))
        except (TypeError, ValueError): bla = blo = None
        horiz = clean(a.get("WELLDRILLINGTRAJECTORY")).upper() not in ("", "VERTICAL")
        kind = kind_of(t, st_out, False, name)
        if st_out == "unknown" and kind == "well": kind = "oth"
        wells[cwi] = dict(_rank=rank, state="SK", api=uwi_sk(clean(a.get("WELLBORE_UWI"))) or cwi, name=name, lease=name, well_no="",
            operator=op, county_code=code, county=aname, field="", lat=round(la, 6), lon=round(lo, 6),
            bh_lat=round(bla, 6) if horiz and bla else "", bh_lon=round(blo, 6) if horiz and blo else "", type=t, status=st_out, kind=kind,
            permit_no=clean(a.get("WELLLICENCENUMBER")), permit_date=lic, spud_date=spud,
            completion_date=ms_day(a.get("INITIALCOMPLETIONDATE")) or ms_day(a.get("WELLFINISHDRILLDATE")),
            plug_date=ms_day(a.get("WELLABANDONEDDATE")) if st_out in ("plugged", "dry") else "", td=feet(a.get("WELLBORE_BH_MEASUREDDEPTH")),
            horizontal=1 if horiz else 0, source="Saskatchewan Energy and Resources",
            recent=1 if st_out in ("permit", "drilling") else recent(spud, lic))
    rows = list(wells.values())
    for r in rows: r.pop("_rank", None)
    fill_area_names(rows)
    updated = (dt.datetime(1970, 1, 1, tzinfo=dt.timezone.utc) + dt.timedelta(milliseconds=newest)).isoformat(timespec="minutes") if newest else None
    return rows, skipped, updated

def main(*paths, out="data/standard/SK_wells"):
    paths = paths or ("sk_raw/vertical.json", "sk_raw/nonvertical.json")
    feats = [f for p in paths for f in json.load(open(p))]
    rows, skipped, updated = convert(feats)
    if len(rows) < 60000: sys.exit(f"SK wells: only {len(rows)} rows - refusing to overwrite")
    write_meta(out, "SK", "Saskatchewan Energy and Resources", updated=updated,
               hash_src=None if updated else json.dumps(sorted(json.dumps(r, sort_keys=True) for r in rows)))
    print(f"SK wells: {write_split(rows, out)} rows -> {out} (skipped {skipped})", file=sys.stderr)

if __name__ == "__main__":
    main(*sys.argv[1:])
