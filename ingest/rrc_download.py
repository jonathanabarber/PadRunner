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

# "Drilling Permit Master and Trailer - Daily File (Includes Latitudes and Longitudes)"
DAILY_LINK = "https://mft.rrc.texas.gov/link/5f07cc72-2e79-4df8-ade1-9aeb792e03fc"
FILE_RE = re.compile(r"\.(zip|dat|txt|gz|asc)\s*$", re.I)


def reachable(url, tries=3, wait=45):
    """The RRC firewall often refuses cloud servers. Probe with curl (which got
    through when Python's TLS did not) and back off between tries."""
    import subprocess, time
    for i in range(tries):
        r = subprocess.run(["curl", "-sS", "--http1.1", "-o", "/dev/null", "-w", "%{http_code}",
                            "--max-time", "40", url], capture_output=True, text=True)
        code = r.stdout.strip()
        print(f"probe {i + 1}: {code or 'no answer'} {r.stderr.strip()[:120]}", file=sys.stderr)
        if code and code[0] in "23":
            return True
        time.sleep(wait)
    return False


def try_direct(url, out_dir):
    """If the link ever serves the file directly, skip the browser."""
    import subprocess
    path = os.path.join(out_dir, "rrc_direct.bin")
    r = subprocess.run(["curl", "-sS", "--http1.1", "-L", "-o", path, "-w", "%{content_type}",
                        "--max-time", "300", url], capture_output=True, text=True)
    if r.returncode != 0 or "html" in r.stdout or not os.path.getsize(path):
        os.path.exists(path) and os.remove(path)
        return None
    return [path]


SKIP_RE = re.compile(r"test|readme|layout|manual", re.I)
MIN_BYTES = 20_000


def browser_download(url, out_dir):
    """Open the RRC share page, list every file, download the real data file(s).
    Share folders can also hold small test/readme files; those are skipped."""
    from playwright.sync_api import sync_playwright
    saved = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(accept_downloads=True)
        page.goto(url, wait_until="networkidle", timeout=120_000)
        links = [(a.inner_text().strip(), a) for a in page.locator("a").all()
                 if FILE_RE.search(a.inner_text() or "")]
        print("files on page: " + ", ".join(t for t, _ in links), file=sys.stderr)
        cands = [(t, a) for t, a in links if not SKIP_RE.search(t)] or links
        if not cands:
            boxes = page.locator("input[type=checkbox]")
            if boxes.count():
                boxes.first.check()
            cands = [("download", page.get_by_role("button", name=re.compile("download", re.I)).first)]
        for name, link in cands:
            try:
                with page.expect_download(timeout=900_000) as dl:
                    link.click()
                d = dl.value
                path = os.path.join(out_dir, d.suggested_filename)
                d.save_as(path)
                size = os.path.getsize(path)
                print(f"downloaded {d.suggested_filename}: {size:,} bytes", file=sys.stderr)
                if size >= MIN_BYTES:
                    saved.append(path)
                else:
                    os.remove(path)
            except Exception as e:  # try the next candidate
                print(f"skip {name}: {e}", file=sys.stderr)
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
    if not reachable(a.url):
        print("RRC file server is not answering this server right now.", file=sys.stderr)
        return 3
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
