"""Download RRC statewide well data by county:
  well###.zip  (well layer shapefiles: GPS + well type)   share d551fb20
  api###.dbf   (Statewide API data: lease, operator, field, well no, dates)  share 1eb94d66
Usage: python ingest/rrc_allwells_download.py --out allwells_raw [--counties 329,431]
"""
import os, re, sys, time, argparse
from playwright.sync_api import sync_playwright

WELLS = "https://mft.rrc.texas.gov/link/d551fb20-442e-4b67-84fa-ac3f23ecabb4"
API = "https://mft.rrc.texas.gov/link/1eb94d66-461d-4114-93f7-b4bc04a70674"

def grab(page, url, pat, want, out, label):
    page.goto(url, wait_until="networkidle", timeout=180_000)
    links = {}
    for a in page.locator("a").all():
        t = a.inner_text().strip(); m = re.fullmatch(pat, t, re.I)
        if m: links[m.group(1)] = (t, a)
    todo = sorted(links) if not want else [c for c in want if c in links]
    print(f"{label}: {len(links)} files listed, fetching {len(todo)}", file=sys.stderr)
    got = 0
    for cc in todo:
        t, a = links[cc]; dest = os.path.join(out, t)
        if os.path.exists(dest) and os.path.getsize(dest) > 0: got += 1; continue
        for attempt in range(3):
            try:
                with page.expect_download(timeout=600_000) as dl:
                    a.click()
                dl.value.save_as(dest); got += 1; break
            except Exception as e:
                print(f"{t}: try {attempt + 1} failed: {e}", file=sys.stderr); time.sleep(10)
                page.goto(url, wait_until="networkidle", timeout=180_000)
                a = [x for x in page.locator("a").all() if x.inner_text().strip() == t][0]
    print(f"{label}: saved {got}/{len(todo)}", file=sys.stderr)
    return got, len(todo)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="allwells_raw")
    ap.add_argument("--counties", default="")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    want = [c.strip().zfill(3) for c in a.counties.split(",") if c.strip()]
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(accept_downloads=True)
        g1, n1 = grab(page, WELLS, r"well(\d{3})\.zip", want, a.out, "well layers")
        g2, n2 = grab(page, API, r"api(\d{3})\.dbf", want, a.out, "api data")
        b.close()
    if g1 < n1 * 0.95 or g2 < n2 * 0.95:
        sys.exit(f"too many failures: wells {g1}/{n1}, api {g2}/{n2}")

if __name__ == "__main__":
    main()
