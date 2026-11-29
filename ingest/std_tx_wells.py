"""All TX wells (RRC county well layers + Statewide API data; see rrc_allwells_download.py) -> data/standard/TX_wells.csv"""
import os, re, sys, argparse
sys.path.insert(0, os.path.dirname(__file__))
from build_allwells import read_county          # county reader (shapefiles + api dbf join)
from std import write_split, kind_of, recent
from tx_counties import COUNTIES

# RRC well-layer symbol -> standard type / status
SYM = {2: ("unknown", "permit"), 3: ("unknown", "dry"), 4: ("oil", "active"), 5: ("gas", "active"), 6: ("oil_gas", "active"),
       7: ("oil", "plugged"), 8: ("gas", "plugged"), 10: ("oil_gas", "plugged"), 11: ("injection", "active"),
       19: ("oil", "shut_in"), 20: ("gas", "shut_in"), 21: ("injection", "active"), 22: ("injection", "active"), 23: ("injection", "active")}

def ymd(v):
    v = int(v or 0)
    return f"{v // 100:04d}-{v % 100:02d}" if v else ""

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--raw", default="allwells_raw"); ap.add_argument("--out", default="data/standard/TX_wells")
    a = ap.parse_args()
    import collections; stats = collections.Counter(); rows = []
    for cc in sorted({m.group(1) for f in os.listdir(a.raw) for m in [re.match(r"well(\d{3})\.zip$", f)] if m}):
        for w in read_county(a.raw, cc, stats) or []:
            if w["k"] is None: continue
            t, st = SYM.get(w["sym"], ("other", "unknown"))
            if 70 <= w["sym"] < 100: t, st = "unknown", "active"          # horizontal/directional surface location
            if w["plug"]: st = "plugged"
            name = f"{w['lease']}{' #' + w['wn'] if w['wn'] else ''}" if w["lease"] else ""
            rows.append(dict(state="TX", api=f"42-{cc}-{w['api'][3:]}", name=name, lease=w["lease"], well_no=w["wn"], operator=w["op"],
                county_code=cc, county=COUNTIES.get(cc, cc), field=w["field"], lat=w["lat"], lon=w["lon"],
                bh_lat=w["blat"] or "", bh_lon=w["blon"] or "", type=t, status=st, kind=kind_of(t, st, False, w["lease"]),
                completion_date=ymd(w["comp"]), plug_date=ymd(w["plug"]), td=w["td"] or "", horizontal=w["horiz"],
                source="RRC well layers + Statewide API data", recent=recent(ymd(w["comp"]))))
    print(f"TX wells: {write_split(rows, a.out)} rows -> {a.out}", file=sys.stderr)

if __name__ == "__main__":
    main()
