"""Standard well tables (data/standard/*.csv) -> app files in docs/data/:
  c/<ST><CCC>.json   every well in one county, compact rows (the app loads counties on screen)
  c/index.json       county boxes, counts, names
  s/<XX>.json        search index: names by the first two letters of each word
  ov.json            zoomed-out overview dots (active wells per ~2.5 mi cell)
Same output format for every state, so adding a state = writing one converter into the standard table."""
import os, re, sys, json, glob, math, hmac, shutil, hashlib, argparse, collections
sys.path.insert(0, os.path.dirname(__file__))
from std import read, STATUSES, TYPES

KCH = {"well": "w", "swd": "s", "ws": "v", "oth": "o", "plug": "p", "orphan": "x"}
SRC_RANK = {"TX_wells": 0, "TX_permits": 1}            # first = base record, later ones fill blanks
WORD = re.compile(r"[A-Z][A-Z0-9]+")     # words that start with a letter (names, not section numbers)
NOISE = {"ET", "AL", "HZ", "NO", "OF", "THE", "AND", "DD", "DIR"}      # too common to be worth an index entry
DLS_TOK = re.compile(r"^[A-Z]?\d{1,3}[A-Z]?-\d{1,2}-\d{1,3}-\d{1,2}(?:W\d)?$")

def ca_lease(name):
    """Canadian well names end in the land location ('PINE CLIFF CADILLAC 8-27-10-12'): the part before it is the lease,
    the location is the well number. -> (lease, well_no); unchanged when there is no location."""
    t = (name or "").split()
    i = max((j for j, w in enumerate(t) if DLS_TOK.match(w.upper())), default=-1)
    if i < 1:                                   # '595433 AVON HILL 1 30 30 22': location written with spaces
        n = 0
        while n < len(t) and t[len(t) - 1 - n].isdigit(): n += 1
        if n >= 3 and len(t) - n >= 1: return " ".join(t[:len(t) - n]), " ".join(t[len(t) - n:])
        return name, ""
    k = i
    while k > 1 and (t[k - 1].isdigit() or t[k - 1].upper() in ("HZ", "DD", "DIR", "VERT", "NO.", "NO")): k -= 1
    return " ".join(t[:k]).strip(" ,"), " ".join(t[k:])

def ym(d):
    d = (d or "").replace("-", "")
    return int(d[:6]) if len(d) >= 6 and d[:6].isdigit() else 0
def f5(v):
    try: return round(float(v) * 1e5)
    except (TypeError, ValueError): return 0

# Ownership watermark: each well's stored coordinates are rounded up or down (never more than ~1 m) so their
# last digit follows a pattern only our secret key reproduces. A copied dataset keeps the pattern; data pulled
# independently from the regulators matches only ~50%. Check a suspect dataset with ingest/wm_check.py.
WM_KEY = os.environ.get("PR_WM_KEY", "").encode()
def wm_norm(api):
    """US API -> first 10 digits (state+county+well, dashes/suffix ignored); Canadian UWI -> letters+digits."""
    t = re.sub(r"[^0-9A-Za-z]", "", str(api)).upper()
    return t[:10] if t.isdigit() and len(t) >= 10 else t
def wm_bits(api, key=None):
    h = hmac.new(key or WM_KEY, wm_norm(api).encode(), hashlib.sha256).digest()
    return h[0] & 1, h[1] & 1
def wm(v, bit):
    """v in degrees -> int 1e-5 deg, floor or ceil (whichever has parity `bit`), so error < 1 unit (~1.1 m)."""
    x = float(v) * 1e5; lo = math.floor(x)
    return lo if (lo & 1) == bit else lo + 1

CA = {"AB", "SK", "BC", "MB"}   # Canadian provinces: well id kept whole (UWI), area code instead of county

def merged(std_dir):
    recs, tally = {}, collections.Counter()
    src = lambda p: os.path.relpath(p, std_dir).split(os.sep)[0].replace(".csv", "")
    files = sorted(glob.glob(os.path.join(std_dir, "*.csv")) + glob.glob(os.path.join(std_dir, "*", "*.csv")), key=lambda p: (SRC_RANK.get(src(p), 0), p))
    for path in files:
        n = 0
        for r in read(path):
            n += 1
            key = (r["state"], r["api"])        # Canadian ids can look alike across provinces
            cur = recs.get(key)
            if cur is None: recs[key] = r; continue
            for k, v in r.items():
                if v and not cur.get(k): cur[k] = v
            if r["kind"] == "orphan": cur["kind"] = "orphan"
            if cur["status"] in ("permit", "unknown") and r["status"] not in ("", "unknown"): cur["status"] = r["status"]
            if r.get("recent") == "1": cur["recent"] = "1"
        tally[src(path)] += n
    for k, n in tally.items(): print(f"read {n:>8} rows  {k}", file=sys.stderr)
    return recs

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--std", default="data/standard"); ap.add_argument("--out", default="docs/data")
    a = ap.parse_args()
    if not WM_KEY: print("WARNING: PR_WM_KEY not set - well coordinates will NOT carry the ownership watermark", file=sys.stderr)
    recs = merged(a.std)
    by_cty = collections.defaultdict(list)
    for r in recs.values():
        if not (r["lat"] and r["lon"]): continue
        by_cty[(r["state"], r["county_code"])].append(r)
    for d in ("c", "s"): shutil.rmtree(os.path.join(a.out, d), ignore_errors=True); os.makedirs(os.path.join(a.out, d))
    index, ov, search = {}, collections.Counter(), collections.defaultdict(list)
    OPS = {}                                     # operator name -> id; search entries carry the id, names go in s/_ops.json
    kinds = collections.Counter()
    for (st, cc), rows in sorted(by_cty.items()):
        key = st + cc
        L, O, F = {}, {}, {}
        ix = lambda d, v: d.setdefault(v or "", len(d))
        out, leases = [], {}
        if st in CA:
            for r in rows:
                if not r["well_no"]:
                    r["lease"], r["well_no"] = ca_lease(r["lease"] or r["name"])
        rows.sort(key=lambda r: (r["lease"], r["well_no"], r["api"]))
        for r in rows:
            k = r["kind"] or "well"; kinds[(st, k)] += 1
            la, lo = float(r["lat"]), float(r["lon"])
            bla, blo = f5(r["bh_lat"]), f5(r["bh_lon"])
            if (bla, blo) == (f5(la), f5(lo)): bla = blo = 0
            if WM_KEY: b1, b2 = wm_bits(r["api"]); ila, ilo = wm(la, b1), wm(lo, b2)
            else: ila, ilo = f5(la), f5(lo)
            out.append([r["api"] if st in CA else r["api"][7:], ila, ilo, KCH.get(k, "w"), ix(L, r["lease"] or r["name"]), r["well_no"], ix(O, r["operator"]),
                        ix(F, r["field"]), int(r["td"]) if (r["td"] or "").isdigit() else 0, ym(r["plug_date"]), ym(r["completion_date"]),
                        1 if r["horizontal"] == "1" else 0, bla, blo, ym(r["spud_date"]),
                        STATUSES.index(r["status"]) if r["status"] in STATUSES else len(STATUSES) - 1,
                        TYPES.index(r["type"]) if r["type"] in TYPES else len(TYPES) - 1, ym(r["permit_date"]), r["permit_no"] if r["state"] != "TX" else ""])
            if k not in ("plug",): ov[(round(la / 0.04), round(lo / 0.04))] += 1
            nm = r["lease"] or r["name"]
            if nm:
                g = leases.setdefault(nm, [0, la, lo, r["operator"], 0]); g[0] += 1
                if k != "plug": g[4] += 1
        cname = rows[0]["county"]
        with open(os.path.join(a.out, "c", key + ".json"), "w") as f:
            json.dump({"v": 2, "st": st, "c": cc, "sc": "" if st in CA else rows[0]["api"][:2], **({"id": 1} if st in CA else {}), "n": cname, "L": list(L), "O": list(O), "F": list(F),
                       "S": STATUSES, "T": TYPES, "r": out}, f, separators=(",", ":"))
        las = [x[1] / 1e5 for x in out]; los = [x[2] / 1e5 for x in out]
        # county box for "which files to load": ignore stray mis-located wells far from the county,
        # otherwise one bad coordinate makes the box cover half the state and nothing loads there
        mla, mlo = sorted(las)[len(las) // 2], sorted(los)[len(los) // 2]
        keep = [(a_, o_) for a_, o_ in zip(las, los) if abs(a_ - mla) < 0.7 and abs(o_ - mlo) < 0.85] or list(zip(las, los))
        las, los = [k_[0] for k_ in keep], [k_[1] for k_ in keep]
        index[key] = [round(min(las), 4), round(min(los), 4), round(max(las), 4), round(max(los), 4), len(out),
                      sum(1 for x in out if x[3] != "p"), cname, st]
        for nm, (n, la, lo, op, live) in leases.items():
            ws = WORD.findall(nm.upper())
            for p in {t[:2] for t in ws if t not in NOISE} or {t[:2] for t in ws}:
                search[p].append([nm, key, n, round(la, 4), round(lo, 4), OPS.setdefault(op or "", len(OPS)), live])
    with open(os.path.join(a.out, "c", "index.json"), "w") as f: json.dump(index, f, separators=(",", ":"))
    sources = {}
    for m in sorted(glob.glob(os.path.join(a.std, "*.meta.json"))):
        d = json.load(open(m)); cur = sources.get(d["state"])
        if not cur or d["updated"] > cur["updated"]: sources[d["state"]] = {"name": d["name"], "updated": d["updated"]}
    with open(os.path.join(a.out, "sources.json"), "w") as f: json.dump(sources, f)
    with open(os.path.join(a.out, "ov.json"), "w") as f:
        json.dump({"cell": 0.04, "g": sorted([i, j, n] for (i, j), n in ov.items())}, f, separators=(",", ":"))
    for p, lst in search.items():
        lst.sort(key=lambda e: (-e[6], e[0]))
        with open(os.path.join(a.out, "s", p + ".json"), "w") as f: json.dump(lst, f, separators=(",", ":"))
    with open(os.path.join(a.out, "s", "_ops.json"), "w") as f: json.dump(list(OPS), f, separators=(",", ":"))
    print(f"{len(index)} counties, {sum(v[4] for v in index.values())} wells, {len(search)} search files", file=sys.stderr)
    print("kinds:", dict(sorted(kinds.items())), file=sys.stderr)

if __name__ == "__main__":
    main()
