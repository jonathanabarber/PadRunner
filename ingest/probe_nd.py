"""Probe North Dakota DMR free GIS downloads: dump fields, counts, samples -> probe_nd/report.txt"""
import os, sys, zipfile, glob, json, collections, tempfile
sys.path.insert(0, os.path.dirname(__file__))
from shp_points import read_dbf
rep = open("probe_nd/report.txt", "w")
def log(*a): print(*a); print(*a, file=rep); rep.flush()
for z in sorted(glob.glob("probe_nd/*.zip")):
    log(f"\n=== {os.path.basename(z)} {os.path.getsize(z)} bytes")
    td = tempfile.mkdtemp()
    with zipfile.ZipFile(z) as zf:
        for i in zf.infolist(): log("  ", i.filename, i.file_size)
        zf.extractall(td)
    for dbf in glob.glob(td + "/**/*.dbf", recursive=True):
        names, rows = read_dbf(dbf); rows = [r for r in rows if r]
        log(f" DBF {os.path.basename(dbf)}: {len(rows)} records; fields: {names}")
        for r in rows[:4]: log("   ", json.dumps(r)[:900])
        for f in names:
            c = collections.Counter(r.get(f, "") for r in rows)
            if 1 < len(c) <= 40: log(f"   values {f}: {c.most_common(25)}")
    for prj in glob.glob(td + "/**/*.prj", recursive=True)[:1]:
        log("  prj:", open(prj).read()[:200])
