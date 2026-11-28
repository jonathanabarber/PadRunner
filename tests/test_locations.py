"""Builds a tiny fake RRC county well layer (surface + bottom shapefiles) and
checks that rrc_locations fills missing coordinates by API."""
import json, os, struct, subprocess, sys, tempfile, zipfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def write_layer(base, pts, fields):
    recs = b"".join(struct.pack(">ii", i + 1, 10) + struct.pack("<idd", 1, x, y) for i, (x, y, _) in enumerate(pts))
    hdr = struct.pack(">i", 9994) + b"\0" * 20 + struct.pack(">i", (100 + len(recs)) // 2) + struct.pack("<ii", 1000, 1) + b"\0" * 64
    open(base + ".shp", "wb").write(hdr + recs)
    rlen = 1 + sum(l for _, l in fields)
    h = struct.pack("<BBBBIHH", 3, 126, 1, 1, len(pts), 32 + 32 * len(fields) + 1, rlen) + b"\0" * 20
    for n, l in fields:
        h += n.encode().ljust(11, b"\0") + b"C" + b"\0" * 4 + bytes([l]) + b"\0" * 15
    h += b"\r"
    body = b"".join(b" " + b"".join(str(v).ljust(l)[:l].encode() for v, (_, l) in zip(vals, fields)) for _, _, vals in pts)
    open(base + ".dbf", "wb").write(h + body + b"\x1a")


with tempfile.TemporaryDirectory() as td:
    store = {"1": {"status_no": "1", "api": "42-329-41111", "lease": "A", "issued": "2026-11-20"},
             "2": {"status_no": "2", "api": "42-329-42222", "lease": "B", "issued": "2026-11-20"},
             "3": {"status_no": "3", "api": "42-329-49999", "lease": "C", "issued": "2026-11-20"}}
    sp = os.path.join(td, "permits.json"); json.dump(store, open(sp, "w"))
    F = [("API", 8), ("GIS_LAT83", 12), ("GIS_LONG83", 13)]
    write_layer(os.path.join(td, "well329s"), [(-102.1, 31.9, ["32941111", "31.9001", "-102.1002"]),
                                              (-102.2, 31.8, ["42222", "", ""])], F)
    write_layer(os.path.join(td, "well329b"), [(-102.1, 31.88, ["32941111", "31.8800", "-102.1000"])], F)
    zp = os.path.join(td, "well329.zip")
    with zipfile.ZipFile(zp, "w") as z:
        for e in ("s.shp", "s.dbf", "b.shp", "b.dbf"):
            z.write(os.path.join(td, "well329" + e), "well329" + e)
    r = subprocess.run([sys.executable, "ingest/rrc_locations.py", "--store", sp, "--out", os.path.join(td, "o"), "--zips", zp],
                       cwd=ROOT, capture_output=True, text=True)
    print(r.stdout, r.stderr)
    st = json.load(open(sp))
    a, b, c = st["1"], st["2"], st["3"]
    assert (a["lat"], a["lon"], a["bhl_lat"]) == (31.9001, -102.1002, 31.88), a
    assert abs(b["lat"] - 31.8) < 0.001 and abs(b["lon"] + 102.2) < 0.001, b     # from NAD27 geometry, 5-digit API
    assert "lat" not in c
    print("PASS location fill (NAD83 attrs, NAD27 geometry fallback, 5-digit API, bottom hole)")
