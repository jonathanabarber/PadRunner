#!/usr/bin/env python3
"""Parse the Texas RRC "Drilling Permit Master and Trailer - Daily File (Includes
Latitudes and Longitudes)" and keep a running database of drilling permits.

Usage:
    python ingest/rrc_ingest.py --input downloads/daily.zip
    python ingest/rrc_ingest.py --input file1.dat --input file2.dat --keep-days 730

Inputs can be .zip archives or the raw fixed-width text files (510-byte records,
record type in the first two characters). Layout: RRC manual OGA049M.

Outputs:
    data/permits.json        full store (kept in the repo so "first seen" dates survive)
    docs/data/wells.json     compact file the phone app downloads
    docs/data/meta.json      when the data was last updated + counts
"""
import argparse
import datetime as dt
import json
import os
import re
import sys
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from geo import nad27_to_wgs84          # noqa: E402
from tx_counties import COUNTIES        # noqa: E402

REC_LEN = 510
TODAY = dt.datetime.now(dt.timezone(dt.timedelta(hours=-6))).date()  # Central time

# RRC internal district code -> district as people say it
DISTRICTS = {"01": "01", "02": "02", "03": "03", "04": "04", "05": "05", "06": "06",
             "07": "6E", "08": "7B", "09": "7C", "10": "08", "11": "8A", "12": "8B",
             "13": "09", "14": "10"}

WELL_TYPES = {"Orphan": "Orphan", "B": "Oil & Gas", "C": "Cathodic", "G": "Gas", "I": "Injection", "O": "Oil",
              "R": "Storage", "S": "Service", "T": "Exploratory test", "V": "Water supply"}


# ----------------------------------------------------------------- helpers
def f(line, start, length):
    """Field by 1-based start position, as printed in the RRC manual."""
    return line[start - 1:start - 1 + length]


def txt(line, start, length):
    return " ".join(f(line, start, length).split())


def num(line, start, length, decimals=0):
    s = f(line, start, length).strip()
    if not s.isdigit():
        return None
    v = int(s)
    return v / (10 ** decimals) if decimals else v


def date(line, start):
    s = f(line, start, 8).strip()
    if len(s) != 8 or not s.isdigit() or s == "00000000":
        return None
    try:
        return dt.date(int(s[:4]), int(s[4:6]), int(s[6:8])).isoformat()
    except ValueError:
        return None


def iter_lines(path):
    """Yield fixed-width records from a .zip or a text file."""
    def from_bytes(raw):
        text = raw.decode("latin-1")
        if "\n" in text:
            # split on \n only: the RRC file contains \x85 bytes, which
            # str.splitlines() would treat as line breaks and corrupt records
            for ln in text.split("\n"):
                ln = ln.rstrip("\r")
                if ln.strip():
                    yield ln.ljust(REC_LEN)
        else:  # no line breaks: pure fixed-length records
            for i in range(0, len(text), REC_LEN):
                chunk = text[i:i + REC_LEN]
                if chunk.strip():
                    yield chunk.ljust(REC_LEN)

    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as z:
            for name in z.namelist():
                if not name.endswith("/"):
                    yield from from_bytes(z.read(name))
    else:
        with open(path, "rb") as fh:
            yield from from_bytes(fh.read())


def pick_api(line, county_code):
    """API field is documented at 505 (8 digits) but that overruns a 510-byte
    record; accept whichever nearby slice looks like county(3) + unique(5)."""
    for start in (505, 503, 502, 504):
        s = f(line, start, 8)
        if s.isdigit() and s != "00000000":
            cc = s[:3]
            if cc in COUNTIES and (county_code is None or cc == county_code):
                return f"42-{cc}-{s[3:]}"
    return None


COORD_RE = re.compile(r"-?\d{1,3}\.\d+")


def parse_coords(line):
    """Records 14/15. The real daily file writes decimal text, e.g.
    '14: -102.3297574  32.3899619' (longitude, latitude, NAD27). Older docs show
    fixed 9(5)V9(7) numbers; handle both and tolerate order/sign."""
    vals = [abs(float(v)) for v in COORD_RE.findall(line[2:60])]
    if len(vals) < 2:
        a, b = num(line, 3, 12, 7), num(line, 15, 12, 7)
        vals = [abs(a), abs(b)] if a and b else []
    lat = next((v for v in vals if 25 <= v <= 37), None)
    lon = next((v for v in vals if 93 <= v <= 107), None)
    if lat is None or lon is None:
        return None
    return nad27_to_wgs84(lat, -lon)


# ----------------------------------------------------------------- parsing
def parse(paths):
    permits, cur = [], None
    for path in paths:
        for line in iter_lines(path):
            rid = line[:2]
            if rid == "01":
                if cur:
                    permits.append(cur)
                cc = f(line, 12, 3)
                cur = {
                    "status_no": f(line, 3, 7).strip(),
                    "seq": num(line, 10, 2) or 0,
                    "county_code": cc,
                    "lease": txt(line, 15, 32),
                    "district": DISTRICTS.get(f(line, 47, 2), f(line, 47, 2).strip()),
                    "operator_no": f(line, 49, 6).strip(),
                    "received": date(line, 59),
                    "operator": txt(line, 67, 32),
                    "app_status": f(line, 101, 1).strip(),
                    "permit_no": (f(line, 113, 7).strip().lstrip("0") or None),
                    "issued": date(line, 120),
                    "withdrawn": date(line, 128),
                    "well_no": txt(line, 157, 6),
                }
            elif cur is None:
                continue
            elif rid == "02":
                # The manual's 02 layout is 2 columns off from the real file.
                # Detect: in the real file cols 3-9 repeat the root's status/permit number.
                sh = -2 if f(line, 3, 7).strip() in (cur["status_no"], f"{cur.get('permit_no') or ''}".zfill(7)) else 0
                if sh:
                    line = " " * -sh + line      # pad so the manual's positions line up
                cc = f(line, 14, 3)
                upd = {
                    "permit_no": f(line, 5, 7).strip().lstrip("0") or cur.get("permit_no"),
                    "county_code": cc if cc in COUNTIES else cur["county_code"],
                    "lease": txt(line, 17, 32) or cur["lease"],
                    "well_no": txt(line, 51, 6) or cur["well_no"],
                    "td": num(line, 57, 5),
                    "app_type": f(line, 68, 2).strip(),
                    "issued": date(line, 132) or cur.get("issued"),
                    "amended": date(line, 140),
                    "spud": date(line, 156),
                    "surface_casing": date(line, 164),
                    "well_status": f(line, 172, 1).strip(),
                    "expires": date(line, 181),
                    "cancelled": date(line, 189) or (f(line, 482, 1).strip() in ("P", "F") or None),
                    "directional": f(line, 484, 1) == "Y",
                    "sidetrack": f(line, 485, 1) == "Y",
                    "horizontal": f(line, 496, 1) == "Y",
                }
                if f(line, 245, 1) == "N":
                    sec, blk = txt(line, 246, 8), txt(line, 254, 10)
                    survey, abst = txt(line, 264, 55), txt(line, 319, 6)
                    parts = [f"Sec {sec}" if sec else "", f"Blk {blk}" if blk else "",
                             survey, f"A-{abst}" if abst else ""]
                    upd["survey"] = ", ".join(p for p in parts if p)
                else:
                    upd["survey"] = txt(line, 246, 52)
                miles, direc, city = num(line, 336, 6, 2), txt(line, 342, 6), txt(line, 348, 13)
                if city:
                    upd["nearest_town"] = (f"{miles:g} mi {direc} of {city.title()}"
                                           if miles else city.title())
                upd["api"] = pick_api(line, upd["county_code"])
                cur.update(upd)
            elif rid == "03":
                cur.setdefault("field_no", f(line, 3, 8).strip())
                code = f(line, 11, 1).strip()
                if code and "well_type" not in cur:
                    cur["well_type"] = code
            elif rid == "14":
                c = parse_coords(line)
                if c:
                    cur["lat"], cur["lon"] = round(c[0], 6), round(c[1], 6)
            elif rid == "15":
                c = parse_coords(line)
                if c:  # keep the last bottom-hole point (end of lateral)
                    cur["bhl_lat"], cur["bhl_lon"] = round(c[0], 6), round(c[1], 6)
    if cur:
        permits.append(cur)
    for p in permits:
        p["county"] = COUNTIES.get(p.get("county_code"), "")
    return permits


# ----------------------------------------------------------------- store
def merge(store, permits, seen_date):
    added = updated = 0
    for p in permits:
        key = p["status_no"]
        if not key:
            continue
        old = store.get(key)
        if old is None:
            p["first_seen"] = seen_date
            store[key] = p
            added += 1
        elif p.get("seq", 0) >= old.get("seq", 0):
            p["first_seen"] = old.get("first_seen", seen_date)
            for k in ("lat", "lon", "bhl_lat", "bhl_lon", "api"):   # don't lose data
                if p.get(k) is None and old.get(k) is not None:
                    p[k] = old[k]
            if p != old:
                updated += 1
            store[key] = p
    return added, updated


FIELDS = ["id", "api", "lease", "well_no", "operator", "county", "district", "issued",
          "spud", "td", "type", "horiz", "lat", "lon", "blat", "blon", "first_seen",
          "town", "survey", "status_no", "field_no", "expires", "amended", "orphan"]


def export(store, out_dir, keep_days):
    cutoff = (TODAY - dt.timedelta(days=keep_days)).isoformat()
    rows = []
    for p in store.values():
        if p.get("cancelled") or p.get("withdrawn"):
            continue          # wells without coordinates are kept: still searchable/listed
        ref = max(filter(None, [p.get("issued"), p.get("amended")]), default=None) or p.get("received") or p.get("first_seen")
        if not p.get("orphan") and ref and ref < cutoff and (p.get("spud") or "") < cutoff:
            continue
        rows.append([
            p.get("permit_no") or p["status_no"], p.get("api"), p.get("lease"), p.get("well_no"),
            p.get("operator"), p.get("county"), p.get("district"), p.get("issued"),
            p.get("spud"), p.get("td"), WELL_TYPES.get(p.get("well_type", ""), p.get("well_type")),
            1 if p.get("horizontal") else 0, p.get("lat"), p.get("lon"), p.get("bhl_lat"), p.get("bhl_lon"),
            p.get("first_seen"), p.get("nearest_town"), p.get("survey"), p["status_no"],
            p.get("field_no"), p.get("expires"), p.get("amended"), 1 if p.get("orphan") else 0,
        ])
    rows.sort(key=lambda r: (r[7] or r[16] or ""), reverse=True)
    os.makedirs(out_dir, exist_ok=True)
    now = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    with open(os.path.join(out_dir, "wells.json"), "w") as fh:
        json.dump({"generated": now, "state": "TX", "fields": FIELDS, "rows": rows},
                  fh, separators=(",", ":"))
    week = (TODAY - dt.timedelta(days=7)).isoformat()
    meta = {"generated": now, "count": len(rows), "with_gps": sum(1 for r in rows if r[12] is not None),
            "new_7d": sum(1 for r in rows if (r[7] or "") >= week),
            "spudded_7d": sum(1 for r in rows if (r[8] or "") >= week)}
    with open(os.path.join(out_dir, "meta.json"), "w") as fh:
        json.dump(meta, fh, indent=1)
    return meta


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--input", action="append", required=True, help="RRC daily file (.zip or text)")
    ap.add_argument("--store", default="data/permits.json")
    ap.add_argument("--out", default="docs/data")
    ap.add_argument("--keep-days", type=int, default=1095,
                    help="drop permits issued (and spudded) longer ago than this; permits last 2 years")
    ap.add_argument("--since-days", type=int, default=0,
                    help="only load permits issued/amended/spudded within this many days")
    a = ap.parse_args(argv)

    store = {}
    if os.path.exists(a.store):
        with open(a.store) as fh:
            store = json.load(fh)
    permits = parse(a.input)
    if a.since_days:   # big backfill files: keep only recent permits (store stays small)
        cut = (TODAY - dt.timedelta(days=a.since_days)).isoformat()
        def ref(p):
            return max(filter(None, [p.get("issued"), p.get("amended"), p.get("spud"), p.get("received")]), default="")
        before = len(permits)
        permits = [p for p in permits if ref(p) >= cut and not p.get("cancelled") and not p.get("withdrawn")]
        print(f"kept {len(permits)} of {before} permits dated after {cut}")
    with_coords = sum(1 for p in permits if p.get("lat") is not None)
    added, updated = merge(store, permits, TODAY.isoformat())
    os.makedirs(os.path.dirname(a.store) or ".", exist_ok=True)
    with open(a.store, "w") as fh:
        json.dump(store, fh, separators=(",", ":"), sort_keys=True)
    meta = export(store, a.out, a.keep_days)
    print(f"parsed {len(permits)} permits ({with_coords} with coordinates); "
          f"{added} new, {updated} updated; app file has {meta['count']} wells, "
          f"{meta['new_7d']} issued in the last 7 days")
    if permits and with_coords == 0:
        print("WARNING: no coordinates found - the file layout may have changed", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
