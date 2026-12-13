"""Check whether a well dataset was copied from PadRunner.

Every well PadRunner publishes has its coordinates nudged (under ~1 m) so the last digit follows a pattern
that only our secret key (GitHub secret PR_WM_KEY) reproduces. Data copied from PadRunner keeps the pattern
(~100% match). Data pulled independently from the state regulators matches ~50%, like coin flips.

Usage:
  PR_WM_KEY=... python ingest/wm_check.py suspect.csv        # CSV with api, lat, lon columns (any order/case)
  PR_WM_KEY=... python ingest/wm_check.py --ours docs/data   # sanity check on our own published files
Only wells given with 5+ decimal places can be checked (fewer decimals = the pattern was rounded away).
"""
import os, sys, csv, json, glob, math, argparse
sys.path.insert(0, os.path.dirname(__file__))
from build_app import wm_bits, wm_norm

def check(rows, key):
    n = hits = 0
    for api, lat, lon in rows:
        try: la, lo = round(float(lat) * 1e5), round(float(lon) * 1e5)
        except (TypeError, ValueError): continue
        if not wm_norm(api): continue
        b1, b2 = wm_bits(api, key)
        n += 2; hits += ((la & 1) == b1) + ((lo & 1) == b2)
    return n, hits

def report(n, hits):
    if not n: print("No checkable wells (need API numbers and 5+ decimal coordinates)."); return
    p = hits / n
    z = (hits - n / 2) / math.sqrt(n / 4)          # how far above coin-flip chance
    print(f"{n:,} coordinates checked, {hits:,} match the PadRunner pattern ({p:.1%}).")
    print(f"Chance alone would give ~50%. Distance from chance: {z:.1f} standard deviations.")
    if p > 0.9 and n >= 200: print("=> Almost certainly copied from PadRunner data.")
    elif p > 0.6 and z > 6: print("=> Strong evidence a large part was copied from PadRunner data.")
    else: print("=> No evidence of copying from this sample.")

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("file", nargs="?"); ap.add_argument("--ours")
    a = ap.parse_args()
    key = os.environ.get("PR_WM_KEY", "").encode()
    if not key: sys.exit("Set PR_WM_KEY to the watermark key first.")
    rows = []
    if a.ours:
        for f in glob.glob(os.path.join(a.ours, "c", "*.json")):
            if f.endswith("index.json"): continue
            d = json.load(open(f))
            for r in d["r"]:
                api = r[0] if d.get("id") else d["sc"] + d["c"] + str(r[0])
                rows.append((api, r[1] / 1e5, r[2] / 1e5))
    else:
        with open(a.file, newline="", encoding="utf-8-sig") as fh:
            rd = csv.DictReader(fh); cols = {c.lower().strip(): c for c in rd.fieldnames or []}
            pick = lambda *ks: next((cols[k] for k in ks if k in cols), None)
            ca, cl, co = pick("api", "api_no", "api number", "uwi", "well_id"), pick("lat", "latitude", "y"), pick("lon", "lng", "long", "longitude", "x")
            if not (ca and cl and co): sys.exit("CSV needs api, lat and lon columns.")
            rows = [(r[ca], r[cl], r[co]) for r in rd]
    report(*check(rows, key))

if __name__ == "__main__": main()
