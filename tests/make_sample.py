"""Build a synthetic RRC daily file (same fixed-width layout) for testing.
All wells, operators and leases here are made up."""
import datetime as dt
import random
import sys

random.seed(7)
L = 510


def rec(rid, fields):
    line = [" "] * L
    line[0:2] = rid
    for start, val in fields:
        for i, ch in enumerate(val):
            line[start - 1 + i] = ch
    return "".join(line)


def d8(d):
    return d.strftime("%Y%m%d") if d else "00000000"


def coord(v):  # 9(5)V9(7)
    return f"{round(abs(v) * 1e7):012d}"


OPS = [("PERMIAN RIDGE OPERATING LLC", "655001"), ("CALICHE ENERGY LP", "123456"),
       ("BLACK MESA RESOURCES INC", "077777"), ("LONE DERRICK PETROLEUM", "500100"),
       ("WEST PECOS EXPLORATION", "300200")]
AREAS = [("329", "08", 31.99, -102.05, "MIDLAND"), ("135", "08", 31.85, -102.45, "ODESSA"),
         ("317", "08", 32.30, -101.95, "STANTON"), ("389", "08", 31.40, -103.60, "PECOS"),
         ("301", "08", 31.75, -103.55, "MENTONE"), ("227", "8A", 32.25, -101.45, "BIG SPRING")]
DIST = {"08": "10", "8A": "11"}
LEASES = ["SPRABERRY UNIT", "WOLFBONE STATE", "MESQUITE", "JACKRABBIT", "TUMBLEWEED",
          "COYOTE DRAW", "SANDHILL", "CROSSTIMBER", "BIG LAKE", "PUMPJACK"]


def main(out, n=80, today=None):
    today = today or dt.date.today()
    lines = []
    for i in range(n):
        cc, dist, la, lo, town = random.choice(AREAS)
        op, opno = random.choice(OPS)
        lease = f"{random.choice(LEASES)} {random.randint(1, 48)}"
        wellno = f"{random.randint(1, 12)}{random.choice(['H', 'AH', 'BH', 'WA', ''])}"
        received = today - dt.timedelta(days=random.randint(5, 80))
        issued = received + dt.timedelta(days=random.randint(1, 6))
        if issued > today:
            issued = None
        spud = (issued + dt.timedelta(days=random.randint(5, 40))) if issued and random.random() < .4 else None
        if spud and spud > today:
            spud = None
        status = f"{900000 + i:07d}"
        permit = f"{880000 + i:07d}"
        api = f"{cc}{40000 + i:05d}"
        lat, lon = la + random.uniform(-.25, .25), lo + random.uniform(-.25, .25)
        horiz = random.random() < .85
        lines.append(rec("01", [(3, status), (10, "01"), (12, cc), (15, lease.ljust(32)),
                                (47, DIST[dist]), (49, opno), (59, d8(received)),
                                (67, op.ljust(32)), (101, "A"), (113, permit),
                                (120, d8(issued)), (128, "00000000"), (157, wellno.ljust(6))]))
        lines.append(rec("02", [(5, permit), (12, "01"), (14, cc), (17, lease.ljust(32)),
                                (49, DIST[dist]), (51, wellno.ljust(6)),
                                (57, f"{random.randint(9000, 21000):05d}"), (62, opno), (68, "01"),
                                (124, d8(received)), (132, d8(issued)), (156, d8(spud)),
                                (181, d8(issued + dt.timedelta(days=730)) if issued else "00000000"),
                                (245, "N"), (246, f"{random.randint(1, 48)}".ljust(8)),
                                (254, f"{random.randint(30, 45)}".ljust(10)),
                                (264, "T&P RR CO".ljust(55)), (319, f"{random.randint(100, 999)}".ljust(6)),
                                (336, f"{random.randint(200, 3000):06d}"), (342, random.choice(["N", "SW", "SE", "W"]).ljust(6)),
                                (348, town.ljust(13)), (483, "Y" if spud else "N"),
                                (496, "Y" if horiz else "N"), (503, api)]))
        lines.append(rec("03", [(3, "60122500"), (11, random.choice("OOOBG"))]))
        lines.append(rec("14", [(3, coord(lon)), (15, coord(lat))]))
        if horiz:
            ang = random.choice([0, 180])
            blat = lat + (0.028 if ang == 0 else -0.028)
            lines.append(rec("15", [(3, coord(lon + random.uniform(-.002, .002))), (15, coord(blat))]))
    # one cancelled permit that must NOT show up
    lines.append(rec("01", [(3, "0999999"), (10, "01"), (12, "329"), (15, "CANCELLED TEST".ljust(32)),
                            (67, "NOBODY".ljust(32)), (113, "0999999"), (120, d8(today))]))
    lines.append(rec("02", [(5, "0999999"), (14, "329"), (189, d8(today)), (482, "P")]))
    lines.append(rec("14", [(3, coord(-102.0)), (15, coord(32.0))]))
    with open(out, "w", newline="\n") as fh:
        fh.write("\n".join(lines) + "\n")
    print(f"wrote {out}: {n + 1} permits")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "tests/sample_daily.dat")
