"""Probe Oklahoma OCC files -> probe_ok/report.txt"""
import csv, collections, sys, os, json
rep = open("probe_ok/report.txt", "w")
def log(*a): print(*a); print(*a, file=rep); rep.flush()
p = "probe_ok/rbdms-wells.csv"
if os.path.exists(p):
    log(f"=== rbdms-wells.csv {os.path.getsize(p)} bytes")
    with open(p, newline="", encoding="utf-8", errors="replace") as f:
        r = csv.DictReader(f); rows = list(r)
    log("rows", len(rows)); log("fields", r.fieldnames)
    for x in rows[:3]: log(json.dumps(x)[:1200])
    for x in rows[-2:]: log(json.dumps(x)[:1200])
    for k in r.fieldnames:
        c = collections.Counter(x.get(k, "") for x in rows)
        if 1 < len(c) <= 60: log(f"values {k}: {c.most_common(30)}")
    lat = [k for k in r.fieldnames if "lat" in k.lower()]; log("lat fields", lat)
    if lat: log("with lat", sum(1 for x in rows if (x.get(lat[0]) or "").strip() not in ("", "0")))
try:
    import openpyxl
    for name in ("ITD-wells-formations-base.xlsx", "ITD-wells-formations-daily.xlsx", "completions-wells-formations-daily.xlsx"):
        q = "probe_ok/" + name
        if not os.path.exists(q): continue
        wb = openpyxl.load_workbook(q, read_only=True); ws = wb.active
        it = ws.iter_rows(values_only=True); hdr = next(it); data = list(it)
        log(f"\n=== {name} {os.path.getsize(q)} bytes rows {len(data)}"); log("fields", hdr)
        for x in data[:3]: log(json.dumps([str(v) for v in x])[:1500])
except Exception as e:
    log("xlsx error", e)
