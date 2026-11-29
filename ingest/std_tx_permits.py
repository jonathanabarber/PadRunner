"""TX drilling permits (data/permits.json from rrc_ingest.py) -> data/standard/TX_permits.csv"""
import json, sys, os
sys.path.insert(0, os.path.dirname(__file__))
from std import write, kind_of, iso, recent

TYPE = {"O": "oil", "G": "gas", "B": "oil_gas", "I": "injection", "V": "water_supply", "C": "cathodic", "R": "storage",
        "S": "service", "T": "test", "Orphan": "unknown"}

def main(store="data/permits.json", out="data/standard/TX_permits.csv"):
    rows = []
    for p in json.load(open(store)).values():
        if p.get("cancelled") or p.get("withdrawn") or not p.get("api"): continue
        api = p["api"]
        if not (len(api) == 12 and api[2] == "-" and api[6] == "-"): continue
        t = TYPE.get(p.get("well_type", ""), "unknown")
        st = "drilling" if p.get("spud") else "permit"
        if p.get("orphan"): st = "inactive"
        name = f"{p.get('lease') or ''}{' #' + p['well_no'] if p.get('well_no') else ''}"
        rows.append(dict(state="TX", api=api, name=name, lease=p.get("lease"), well_no=p.get("well_no"), operator=p.get("operator"),
            county_code=api[3:6], county=p.get("county"), field="", lat=p.get("lat"), lon=p.get("lon"), bh_lat=p.get("bhl_lat"),
            bh_lon=p.get("bhl_lon"), type=t, status=st, kind=kind_of(t, st, p.get("orphan"), p.get("lease") or ""),
            permit_no=p.get("permit_no") or p.get("status_no"), permit_date=iso(p.get("issued")), spud_date=iso(p.get("spud")),
            td=p.get("td"), horizontal=1 if p.get("horizontal") else 0, source="RRC drilling permits",
            recent=0 if p.get("orphan") else recent(iso(p.get("issued")), iso(p.get("amended")), iso(p.get("spud")))))
    try: gen = json.load(open("docs/data/meta.json"))["generated"]
    except Exception: gen = None
    if gen: json.dump({"state": "TX", "name": "TX RRC", "updated": gen}, open(out[:-4] + ".meta.json", "w"))
    print(f"TX permits: {write(rows, out)} rows -> {out}", file=sys.stderr)

if __name__ == "__main__":
    main(*sys.argv[1:])
