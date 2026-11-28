"""Minimal reader for point shapefiles (.shp + .dbf); no dependencies."""
import struct


def read_dbf(path):
    with open(path, "rb") as fh:
        d = fh.read()
    n, hlen, rlen = struct.unpack("<IHH", d[4:12])
    fields, pos = [], 32
    while d[pos] != 0x0D:
        name = d[pos:pos + 11].split(b"\0")[0].decode("latin-1")
        fields.append((name, chr(d[pos + 11]), d[pos + 16]))
        pos += 32
    rows = []
    for i in range(n):
        o = hlen + i * rlen
        rec = d[o:o + rlen]
        if rec[:1] == b"*":
            rows.append(None)          # deleted record (keep index aligned with .shp)
            continue
        row, p = {}, 1
        for name, _t, ln in fields:
            row[name] = rec[p:p + ln].decode("latin-1").strip()
            p += ln
        rows.append(row)
    return [f[0] for f in fields], rows


def read_points(shp_path):
    """Yield (x, y, attrs) for each point; returns [] if not a point layer."""
    with open(shp_path, "rb") as fh:
        d = fh.read()
    if struct.unpack("<i", d[32:36])[0] not in (1, 11, 21):
        return [], []
    names, rows = read_dbf(shp_path[:-4] + (".dbf" if shp_path.endswith(".shp") else ".DBF"))
    out, pos, i = [], 100, 0
    while pos + 8 <= len(d):
        clen = struct.unpack(">i", d[pos + 4:pos + 8])[0] * 2
        body = d[pos + 8:pos + 8 + clen]
        st = struct.unpack("<i", body[:4])[0] if len(body) >= 4 else 0
        if st in (1, 11, 21) and i < len(rows) and rows[i] is not None:
            x, y = struct.unpack("<dd", body[4:20])
            out.append((x, y, rows[i]))
        pos += 8 + clen
        i += 1
    return names, out
