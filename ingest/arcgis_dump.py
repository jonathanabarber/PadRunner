"""Download every feature of a public ArcGIS feature layer (free, no key), paging by object id.
  python ingest/arcgis_dump.py <layer url> <out.json> [page size]
Saves [{"a": {attributes}, "x": lon, "y": lat}, ...] in NAD83/WGS84 lon/lat.
Fails (exit 1) if the number saved doesn't match the layer's own count."""
import json, os, sys, time, urllib.parse, urllib.request

UA = {"User-Agent": "Mozilla/5.0 PadRunner (github.com/jonathanabarber/PadRunner)"}

def get(url, params, tries=4):
    q = url + "?" + urllib.parse.urlencode(dict(params, f="json"))
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(q, headers=UA), timeout=180) as r:
                d = json.load(r)
            if "error" in d: raise RuntimeError(d["error"])
            return d
        except Exception as e:
            if i == tries - 1: raise
            print(f"retry {i + 1}: {e}", file=sys.stderr); time.sleep(20 * (i + 1))

def dump(layer, out, page=2000, label=""):
    meta = get(layer, {})
    oid = next(f["name"] for f in meta["fields"] if f["type"] == "esriFieldTypeOID")
    page = min(int(page), meta.get("maxRecordCount") or page)
    total = get(layer + "/query", {"where": "1=1", "returnCountOnly": "true"})["count"]
    feats, last = [], -1
    while True:
        d = get(layer + "/query", {"where": f"{oid} > {last}", "outFields": "*", "orderByFields": oid, "returnGeometry": "true",
                                   "outSR": "4269", "resultRecordCount": page})
        fs = d.get("features") or []
        if not fs: break
        for f in fs:
            g = f.get("geometry") or {}
            feats.append({"a": f["attributes"], "x": g.get("x"), "y": g.get("y")})
        last = fs[-1]["attributes"][oid]
        print(f"  {len(feats)}/{total}", file=sys.stderr)
        if len(fs) < page and not d.get("exceededTransferLimit"): break
    if len(feats) != total:
        sys.exit(f"{label or layer}: got {len(feats)} features but the layer says {total} - not saving")
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    json.dump(feats, open(out, "w"))
    print(f"{label or 'download'}: {len(feats)} features -> {out}", file=sys.stderr)

if __name__ == "__main__":
    dump(*sys.argv[1:])
