"""Alberta Energy Regulator ST37 'List of Wells in Alberta' -> data/standard/AB_wells/   (free download, refreshed monthly)
Source: https://www.aer.ca/prd/documents/sts/st37/ST_37_GeoDB.zip   (~280 MB file geodatabase ST_37_Wells_V2.gdb)
Read:   python ingest/std_ab.py ab_raw/ST_37_Wells_V2.gdb [last-modified]   (pyogrio)
Layers used (joined on Well_Licence_Number, one PadRunner well per licence = one surface hole):
  ST37_Surface_Hole_*      Licence_Status (Issued, Amended, Suspension, Abandoned, RecCertified, RecExempt, Re-Entered, Cancelled),
                           Licence_Status_Date (MM/DD/YYYY), Licensee, Spud_Date / Most_Recent_Final_Drill_Date (YYYYMMDD),
                           Licence_Surface_Location_Label ('08-09-051-25W4'), SH_Actual_Latitude / SH_Actual_Longitude
  ST37_Bottom_Hole_*       Well_UWI ('00/08-09-051-25W4/0'), Well_Name, Final_Total_Depth (m), BH_Latitude / BH_Longitude
  ST37_Production_String_* Status_Fluid (AER code: 1 crude oil, 2 gas, 6 water, 17 crude bitumen, 22-26 CBM / shale gas ...),
                           Status_Mode (FLOWING, PUMPING, SUSPENDED, ABANDONED ...), Status_Type (INJECTION, DISPOSAL, SOURCE ...)"""
import collections, datetime as dt, json, os, re, sys
sys.path.insert(0, os.path.dirname(__file__))
from std import write_split, kind_of, recent, iso
from tier2_common import clean, mdy, write_meta
from ca_common import feet, uwi_ab, area, fill_area_names, http_date

OIL, GAS = {1, 3, 12, 17, 18, 51}, {2, 4, 22, 23, 24, 25, 26}
TYPE_OF = {"INJECTION": "injection", "CYCLICAL": "injection", "STEAM ASSIS GRAVITY DRAIN": "oil", "DISPOSAL": "swd", "SOURCE": "water_supply",
           "FARM": "water_supply", "INDUSTRIAL": "water_supply", "STORAGE": "storage", "OBSERVATION": "service", "LINKED TO A CAVERN": "storage",
           "TRAINING": "service"}
RANK = {"active": 0, "drilling": 1, "inactive": 2, "unknown": 3, "plugged": 4}

def lic_key(v):
    s = re.sub(r"\D", "", str(v or ""))
    return s.zfill(7) if s else ""

def string_status(fluid, mode, typ, drill):
    """-> (type, status) for one production string."""
    t = TYPE_OF.get(typ) or ("oil" if fluid in OIL else "gas" if fluid in GAS else "water_supply" if fluid == 6 else
                             "swd" if fluid == 8 else "injection" if fluid in (9, 10, 11, 13, 14, 15, 20) else "unknown")
    if mode in ("FLOWING", "PUMPING", "GAS LIFT"): st = "active"
    elif mode in ("SUSPENDED", "CLOSED", "ABANDONED ZONE", "POTENTIAL"): st = "inactive"
    elif mode.startswith("ABANDONED") or mode.startswith("JUNKED"): st = "plugged"
    elif mode in ("DRILLED AND CASED", "TEST COMPLETED", "TESTING"): st = "drilling" if recent(drill, years=1) else "inactive"
    elif mode in ("DRILLING AND COMPLETING", "PRESET"): st = "drilling"
    elif typ in TYPE_OF: st = "active"
    else: st = "unknown"
    return t, st

def tidy_name(n):
    n = clean(n).strip(" ,")
    return re.sub(r"^\d{4,}(?=[A-Z])", "", n)

def convert(sh, bh, ps):
    """sh, bh, ps: iterables of dicts (one per surface hole / bottom hole / production string)."""
    bores = collections.defaultdict(list)
    for r in bh:
        k = lic_key(r.get("Well_Licence_Number"))
        if k: bores[k].append((uwi_ab(r.get("Well_UWI")), r.get("BH_Latitude"), r.get("BH_Longitude"), r.get("Final_Total_Depth"), tidy_name(r.get("Well_Name"))))
    strings = collections.defaultdict(list)
    for r in ps:
        k = lic_key(r.get("Well_Licence_Number"))
        if not k: continue
        try: fluid = int(str(r.get("Status_Fluid") or "0").strip() or 0)
        except ValueError: fluid = 0
        strings[k].append((fluid, clean(r.get("Status_Mode")).upper(), clean(r.get("Status_Type")).upper(), tidy_name(r.get("Well_Name"))))
    rows, skipped = [], {"cancelled / never drilled": 0, "no location": 0}
    seen = set()
    for a in sh:
        k = lic_key(a.get("Well_Licence_Number"))
        lstat = clean(a.get("Licence_Status")).upper()
        if not k or k in seen or lstat == "CANCELLED": skipped["cancelled / never drilled"] += 1; continue
        seen.add(k)
        try: la, lo = float(a.get("SH_Actual_Latitude")), float(a.get("SH_Actual_Longitude"))
        except (TypeError, ValueError): skipped["no location"] += 1; continue
        if not (48.9 < la < 60.1 and -120.1 < lo < -109.9): skipped["no location"] += 1; continue
        spud, drill = iso(a.get("Spud_Date")), iso(a.get("Most_Recent_Final_Drill_Date"))
        ldate = mdy(a.get("Licence_Status_Date")) or iso(a.get("Licence_Status_Date"))
        ss = [string_status(f, m, t, drill) + (f,) for f, m, t, _ in strings.get(k, [])]
        best = min(ss, key=lambda x: RANK[x[1]]) if ss else None
        typed = [x for x in ss if x[0] != "unknown"]
        t = (best[0] if best and best[0] != "unknown" else typed[0][0] if typed else "unknown")
        if lstat in ("ABANDONED", "RECCERTIFIED", "RECEXEMPT"):
            st = "dry" if ss and not any(x[2] for x in ss) else "plugged"      # no status record at all: unknown history, not a dry hole
        elif best and best[1] != "unknown":
            st = best[1]
            if lstat == "SUSPENSION" and st == "active": st = "inactive"
            if st == "plugged" and not any(x[2] for x in ss): st = "dry"
        elif not (spud or drill):
            if lstat in ("ISSUED", "AMENDED") and ldate and recent(ldate, years=1): st = "permit"
            else: skipped["cancelled / never drilled"] += 1; continue
        else:
            st = "drilling" if recent(spud or drill, years=1) else ("inactive" if lstat == "SUSPENSION" else "unknown")
        bl = sorted(b for b in bores.get(k, []) if b[0]) or bores.get(k, [])
        uwi = bl[0][0] if bl and bl[0][0] else ""
        name = next((s[3] for s in strings.get(k, []) if s[3]), "") or next((b[4] for b in bl if b[4]), "")
        tds = [b[3] for b in bl if isinstance(b[3], (int, float))]
        far = None
        for b in bl:
            try:
                if abs(float(b[1]) - la) > 0.004 or abs(float(b[2]) - lo) > 0.006: far = (float(b[1]), float(b[2])); break
            except (TypeError, ValueError): pass
        loc = clean(a.get("Licence_Surface_Location_Label"))
        code, aname = area(loc, la, lo)
        kind = kind_of(t, st, False, name)
        if st == "unknown" and kind == "well": kind = "oth"
        rows.append(dict(state="AB", api=uwi or f"Licence {k}", name=name, lease=name, well_no="", operator=clean(a.get("Licensee")),
            county_code=code, county=aname, field="", lat=round(la, 6), lon=round(lo, 6),
            bh_lat=round(far[0], 6) if far else "", bh_lon=round(far[1], 6) if far else "", type=t, status=st, kind=kind,
            permit_no=k, permit_date=ldate if st == "permit" else "", spud_date=spud, completion_date=drill,
            plug_date=ldate if st in ("plugged", "dry") and lstat == "ABANDONED" else "", td=feet(max(tds)) if tds else "",
            horizontal=1 if far else 0, source="Alberta Energy Regulator",
            recent=1 if st in ("permit", "drilling") else recent(spud, ldate if st == "permit" else "")))
    fill_area_names(rows)
    return rows, skipped

def read_layer(gdb, prefix, cols):
    import pyogrio
    name = next(n for n, _ in pyogrio.list_layers(gdb) if n.startswith(prefix))
    meta, _, _, data = pyogrio.raw.read(gdb, layer=name, read_geometry=False, columns=cols)
    names = list(meta["fields"])
    for vals in zip(*data):
        yield {c: (v.item() if hasattr(v, "item") else v) for c, v in zip(names, vals)}

def main(gdb="ab_raw/ST_37_Wells_V2.gdb", updated=None, out="data/standard/AB_wells"):
    sh = read_layer(gdb, "ST37_Surface_Hole", ["Well_Licence_Number", "Licensee", "Licence_Status", "Licence_Status_Date", "Spud_Date",
                    "Most_Recent_Final_Drill_Date", "Licence_Surface_Location_Label", "SH_Actual_Latitude", "SH_Actual_Longitude"])
    bh = read_layer(gdb, "ST37_Bottom_Hole", ["Well_UWI", "Well_Licence_Number", "Well_Name", "Final_Total_Depth", "BH_Latitude", "BH_Longitude"])
    ps = read_layer(gdb, "ST37_Production_String", ["Well_Licence_Number", "Status_Fluid", "Status_Mode", "Status_Type", "Well_Name"])
    rows, skipped = convert(list(sh), bh, ps)
    if len(rows) < 300000: sys.exit(f"AB wells: only {len(rows)} rows - refusing to overwrite")
    updated = http_date(updated)
    write_meta(out, "AB", "Alberta Energy Regulator", updated=updated,
               hash_src=None if updated else json.dumps(len(rows)) + json.dumps(sorted(r["api"] + r["status"] for r in rows)))
    print(f"AB wells: {write_split(rows, out)} rows -> {out} (skipped {skipped})", file=sys.stderr)

if __name__ == "__main__":
    main(*sys.argv[1:])
