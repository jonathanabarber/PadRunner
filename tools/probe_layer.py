"""Temporary: describe public ArcGIS layers (fields, count, samples, code lists, newest dates)."""
import json, sys, urllib.request, urllib.parse, datetime
def g(u, **p):
    q = u + "?" + urllib.parse.urlencode(dict(p, f="json"))
    try: return json.load(urllib.request.urlopen(urllib.request.Request(q, headers={"User-Agent": "PadRunner (github.com/jonathanabarber/PadRunner)"}), timeout=120))
    except Exception as e: return {"ERR": str(e)[:200]}
for spec in sys.argv[1:]:
    tag, L = spec.split("=", 1)
    if L.endswith(("MapServer", "FeatureServer")):
        s = g(L); print(f"\n##### {tag} SERVICE", [(l["id"], l["name"]) for l in s.get("layers", [])], s.get("ERR") or s.get("error")); continue
    m = g(L)
    print(f"\n##### {tag} {L}\n name={m.get('name')} maxRec={m.get('maxRecordCount')} edit={m.get('editingInfo')} err={m.get('ERR') or m.get('error')}")
    if not m.get("fields"): continue
    print(" fields", [(f["name"], f["type"].replace("esriFieldType", "")) for f in m["fields"]])
    print(" count", g(L + "/query", where="1=1", returnCountOnly="true"))
    for f in (g(L + "/query", where="1=1", outFields="*", resultRecordCount=2, outSR=4269).get("features") or []): print(" sample", json.dumps(f)[:1500])
    for f in m["fields"]:
        n = f["name"]
        if f["type"] == "esriFieldTypeDate":
            st = g(L + "/query", where="1=1", outStatistics=json.dumps([{"statisticType": "max", "onStatisticField": n, "outStatisticFieldName": "mx"}]))
            try: v = list(st["features"][0]["attributes"].values())[0]; print(" max", n, v and datetime.datetime.utcfromtimestamp(v / 1000))
            except Exception: pass
        elif f["type"] in ("esriFieldTypeString", "esriFieldTypeSmallInteger", "esriFieldTypeInteger") and any(k in n.lower() for k in ("stat", "type", "class", "slant", "dir", "symb", "legend", "orphan", "conf")):
            st = g(L + "/query", where="1=1", groupByFieldsForStatistics=n, outStatistics=json.dumps([{"statisticType": "count", "onStatisticField": n, "outStatisticFieldName": "n"}]))
            if "features" in st:
                rows = [tuple({k.upper(): v for k, v in x["attributes"].items()}.get(k) for k in (n.upper(), "N")) for x in st["features"]]
                print(" codes", n, len(rows), sorted(rows, key=lambda t: -(t[1] or 0))[:45])
