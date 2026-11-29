"""Build the all-wells layer from RRC county files (see rrc_allwells_download.py).

Inputs (one folder):  well###.zip (surface/bottom shapefiles)  +  api###.dbf (lease/operator data)
Outputs (docs/data/):
  c/###.json      every well in a county, compact rows (loaded by the app for the area on screen)
  c/index.json    county bounding boxes + counts
  ov.json         zoomed-out overview: active wells per ~2.5 mi grid cell
  s/XX.json       search index: lease names by first two letters of each word -> lease, county, count, position
"""
import os, re, sys, json, glob, zipfile, tempfile, argparse, collections
sys.path.insert(0, os.path.dirname(__file__))
from shp_points import read_points, read_dbf
from geo import nad27_to_wgs84
from tx_counties import COUNTIES

# RRC well-layer SYMNUM -> app kind.  w = well (producing / shut-in / permitted), s = injection/disposal,
# p = plugged or dry hole, o = other (service, storage, observation, water supply...), None = drop.
KIND = {2: 'w', 4: 'w', 5: 'w', 6: 'w', 19: 'w', 20: 'w',
        3: 'p', 7: 'p', 8: 'p', 10: 'p',
        11: 's', 21: 's', 22: 's', 23: 's',
        9: None}
SURFACE_ONLY = set(range(70, 100))      # "horizontal / directional surface location" symbols: real type is on the bottom hole

def num(v):
    try: return int(float(v))
    except (TypeError, ValueError): return 0

def ll_of(rec, x, y):
    try:
        la, lo = float(rec.get("LAT83") or 0), float(rec.get("LONG83") or 0)
        if la and lo: return la, lo
        la, lo = float(rec.get("LAT27") or 0), float(rec.get("LONG27") or 0)
        if la and lo: return nad27_to_wgs84(la, lo)
    except ValueError:
        pass
    return nad27_to_wgs84(y, x)

def ym(s):
    s = (s or "").strip()
    return int(s[:6]) if len(s) >= 6 and s[:6].isdigit() and s[:4] > "1800" else 0

def read_county(folder, cc, symstats):
    zp = os.path.join(folder, f"well{cc}.zip")
    if not os.path.exists(zp): return None
    surf, bot = {}, {}
    with tempfile.TemporaryDirectory() as td:
        with zipfile.ZipFile(zp) as z: z.extractall(td)
        for shp in glob.glob(td + "/**/*.shp", recursive=True) + glob.glob(td + "/**/*.SHP", recursive=True):
            base = os.path.basename(shp).lower()[:-4]
            if base.endswith("l"): continue                       # lateral lines
            names, pts = read_points(shp)
            tgt = bot if base.endswith("b") else surf
            for x, y, rec in pts:
                api = (rec.get("API") or "").strip()
                if len(api) == 5: api = cc + api
                if len(api) != 8 or not api.isdigit() or api in tgt: continue
                la, lo = ll_of(rec, x, y)
                if not (25 < la < 37 and -107 < lo < -93): continue
                tgt[api] = (round(la, 5), round(lo, 5), num(rec.get("SYMNUM")), (rec.get("CWELLNUM") or "").strip())
    info = {}
    dbf = os.path.join(folder, f"api{cc}.dbf")
    if os.path.exists(dbf):
        for r in read_dbf(dbf)[1]:
            if not r: continue
            api = (r.get("APINUM") or "").strip()
            if len(api) == 5: api = cc + api
            if len(api) != 8: continue
            cur = info.get(api)
            # several records per API (one per completion/field): prefer the live one, then the newest completion
            score = (0 if ym(r.get("PLUG_DATE")) else 1, (r.get("COMPLETION") or ""))
            if cur is None or score > cur[0]: info[api] = (score, r)
    rows = []
    for api, (la, lo, sym, cw) in surf.items():
        b = bot.get(api)
        code = b[2] if (b and (sym in SURFACE_ONLY or sym == 0)) else sym
        symstats[code] += 1
        k = 'w' if code in SURFACE_ONLY else KIND.get(code, 'o')   # surface-location symbol with no bottom record: still a well
        r = info.get(api, (None, {}))[1]
        if ym(r.get("PLUG_DATE")) and k == 'w': k = 'p'
        if k is None: continue
        wn = (r.get("WELLID") or "").strip() or (b[3] if b else cw)
        rows.append(dict(api=api, lat=la, lon=lo, k=k, sym=code, lease=(r.get("LEASE_NAME") or "").strip(),
                         wn=wn.lstrip("0") if wn.isdigit() else wn, op=(r.get("OPERATOR") or "").strip(),
                         field=(r.get("FIELD_NAME") or "").strip(), td=num(r.get("TOTAL_DEPT")),
                         plug=ym(r.get("PLUG_DATE")), comp=ym(r.get("COMPLETION")),
                         horiz=1 if (b and (b[0], b[1]) != (la, lo) and sym in SURFACE_ONLY) else 0,
                         blat=b[0] if b and (b[0], b[1]) != (la, lo) else 0, blon=b[1] if b and (b[0], b[1]) != (la, lo) else 0))
    return rows

def write_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f: json.dump(obj, f, separators=(",", ":"))

WORD = re.compile(r"[A-Z0-9]{2,}")
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default="allwells_raw")
    ap.add_argument("--out", default="docs/data")
    a = ap.parse_args()
    symstats = collections.Counter()
    index, ov, search = {}, collections.Counter(), collections.defaultdict(list)
    total = collections.Counter()
    ccs = sorted({m.group(1) for f in os.listdir(a.raw) for m in [re.match(r"well(\d{3})\.zip$", f)] if m})
    for cc in ccs:
        rows = read_county(a.raw, cc, symstats)
        if not rows: continue
        L, O, F = {}, {}, {}
        idx = lambda d, v: d.setdefault(v, len(d))
        out = []
        leases = {}
        for w in sorted(rows, key=lambda w: (w["lease"], w["wn"])):
            out.append([w["api"][3:], round(w["lat"] * 1e5), round(w["lon"] * 1e5), w["k"], idx(L, w["lease"]), w["wn"], idx(O, w["op"]),
                        idx(F, w["field"]), w["td"], w["plug"], w["comp"], w["horiz"],
                        round(w["blat"] * 1e5) if w["blat"] else 0, round(w["blon"] * 1e5) if w["blon"] else 0])
            total[w["k"]] += 1
            if w["k"] != 'p': ov[(round(w["lat"] / 0.04), round(w["lon"] / 0.04))] += 1
            if w["lease"]:
                g = leases.setdefault(w["lease"], [0, w["lat"], w["lon"], w["op"], 0])
                g[0] += 1
                if w["k"] != 'p': g[4] += 1
        write_json(os.path.join(a.out, "c", cc + ".json"), {"v": 1, "c": cc, "L": list(L), "O": list(O), "F": list(F), "r": out})
        las = [w["lat"] for w in rows]; los = [w["lon"] for w in rows]
        index[cc] = [min(las), min(los), max(las), max(los), len(rows), sum(1 for w in rows if w["k"] != 'p')]
        for name, (n, la, lo, op, live) in leases.items():
            for p in {t[:2] for t in WORD.findall(name.upper())}:
                search[p].append([name, cc, n, round(la, 4), round(lo, 4), op, live])
        print(f"{cc} {COUNTIES.get(cc, '?'):<14} {len(rows):>7} wells  {len(leases):>6} leases", file=sys.stderr)
    write_json(os.path.join(a.out, "c", "index.json"), index)
    write_json(os.path.join(a.out, "ov.json"), {"cell": 0.04, "g": [[i, j, n] for (i, j), n in ov.items()]})
    for p, lst in search.items():
        lst.sort(key=lambda e: -e[6])
        write_json(os.path.join(a.out, "s", p + ".json"), lst)
    print("kinds:", dict(total), "\nSYMNUM:", symstats.most_common(), file=sys.stderr)

if __name__ == "__main__":
    main()
