"""One-off probe: list RRC shares, download a Midland County (329) sample from each,
and dump field names + sample records. Output -> probe/report.txt"""
import os, sys, re, zipfile, glob, json, tempfile, traceback
sys.path.insert(0, os.path.dirname(__file__))
from playwright.sync_api import sync_playwright

SHARES = {
    "well_layers": "https://mft.rrc.texas.gov/link/d551fb20-442e-4b67-84fa-ac3f23ecabb4",
    "api_dbf": "https://mft.rrc.texas.gov/link/1eb94d66-461d-4114-93f7-b4bc04a70674",
    "api_ascii": "https://mft.rrc.texas.gov/link/701db9a3-32b5-488d-812b-cd6ff7d0fe85",
    "wellbore_query": "https://mft.rrc.texas.gov/link/650649b7-e019-4d77-a8e0-d118d6455381",
}
OUT = "probe"; os.makedirs(OUT, exist_ok=True)
rep = open(os.path.join(OUT, "report.txt"), "w")
def log(*a):
    print(*a); print(*a, file=rep); rep.flush()

def dump_dbf(path, n=6):
    import struct
    with open(path, "rb") as f:
        hdr = f.read(32); nrec, hlen, rlen = struct.unpack("<IHH", hdr[4:12])
        fields = []
        while True:
            d = f.read(32)
            if d[0] == 0x0D: break
            fields.append((d[:11].split(b"\0")[0].decode("latin1"), chr(d[11]), d[16]))
        f.seek(hlen)
        log(f"  DBF {os.path.basename(path)} records={nrec} fields={[(a, b, c) for a, b, c in fields]}")
        for i in range(min(n, nrec)):
            r = f.read(rlen); pos = 1; row = {}
            for name, t, ln in fields:
                row[name] = r[pos:pos + ln].decode("latin1").strip(); pos += ln
            log("   ", json.dumps(row)[:600])

def inspect(path):
    log(f" file {os.path.basename(path)} {os.path.getsize(path)} bytes")
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as z:
            for i in z.infolist()[:40]: log(f"   zip: {i.filename} {i.file_size}")
            td = tempfile.mkdtemp(); z.extractall(td)
        for dbf in glob.glob(td + "/**/*.dbf", recursive=True) + glob.glob(td + "/**/*.DBF", recursive=True):
            try: dump_dbf(dbf)
            except Exception as e: log("   dbf err", e)
        for t in (glob.glob(td + "/**/*.txt", recursive=True) + glob.glob(td + "/**/*.dat", recursive=True) + glob.glob(td + "/**/*.csv", recursive=True))[:3]:
            with open(t, "rb") as f: head = f.read(1500)
            log(f"   head {os.path.basename(t)}: {head!r}")
    else:
        with open(path, "rb") as f: head = f.read(1500)
        log(f"   head: {head!r}")

with sync_playwright() as p:
    b = p.chromium.launch()
    for name, url in SHARES.items():
        log(f"\n=== {name} {url}")
        try:
            page = b.new_page(accept_downloads=True)
            page.goto(url, wait_until="networkidle", timeout=120_000)
            rows = page.locator("tr").all()
            texts = [r.inner_text().replace("\t", " | ").replace("\n", " ") for r in rows]
            log(f" {len(texts)} rows")
            for t in texts[:15]: log("  ", t[:200])
            if len(texts) > 15: log("   ...", texts[-3:])
            links = [(a.inner_text().strip(), a) for a in page.locator("a").all()]
            files = [(t, a) for t, a in links if re.search(r"\.(zip|dbf|txt|dat|csv|gz|ebc|asc)$", t, re.I)]
            log(f" {len(files)} file links; first: {[t for t, _ in files[:8]]}")
            pick = [x for x in files if re.search(r"(?<!\d)329(?!\d)", x[0])] or [x for x in files if 50_000 < 0 or True][:1]
            # avoid giant files: prefer midland sample, else smallest-looking first link
            if pick:
                t, a = pick[0]
                log(f" downloading {t}")
                with page.expect_download(timeout=900_000) as dl:
                    a.click()
                path = os.path.join(OUT, name + "__" + dl.value.suggested_filename)
                dl.value.save_as(path)
                inspect(path)
                if os.path.getsize(path) > 40_000_000: os.remove(path)
            page.close()
        except Exception:
            log(traceback.format_exc()[-1500:])
    b.close()
for f in glob.glob(OUT + "/*"):
    if not f.endswith("report.txt") and os.path.getsize(f) > 5_000_000: os.remove(f)
