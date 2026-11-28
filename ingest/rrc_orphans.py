#!/usr/bin/env python3
"""Add Texas orphan wells (RRC "Orphan Wells with Delinquent P-5 Greater Than 12
Months", monthly Excel in a zip) to the well database so the app can show them red.

Usage (after rrc_ingest.py, before rrc_locations.py so they get coordinates):
    python ingest/rrc_orphans.py                 # find this month's file on the RRC page
    python ingest/rrc_orphans.py --file list.zip # or use a file you downloaded
Wells that drop off the list (plugged or taken over) are removed on the next run.
"""
import argparse
import datetime as dt
import io
import json
import os
import re
import sys
import urllib.request
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rrc_ingest import export, TODAY            # noqa: E402
from tx_counties import COUNTIES                # noqa: E402

PAGE = "https://www.rrc.texas.gov/oil-and-gas/research-and-statistics/well-information/orphan-wells-12-months/"
UA = {"User-Agent": "Mozilla/5.0 (well-finder data job)"}
NAME_TO_CODE = {v.upper(): k for k, v in COUNTIES.items()}


def find_download():
    html = urllib.request.urlopen(urllib.request.Request(PAGE, headers=UA), timeout=60).read().decode("utf8", "replace")
    m = re.findall(r'href="([^"]*orphan[^"]*\.(?:zip|xlsx?))"', html, re.I)
    if not m:
        raise SystemExit("No orphan-well download link found on the RRC page")
    url = m[0]
    return url if url.startswith("http") else "https://www.rrc.texas.gov" + url


def read_rows(raw):
    """Yield rows (lists) from the xlsx inside the zip (or a bare xlsx/csv)."""
    import openpyxl
    if zipfile.is_zipfile(io.BytesIO(raw)):
        z = zipfile.ZipFile(io.BytesIO(raw))
        names = [n for n in z.namelist() if n.lower().endswith((".xlsx", ".xlsm"))]
        if names and not any(n.startswith("xl/") for n in z.namelist()):   # a zip that contains an xlsx
            raw = z.read(names[0])
    wb = openpyxl.load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
    for row in wb.worksheets[0].iter_rows(values_only=True):
        yield ["" if c is None else str(c).strip() for c in row]


def col(header, *keys):
    for k in keys:
        for i, h in enumerate(header):
            if k in h:
                return i
    return None


def parse(raw):
    rows = read_rows(raw)
    header = None
    out = {}
    for r in rows:
        if header is None:
            up = [c.upper() for c in r]
            if any("API" in c for c in up):
                header = up
                c_api = col(header, "API")
                c_op = col(header, "OPERATOR NAME", "OPERATOR")
                c_lease = col(header, "LEASE NAME", "LEASE")
                c_well = col(header, "WELL NO", "WELL #", "WELL NUMBER")
                c_cty = col(header, "COUNTY")
                c_dist = col(header, "DISTRICT", "DIST")
                c_type = col(header, "WELL TYPE", "TYPE")
                c_field = col(header, "FIELD NAME", "FIELD")
                c_shut = col(header, "SHUT", "INACTIVE", "DATE")
            continue
        get = lambda i: r[i] if i is not None and i < len(r) else ""          # noqa: E731
        digits = re.sub(r"\D", "", get(c_api))
        if digits.startswith("42") and len(digits) == 10:
            digits = digits[2:]
        cty = get(c_cty).upper()
        if len(digits) == 5 and cty in NAME_TO_CODE:
            digits = NAME_TO_CODE[cty] + digits
        if len(digits) != 8 or digits[:3] not in COUNTIES:
            continue
        out[digits] = {"api": f"42-{digits[:3]}-{digits[3:]}", "operator": get(c_op), "lease": get(c_lease),
                       "well_no": get(c_well), "county": COUNTIES[digits[:3]], "county_code": digits[:3],
                       "district": get(c_dist), "type_text": get(c_type), "field": get(c_field), "inactive": get(c_shut)}
    if header is None:
        raise SystemExit("Orphan file has no header row with an API column")
    return out


def merge(store, orphans):
    seen = TODAY.isoformat()
    by_api = {p["api"].replace("-", "")[2:]: k for k, p in store.items() if p.get("api") and not k.startswith("O")}
    added = 0
    for api8, o in orphans.items():
        if api8 in by_api:                          # a permit we already track is now orphaned
            store[by_api[api8]]["orphan"] = True
            continue
        key = "O" + api8
        old = store.get(key, {})
        rec = {"status_no": key, "permit_no": None, "api": o["api"], "lease": o["lease"], "well_no": o["well_no"],
               "operator": o["operator"], "county": o["county"], "county_code": o["county_code"], "district": o["district"],
               "well_type": "Orphan", "type_text": o["type_text"], "orphan": True, "first_seen": old.get("first_seen", seen)}
        for k in ("lat", "lon", "bhl_lat", "bhl_lon", "loc_source"):
            if k in old:
                rec[k] = old[k]
        if not old:
            added += 1
        store[key] = rec
    gone = [k for k in store if k.startswith("O") and k[1:] not in orphans]
    for k in gone:
        del store[k]
    for k, p in store.items():
        if not k.startswith("O") and p.get("orphan") and p["api"].replace("-", "")[2:] not in orphans:
            p.pop("orphan", None)
    return added, len(gone)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--file")
    ap.add_argument("--store", default="data/permits.json")
    ap.add_argument("--out", default="docs/data")
    ap.add_argument("--keep-days", type=int, default=1095)
    a = ap.parse_args()
    if a.file:
        raw = open(a.file, "rb").read()
    else:
        url = find_download()
        print("downloading", url)
        raw = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300).read()
    orphans = parse(raw)
    with open(a.store) as fh:
        store = json.load(fh)
    added, removed = merge(store, orphans)
    with open(a.store, "w") as fh:
        json.dump(store, fh, separators=(",", ":"), sort_keys=True)
    meta = export(store, a.out, a.keep_days)
    print(f"{len(orphans)} orphan wells on the RRC list; {added} new, {removed} removed; app file has {meta['count']} wells")


if __name__ == "__main__":
    sys.exit(main())
