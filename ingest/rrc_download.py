#!/usr/bin/env python3
"""Download the RRC daily drilling-permit file.

The RRC hosts its data sets on a GoAnywhere file-sharing site (mft.rrc.texas.gov).
The share page is interactive, so we drive a headless browser (Playwright) to
click the file and save the download.

Usage:
    python ingest/rrc_download.py --out downloads
Prints the path(s) of the downloaded file(s).
"""
import argparse
import os
import re
import sys
import urllib.request

# "Drilling Permit Master and Trailer - Daily File (Includes Latitudes and Longitudes)"
DAILY_LINK = "https://mft.rrc.texas.gov/link/5f07cc72-2e79-4df8-ade1-9aeb792e03fc"
FILE_RE = re.compile(r"\.(zip|dat|txt|gz|asc)\s*$", re.I)


def try_direct(url, out_dir):
    """If the link ever serves the file directly, skip the browser."""
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        ctype = r.headers.get("Content-Type", "")
        if "html" in ctype:
            return None
        name = (r.headers.get_filename() or "rrc_daily.bin")
        path = os.path.join(out_dir, os.path.basename(name))
        with open(path, "wb") as fh:
            fh.write(r.read())
        return [path]


def browser_download(url, out_dir):
    from playwright.sync_api import sync_playwright
    saved = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(accept_downloads=True)
        page.goto(url, wait_until="networkidle", timeout=120_000)
        links = [a for a in page.locator("a").all() if FILE_RE.search(a.inner_text() or "")]
        if not links:
            # Some GoAnywhere shares: tick "select all", then press Download.
            boxes = page.locator("input[type=checkbox]")
            if boxes.count():
                boxes.first.check()
            links = [page.get_by_role("button", name=re.compile("download", re.I)).first,
                     page.get_by_role("link", name=re.compile("download", re.I)).first]
        for link in links:
            try:
                with page.expect_download(timeout=300_000) as dl:
                    link.click()
                d = dl.value
                path = os.path.join(out_dir, d.suggested_filename)
                d.save_as(path)
                saved.append(path)
            except Exception as e:  # try the next candidate
                print(f"skip: {e}", file=sys.stderr)
            if saved:
                break
        if not saved:
            page.screenshot(path=os.path.join(out_dir, "rrc_page.png"), full_page=True)
            with open(os.path.join(out_dir, "rrc_page.html"), "w") as fh:
                fh.write(page.content())
        browser.close()
    return saved


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="downloads")
    ap.add_argument("--url", default=DAILY_LINK)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    files = None
    try:
        files = try_direct(a.url, a.out)
    except Exception as e:
        print(f"direct download failed ({e}); using browser", file=sys.stderr)
    if not files:
        files = browser_download(a.url, a.out)
    if not files:
        print("Could not find the file on the RRC page. Saved rrc_page.png/html for debugging.",
              file=sys.stderr)
        return 1
    print("\n".join(files))
    return 0


if __name__ == "__main__":
    sys.exit(main())
