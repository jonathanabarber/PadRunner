"""PadRunner laptop helper: download the RRC daily drilling-permit file from your home
internet (the RRC blocks cloud servers) and upload it to GitHub, where the update runs.

Run by Windows Task Scheduler every night (see setup.ps1). Needs token.txt next to it.
"""
import base64, datetime as dt, json, os, sys, traceback, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = "jonathanabarber/PadRunner"
LOG = os.path.join(HERE, "sync_log.txt")
sys.path.insert(0, os.path.join(HERE, "..", "ingest"))


def log(msg):
    line = f"{dt.datetime.now():%Y-%m-%d %H:%M:%S}  {msg}"
    print(line)
    with open(LOG, "a", encoding="utf8") as fh:
        fh.write(line + "\n")


def upload(path, token):
    name = os.path.basename(path)
    with open(path, "rb") as fh:
        content = base64.b64encode(fh.read()).decode()
    body = json.dumps({"message": f"RRC file from laptop {dt.date.today()}",
                       "content": content}).encode()
    req = urllib.request.Request(f"https://api.github.com/repos/{REPO}/contents/incoming/{name}",
                                 data=body, method="PUT",
                                 headers={"Authorization": f"Bearer {token}",
                                          "Accept": "application/vnd.github+json",
                                          "User-Agent": "padrunner-laptop"})
    with urllib.request.urlopen(req, timeout=300) as r:
        return r.status


def main():
    token_file = os.path.join(HERE, "token.txt")
    if not os.path.exists(token_file):
        log("ERROR: token.txt is missing (see README)."); return 1
    token = open(token_file).read().strip()
    out = os.path.join(HERE, "downloads", f"{dt.date.today()}")
    os.makedirs(out, exist_ok=True)
    import rrc_download
    files = rrc_download.browser_download(rrc_download.DAILY_LINK, out)
    if not files:
        log(f"ERROR: couldn't find the file on the RRC page. Screenshot saved in {out}"); return 2
    for f in files:
        size = os.path.getsize(f)
        if size < 10000:
            log(f"ERROR: {f} is only {size} bytes, not uploading"); return 3
        status = upload(f, token)
        log(f"uploaded {os.path.basename(f)} ({size // 1024} KB) -> GitHub {status}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        log("ERROR: " + traceback.format_exc().replace("\n", " | ")); sys.exit(9)
