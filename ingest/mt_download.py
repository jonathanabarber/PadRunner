"""Download every Montana well from the Board of Oil and Gas Conservation's public map service (free, no key).
  https://gis.dnrc.mt.gov/arcgis/rest/services/Hosted/BOG_Wells/FeatureServer/1
The service hands out 2,000 wells per request, so this pages through by objectid and saves one JSON list:
  mt_raw/wells.json = [{"a": {attributes}, "x": lon, "y": lat}, ...]
Fails (exit 1) if the number saved doesn't match the service's own count."""
import json, os, sys, time, urllib.parse, urllib.request

URL = "https://gis.dnrc.mt.gov/arcgis/rest/services/Hosted/BOG_Wells/FeatureServer/1/query"
UA = {"User-Agent": "Mozilla/5.0 PadRunner (github.com/jonathanabarber/PadRunner)"}

def get(params, tries=4):
    q = URL + "?" + urllib.parse.urlencode(dict(params, f="json"))
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(q, headers=UA), timeout=120) as r:
                d = json.load(r)
            if "error" in d: raise RuntimeError(d["error"])
            return d
        except Exception as e:
            if i == tries - 1: raise
            print(f"retry {i + 1}: {e}", file=sys.stderr); time.sleep(20 * (i + 1))

def main(out="mt_raw/wells.json", page=2000):
    total = get({"where": "1=1", "returnCountOnly": "true"})["count"]
    feats, last = [], -1
    while True:
        d = get({"where": f"objectid > {last}", "outFields": "*", "orderByFields": "objectid", "returnGeometry": "true",
                 "outSR": "4269", "resultRecordCount": page})
        fs = d.get("features") or []
        if not fs: break
        for f in fs:
            g = f.get("geometry") or {}
            feats.append({"a": f["attributes"], "x": g.get("x"), "y": g.get("y")})
        last = fs[-1]["attributes"]["objectid"]
        print(f"  {len(feats)}/{total}", file=sys.stderr)
        if len(fs) < page and not d.get("exceededTransferLimit"): break
    if len(feats) != total:
        sys.exit(f"MT download: got {len(feats)} wells but the service says {total} - not saving")
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    json.dump(feats, open(out, "w"))
    print(f"MT download: {len(feats)} wells -> {out}", file=sys.stderr)

if __name__ == "__main__":
    main(*sys.argv[1:])
