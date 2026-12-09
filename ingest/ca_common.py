"""Helpers shared by the Canadian province converters (AB, SK, BC, MB).

Canadian wells have no API number. Each province keeps its own well id (UWI, licence or well authorization number),
which goes in the table's "api" column whole. Provinces have no counties, so wells are grouped into areas:
3 x 3 township blocks of the Dominion Land Survey, NTS map sheets in BC, or rural municipalities in Saskatchewan."""
import re

FT_PER_M = 3.28084
BLOCK = 3   # townships / ranges per area block (about 29 km square)

def feet(v):
    """metres (number or '472.70 mkb') -> whole feet as text; '' if missing."""
    m = re.search(r"\d+(?:\.\d+)?", str(v or ""))
    if not m: return ""
    n = float(m[0]) * FT_PER_M
    return str(int(round(n))) if 0 < n < 40000 else ""

DLS_RE = re.compile(r"([A-Z\d]{1,2})-(\d{1,2})-(\d{1,3})-(\d{1,2})\s*W\s*(\d)")

def dls(loc, default_mer=None):
    """'08-09-051-25W4', '01-35-06-23 W1', '100/06-21-045-05W5/00' -> (lsd, sec, twp, rge, mer) as ints or None.
    default_mer: meridian to assume when the location leaves it off (BC writes '04-27-079-15')."""
    s = str(loc or "").upper()
    m = DLS_RE.search(s)
    if not m and default_mer:
        m2 = re.search(r"([A-Z\d]{1,2})-(\d{1,2})-(\d{1,3})-(\d{1,2})(?!\d)", s)
        if m2: m = list(m2.groups()) + [str(default_mer)]; m = [None] + m
    if not m: return None
    lsd = int(m[1]) if m[1].isdigit() else 0
    sec, twp, rge, mer = int(m[2]), int(m[3]), int(m[4]), int(m[5])
    if not (1 <= sec <= 36 and 1 <= twp <= 130 and 1 <= rge <= 34 and 1 <= mer <= 6): return None
    return lsd, sec, twp, rge, mer

def area_dls(loc, default_mer=None):
    """-> (code, name) for the township block holding a DLS location, or None."""
    d = dls(loc, default_mer)
    if not d: return None
    _, _, twp, rge, mer = d
    tb, rb = (twp - 1) // BLOCK, (rge - 1) // BLOCK
    return (f"{mer}{tb:02d}{rb:02d}",
            f"Twp {tb * BLOCK + 1}-{tb * BLOCK + BLOCK} Rge {rb * BLOCK + 1}-{rb * BLOCK + BLOCK} W{mer}")

NTS_RE = re.compile(r"(\d{2,3})-?\s*([A-P])-?\s*(\d{1,2})")

def area_nts(loc):
    """BC NTS location 'D- 080-H/092-G-03' -> ('N092G03', 'NTS 92-G-03'), or None."""
    s = str(loc or "").upper()
    part = s.split("/", 1)[1] if "/" in s else s
    m = NTS_RE.search(part)
    if not m: return None
    blk, letter, sheet = int(m[1]), m[2], int(m[3])
    if not (1 <= sheet <= 16): return None
    return f"N{blk:03d}{letter}{sheet:02d}", f"NTS {blk}-{letter}-{sheet:02d}"

def area_grid(la, lo):
    """Fallback when a well has no usable legal location: a 0.25 x 0.5 degree cell."""
    i, j = int((la - 40) * 4), int((-lo - 80) * 2)
    return f"G{i:03d}{j:03d}", f"Area {la:.1f}, {lo:.1f}"

def area(loc, la, lo, default_mer=None):
    return area_dls(loc, default_mer) or area_nts(loc) or area_grid(la, lo)

def fill_area_names(rows):
    """Every row of one area gets the same name (the first seen)."""
    names = {}
    for r in rows: names.setdefault(r["county_code"], r["county"])
    for r in rows: r["county"] = names[r["county_code"]]

def uwi_sk(s):
    """'SK-WI-199060105005W200' -> '199/06-01-050-05W2/00' (standard Canadian UWI display); '' if not that form."""
    m = re.fullmatch(r"(?:SK-WI-)?(\d)([A-Z\d]{2})(\d{2})(\d{2})(\d{3})(\d{2})(W\d)(\d{2})", (s or "").strip().upper())
    return f"{m[1]}{m[2]}/{m[3]}-{m[4]}-{m[5]}-{m[6]}{m[7]}/{m[8]}" if m else ""

def uwi_ab(s):
    """ST37 '00/08-09-051-25W4/0' -> '100/08-09-051-25W4/00'; '' if not that form."""
    m = re.fullmatch(r"([A-Z\d]{2})/(\d{2}-\d{2}-\d{3}-\d{2}W\d)/(\d)", (s or "").strip().upper())
    return f"1{m[1]}/{m[2]}/0{m[3]}" if m else ""

def http_date(s):
    """HTTP Last-Modified ('Thu, 03 Dec 2026 13:13:55 GMT') -> ISO time in UTC, or None."""
    import datetime as dt
    try: return dt.datetime.strptime((s or "").strip(), "%a, %d %b %Y %H:%M:%S %Z").replace(tzinfo=dt.timezone.utc).isoformat(timespec="minutes")
    except ValueError: return None
