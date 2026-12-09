"""Alaska converter: status codes, sidetracks merged, area names, permit #. Made-up wells.
Run: python tests/test_ak.py"""
import os, sys, json, glob, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "ingest"))
import std_ak
from std import read

ok, bad = [], []
def check(c, m): (ok if c else bad).append(m); print(("PASS " if c else "FAIL ") + m)
def feat(api, name, status, permit, la, lo): return {"a": dict(API=api, WellName=name, WellStatus=status, Permit=permit, Latitude=la, Longitude=lo), "x": lo, "y": la}
with tempfile.TemporaryDirectory() as td:
    dev, ser, exp = [], [], []
    for i in range(1200):
        dev.append(feat(f"50-029-{20000 + i:05d}-00-00", f"PRUDHOE BAY UNIT DS{i % 20}-{i}", "1-OIL", f"1{i:06d}", 70.25, -148.4))
        dev.append(feat(f"50-029-{20000 + i:05d}-01-00", f"PRUDHOE BAY UNIT DS{i % 20}-{i}A", "P&A", f"2{i:06d}", 70.25, -148.4))   # sidetrack
        ser.append(feat(f"50-029-{40000 + i:05d}-00-00", f"KUPARUK RIV UNIT 1A-{i}", "WAGIN", f"3{i:06d}", 70.3, -149.6))
        exp.append(feat(f"50-133-{10000 + i:05d}-00-00", f"NINILCHIK {i}", "P&A", f"4{i:06d}", 60.05, -151.6))
    ser.append(feat("50-029-49999-00-00", "WATER SUPPLY 1", "WTRSP", "5000001", 70.3, -149.6))
    exp.append(feat("50-297-10001-00-00", "KAOLAK TEST WELL 1", "SUSP", "1002240", 69.9, -160.0))
    for n, d in (("1", exp), ("5", dev), ("9", ser)): json.dump(d, open(os.path.join(td, f"{n}.json"), "w"))
    out = os.path.join(td, "AK_wells"); std_ak.main(td, out)
    got = {r["api"]: r for p in glob.glob(out + "/*.csv") for r in read(p)}
    p = got.get("50-029-20005", {})
    check((p.get("status"), p.get("type"), p.get("county"), p.get("permit_no"), p.get("name")) == ("active", "oil", "North Slope", "1000005", "PRUDHOE BAY UNIT DS5-5"), f"producing oil, main bore wins over sidetrack {p}")
    k = got.get("50-029-40007", {})
    check((k.get("type"), k.get("kind")) == ("injection", "swd"), "WAG injector")
    n = got.get("50-133-10003", {})
    check((n.get("status"), n.get("kind"), n.get("county")) == ("plugged", "plug", "Cook Inlet / Kenai"), "plugged exploration well on Kenai")
    w = got.get("50-029-49999", {})
    check(w.get("type") == "water_supply", "WTRSP -> water supply")
    s = got.get("50-297-10001", {})
    check((s.get("status"), s.get("county")) == ("inactive", "North Slope"), "suspended exploration well")
    check(len(got) == 3600 + 2, f"row count {len(got)} (sidetracks merged)")
print(f"\n{len(ok)} passed, {len(bad)} failed")
sys.exit(1 if bad else 0)
