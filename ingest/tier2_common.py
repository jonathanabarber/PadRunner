"""Small helpers shared by the Tier 2 state converters."""
import datetime as dt, hashlib, json, re, sys

def clean(v):
    s = " ".join(str(v).split()) if v is not None else ""
    return "" if s.lower() in ("null", "none", "n/a") else s

def ms_day(ms):
    """Epoch ms (any time of day) -> 'YYYY-MM-DD'; '' if missing or not a believable date."""
    if not isinstance(ms, (int, float)): return ""
    try: d = (dt.datetime(1970, 1, 1) + dt.timedelta(milliseconds=ms, hours=12)).date()
    except (OverflowError, ValueError): return ""
    return d.isoformat() if 1880 < d.year and d <= dt.date.today() + dt.timedelta(days=31) else ""

def mdy(s):
    m = re.match(r"\s*(\d{1,2})/(\d{1,2})/(\d{4})", str(s or ""))
    if not m: return ""
    y, mo, d = int(m[3]), int(m[1]), int(m[2])
    v = f"{y:04d}-{mo:02d}-{d:02d}"
    return v if 1880 < y and 1 <= mo <= 12 and 1 <= d <= 31 and v <= (dt.date.today() + dt.timedelta(days=31)).isoformat() else ""

def depth(*vals):
    for v in vals:
        try: n = int(float(v))
        except (TypeError, ValueError): continue
        if 0 < n < 40000: return str(n)
    return ""

def split_name(name):
    m = re.match(r"(.*\S)\s+(\S*\d\S*)$", name)
    return (m[1], m[2]) if m else (name, "")

def api10(digits, state_code):
    d = re.sub(r"\D", "", digits or "")
    if len(d) < 10 or not d.startswith(state_code) or not d[2:].strip("0"): return None
    return f"{d[:2]}-{d[2:5]}-{d[5:10]}"

def write_meta(out, state, name, updated=None, hash_src=None):
    """updated given -> use it; else keep the old time unless the data hash changed."""
    try: old = json.load(open(out + ".meta.json"))
    except Exception: old = {}
    meta = {"state": state, "name": name}
    if updated: meta["updated"] = updated
    else:
        h = hashlib.sha1(hash_src.encode()).hexdigest()
        meta["updated"] = old["updated"] if old.get("hash") == h and old.get("updated") else dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes")
        meta["hash"] = h
    json.dump(meta, open(out + ".meta.json", "w"))
    return meta
