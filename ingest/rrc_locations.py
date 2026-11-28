#!/usr/bin/env python3
"""Fill in coordinates the daily permit file leaves out.

Only ~20% of permits in the RRC daily file carry GPS records. The RRC also
publishes its well map ("Well Layers by County", ArcView shapefiles, refreshed
twice a week), which includes permitted locations keyed by API number. For every
permit still missing a location, this downloads that county's well layer and
looks the API up.

Usage (after rrc_ingest.py):
    python ingest/rrc_locations.py            # download needed counties, fill, re-export
    python ingest/rrc_locations.py --zips downloads/wells/*.zip   # use files you already have
"""
import argparse
import glob
import json
import os
import re
import sys
import tempfile
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from geo import nad27_to_wgs84                      # noqa: E402
from rrc_ingest import export                       # noqa: E402

WELL_LAYERS_LINK = "https://mft.rrc.texas.gov/link/d551fb20-442e-4b67-84fa-ac3f23ecabb4"


def missing(store):
    return {p["api"].replace("-", "")[2:]: k for k, p in store.items()
            if p.get("lat") is None and p.get("api") and not p.get("cancelled")}


def download_counties(fips, out_dir):
    """Click each county's zip on the RRC share page. File names include the
    3-digit county code (e.g. ...329...zip); match on that."""
    from playwright.sync_api import sync_playwright
    os.makedirs(out_dir, exist_ok=True)
    got = []
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(accept_downloads=True)
        page.goto(WELL_LAYERS_LINK, wait_until="networkidle", timeout=120_000)
        links = [(a.inner_text().strip(), a) for a in page.locator("a").all()]
        zips = [(t, a) for t, a in links if t.lower().endswith(".zip")]
        print(f"{len(zips)} county files listed on RRC page", file=sys.stderr)
        for cc in sorted(fips):
            pat = re.compile(rf"(?<!\d){cc}(?!\d)")
            for t, a in zips:
                if pat.search(t):
                    try:
                        with page.expect_download(timeout=300_000) as dl:
                            a.click()
                        path = os.path.join(out_dir, dl.value.suggested_filename)
                        dl.value.save_as(path)
                        got.append(path)
                    except Exception as e:
                        print(f"county {cc}: {e}", file=sys.stderr)
                    break
            else:
                print(f"county {cc}: no file found", file=sys.stderr)
        if not got:
            page.screenshot(path=os.path.join(out_dir, "wells_page.png"), full_page=True)
        b.close()
    return got


def _field(names, *cands):
    up = {n.upper(): n for n in names}
    for c in cands:
        if c in up:
            return up[c]
    return None


def read_layers(zip_paths):
    """Return {api8: {'s': (lat, lon), 'b': [(lat, lon), ...]}} in WGS84."""
    from shp_points import read_points
    out = {}
    for zp in zip_paths:
        with tempfile.TemporaryDirectory() as td:
            with zipfile.ZipFile(zp) as z:
                z.extractall(td)
            shps = glob.glob(os.path.join(td, "**", "*.shp"), recursive=True) + \
                glob.glob(os.path.join(td, "**", "*.SHP"), recursive=True)
            for shp in shps:
                base = os.path.basename(shp).lower()[:-4]
                kind = "b" if base.endswith("b") or "bottom" in base else "s"
                try:
                    names, pts = read_points(shp)
                except Exception as e:
                    print(f"skip {base}: {e}", file=sys.stderr)
                    continue
                f_api = _field(names, "API", "API_NUM", "APINUM", "API_NO", "COUNTY_API")
                if not f_api or not pts:
                    continue
                f_la83, f_lo83 = _field(names, "GIS_LAT83", "LAT83"), _field(names, "GIS_LONG83", "LONG83", "LON83")
                f_la27, f_lo27 = _field(names, "GIS_LAT27", "LAT27"), _field(names, "GIS_LONG27", "LONG27", "LON27")
                cc = re.search(r"(\d{3})", base)
                for x, y, rec in pts:
                    a = rec.get(f_api, "").split(".")[0].strip()
                    if len(a) == 5 and cc:
                        a = cc.group(1) + a
                    if len(a) != 8 or not a.isdigit():
                        continue
                    try:
                        if f_la83 and float(rec.get(f_la83) or 0):
                            ll = (float(rec[f_la83]), float(rec[f_lo83]))          # NAD83 ~ WGS84 (<1 m)
                        elif f_la27 and float(rec.get(f_la27) or 0):
                            ll = nad27_to_wgs84(float(rec[f_la27]), float(rec[f_lo27]))
                        else:
                            ll = nad27_to_wgs84(y, x)                               # RRC layers are NAD27 lon/lat
                    except ValueError:
                        continue
                    if not (25 < ll[0] < 37 and -107 < ll[1] < -93):
                        continue
                    d = out.setdefault(a, {})
                    if kind == "b":
                        d.setdefault("b", []).append(ll)
                    else:
                        d.setdefault("s", ll)
    return out


def fill(store, locs):
    n = 0
    for api8, key in missing(store).items():
        loc = locs.get(api8)
        if not loc:
            continue
        p = store[key]
        s = loc.get("s") or (loc.get("b") or [None])[0]
        if not s:
            continue
        p["lat"], p["lon"] = round(s[0], 6), round(s[1], 6)
        p["loc_source"] = "rrc_map"
        if loc.get("b"):
            far = max(loc["b"], key=lambda q: (q[0] - s[0]) ** 2 + (q[1] - s[1]) ** 2)
            if far != s:
                p["bhl_lat"], p["bhl_lon"] = round(far[0], 6), round(far[1], 6)
        n += 1
    return n


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--store", default="data/permits.json")
    ap.add_argument("--out", default="docs/data")
    ap.add_argument("--zips", nargs="*", help="already-downloaded county well-layer zips")
    ap.add_argument("--dl", default="downloads/wells")
    ap.add_argument("--keep-days", type=int, default=1095)
    a = ap.parse_args()
    with open(a.store) as fh:
        store = json.load(fh)
    need = missing(store)
    print(f"{len(need)} permits missing coordinates")
    if not need:
        return 0
    zips = a.zips if a.zips else download_counties({k[:3] for k in need}, a.dl)
    locs = read_layers(zips)
    n = fill(store, locs)
    with open(a.store, "w") as fh:
        json.dump(store, fh, separators=(",", ":"), sort_keys=True)
    meta = export(store, a.out, a.keep_days)
    print(f"filled {n} of {len(need)} from the RRC well map; app file has {meta['count']} wells")
    return 0


if __name__ == "__main__":
    sys.exit(main())
