"""Headless browser test of the phone app with a fake Google Maps API.
Run:  python tests/test_app.py   (serves docs/ on localhost:8765)"""
import functools
import http.server
import json
import os
import sys
import threading

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = os.path.join(ROOT, "tests", "shots")
os.makedirs(SHOTS, exist_ok=True)

FAKE_GMAPS = r"""
(() => {
 const L = {}; window.__fake = {listeners: L, styled: 0, features: 0};
 function ev(o){ o._l = {}; o.addListener = (n,f)=>{ (o._l[n]=o._l[n]||[]).push(f); return {remove(){}}; }; o._fire=(n,e)=>(o._l[n]||[]).forEach(f=>f(e)); }
 class Feature{ constructor(id,geom){ this._id=id; this._g=geom; } getId(){return this._id;} getGeometry(){return this._g;} }
 class Data{ constructor(o){ ev(this); this.f=[]; this.s=null; }
   setStyle(fn){ this.s=fn; if (typeof fn==='function') this.f.forEach(x=>{ fn(x); window.__fake.styled++; }); }
   addGeoJson(fc){ fc.features.forEach(x=>this.f.push(new Feature(x.id,x.geometry))); window.__fake.features+=fc.features.length; if(this.s) this.setStyle(this.s); }
   add(o){ const x=new Feature(o.id,o.geometry); this.f.push(x); return x; }
   remove(x){ this.f=this.f.filter(y=>y!==x); } forEach(fn){ this.f.slice().forEach(fn); } }
 Data.Point = class{ constructor(ll){ this.ll=ll; } };
 class Map{ constructor(el,o){ ev(this); this.z=o.zoom; this.data=new Data(); window.__fake.map=this; el.style.background='#3b4a3a'; }
   getZoom(){return this.z;} setZoom(z){this.z=z; this._fire('zoom_changed'); this._fire('bounds_changed');} panTo(c){this.c=c; this._fire('bounds_changed');} setMapTypeId(t){this.t=t;}
   getCenter(){ const c=this.c||{lat:31.95,lng:-102.1}; return new google.maps.LatLng(c.lat,c.lng); }
   getBounds(){ const c=this.c||{lat:31.95,lng:-102.1}, h=360/2**this.z*390/256/2, v=h*844/390*0.85; return {getNorthEast:()=>new google.maps.LatLng(c.lat+v,c.lng+h), getSouthWest:()=>new google.maps.LatLng(c.lat-v,c.lng-h)}; } }
 class OverlayView{ setMap(m){ this.m=m; this._pane=document.createElement('div'); m._el=m._el; document.getElementById('map').appendChild(this._pane); this.onAdd(); window.__fake.ov=this; setTimeout(()=>this.draw(),0); }
   getPanes(){ return {overlayLayer:this._pane}; } getProjection(){ const m=this.m; return {fromLatLngToDivPixel:(ll)=>{ const la=ll.lat(), lo=ll.lng(), sn=Math.sin(la*Math.PI/180), sc=256*2**m.z;
     return {x:(lo+180)/360*sc, y:(0.5-Math.log((1+sn)/(1-sn))/(4*Math.PI))*sc}; }}; } }
 class LatLng{ constructor(a,b){ this.a=a; this.b=b; } lat(){return this.a;} lng(){return this.b;} }
 window.google={maps:{Map,Data,OverlayView,LatLng,Point:class{constructor(x,y){}},SymbolPath:{CIRCLE:0}}};
 const cb = new URL(document.currentScript.src).searchParams.get('callback'); window[cb]();
})();
"""


def serve():
    h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=os.path.join(ROOT, "docs"))
    h.log_message = lambda *a: None
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 8765), h)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s


SAMPLE = "/tmp/nwf_sample/out/wells.json"


def make_sample():
    import shutil, subprocess
    shutil.rmtree("/tmp/nwf_sample", ignore_errors=True)
    subprocess.run([sys.executable, "tests/make_sample.py", "/tmp/nwf_sample.dat"], cwd=ROOT, check=True)
    subprocess.run([sys.executable, "ingest/rrc_ingest.py", "--input", "/tmp/nwf_sample.dat",
                    "--store", "/tmp/nwf_sample/permits.json", "--out", "/tmp/nwf_sample/out"], cwd=ROOT, check=True)


def run():
    make_sample()
    srv = serve()
    errors, ok = [], []

    def check(cond, msg):
        (ok if cond else errors).append(msg)
        print(("PASS " if cond else "FAIL ") + msg)

    with sync_playwright() as p:
        b = p.chromium.launch(executable_path="/usr/bin/google-chrome")
        for mode in ("nokey", "fakemap"):
            ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                                geolocation={"latitude": 31.99, "longitude": -102.08}, permissions=["geolocation"])
            page = ctx.new_page()
            console = []
            page.on("console", lambda m: m.type == "error" and "ERR_TUNNEL" not in m.text and "404" not in m.text and console.append(m.text))
            page.on("pageerror", lambda e: console.append(str(e)))
            page.route("**/data/wells.json", lambda r: r.fulfill(path=SAMPLE, content_type="application/json"))
            AWF = os.environ.get("AW_FIXTURE", "/tmp/appdata")     # built by ingest/build_allwells.py from sample counties
            def aw_route(r):
                rel = r.request.url.split("/data/", 1)[1].split("?")[0]
                f = os.path.join(AWF, rel)
                r.fulfill(path=f, content_type="application/json") if os.path.exists(f) else r.fulfill(status=404, body="")
            for pat in ("**/data/c/**", "**/data/s/**", "**/data/ov.json"): page.route(pat, aw_route)
            page.route("**/data/c/index.json", lambda r: r.fulfill(status=404, body=""))   # older-wells layer off until its own test section
            if mode == "nokey":
                page.route("**/config.js", lambda r: r.fulfill(content_type="text/javascript",
                           body="window.NWF_CONFIG={googleMapsApiKey:'',startCenter:{lat:31.95,lng:-102.1},startZoom:9};"))
            if mode == "fakemap":
                page.route("**/config.js", lambda r: r.fulfill(content_type="text/javascript",
                           body="window.NWF_CONFIG={googleMapsApiKey:'TEST',startCenter:{lat:31.95,lng:-102.1},startZoom:9};"))
                page.route("https://maps.googleapis.com/**", lambda r: r.fulfill(content_type="text/javascript", body=FAKE_GMAPS))
                routes_calls = []
                def fake_routes(r):
                    routes_calls.append(r.request.headers.get("x-goog-fieldmask"))
                    o = json.loads(r.request.post_data)["origin"]["location"]["latLng"]
                    far = abs(o["latitude"] - 31.99) > 0.05
                    r.fulfill(content_type="application/json", headers={"Access-Control-Allow-Origin": "*"},
                              body='{"routes":[{"duration":"%ds","distanceMeters":%d}]}' % ((5400, 121000) if far else (1534, 32508)))
                page.route("https://routes.googleapis.com/**", fake_routes)
            page.goto("http://127.0.0.1:8765/index.html")
            page.wait_for_function("window.__nwf && window.__nwf.wells.length > 0")
            n = page.evaluate("window.__nwf.wells.length")
            check(n == 80, f"[{mode}] loaded {n} wells")
            if mode == "nokey":
                check(page.locator("#map canvas").count() == 1, "[nokey] built-in map drawn")
                sid = page.evaluate("window.__nwf.wells[3].sid")
                page.evaluate("(()=>{const w=window.__nwf.wells[3]; window.__nwf.MapView.focus(w.lat,w.lon,12);})()")
                page.wait_for_timeout(200)
                box = page.locator("#map").bounding_box()
                page.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
                page.wait_for_timeout(300)
                check(page.is_visible("#sheet.open") and page.evaluate("location.hash") == "#w=" + sid, "[nokey] tapping a dot on built-in map opens card")
                page.evaluate("window.__nwf.closeSheets()"); page.wait_for_timeout(300)
                # pad picker: 6 wells ~6 m apart
                page.evaluate("""(()=>{const N=window.__nwf, W=N.wells, b=W[3];
                  for(let i=1;i<=6;i++) W.push(Object.assign({},b,{sid:'PAD'+i,id:'PAD'+i,lease:'FELDMAN-DAMERON '+'CDEFGH'[i-1],well_no:(i+2)+'H',lon:-101.98+i*0.00006,lat:31.975}));
                  N.MapView.setWells(W); N.pickWell('PAD3');})()""")
                page.wait_for_timeout(300)
                check("6 wells on this pad" in page.inner_text("#sheetBody") and page.locator("#sheetBody .item").count() == 6, "[nokey] tapping a pad lists its 6 wells")
                page.screenshot(path=f"{SHOTS}/pad.png")
                page.click("#sheetBody .item >> nth=4"); page.wait_for_timeout(300)
                check("FELDMAN-DAMERON G" in page.inner_text("#sheetBody"), "[nokey] picking from the pad list opens that well")
                for _ in range(8): page.click("#zinBtn")
                check(page.evaluate("window.__nwf.MapView._state().z") > 17, "[nokey] can zoom past 17")
                for _ in range(4): page.click("#zinBtn")
                page.evaluate("window.__nwf.pickWell('PAD3')"); page.wait_for_timeout(300)
                txt = page.inner_text("#sheetBody")
                check("on this pad" not in txt and "FELDMAN-DAMERON E" in txt, "[nokey] zoomed all the way in, tapping a pad well opens it directly")
                page.evaluate("window.__nwf.sheetPeek(document.querySelector('#sheet'), false)")
                page.click("#sheet .grab"); page.wait_for_timeout(300)
                check(page.evaluate("document.querySelector('#sheet').classList.contains('peek')"), "[nokey] tapping the handle tucks the card down")
                page.screenshot(path=f"{SHOTS}/peek.png")
                page.click("#sheet .wtitle"); page.wait_for_timeout(300)
                check(not page.evaluate("document.querySelector('#sheet').classList.contains('peek')"), "[nokey] tapping the tucked card brings it back")
                ids = page.evaluate("window.__nwf.wells.filter(w=>w.lat).slice(0,2).map(w=>w.sid)")
                peek = "document.querySelector('#sheet').classList.contains('peek')"
                page.evaluate(f"window.__nwf.selectWell('{ids[0]}')"); page.click("#sheet .grab"); page.wait_for_timeout(250)
                page.evaluate(f"window.__nwf.selectWell('{ids[1]}')"); page.wait_for_timeout(250)
                check(page.evaluate(peek) and page.evaluate("window.__nwf.selectedId") == ids[1], "[nokey] tucked card stays tucked when picking another well")
                page.screenshot(path=f"{SHOTS}/peek2.png")
                page.click("#sheet .grab"); page.wait_for_timeout(250)
                page.evaluate(f"window.__nwf.selectWell('{ids[0]}')"); page.wait_for_timeout(250)
                check(not page.evaluate(peek), "[nokey] open card stays open when picking another well")
                page.screenshot(path=f"{SHOTS}/open2.png")
                page.evaluate("window.__nwf.closeSheets()"); page.wait_for_timeout(300)
                # well types
                kinds = page.evaluate("[...new Set(window.__nwf.wells.map(w=>window.__nwf.kindOf(w)))]")
                check("well" in kinds, f"[nokey] well kinds present {kinds}")
                check(page.evaluate("window.__nwf.kindOf({lease:'SMITH SWD',well_no:'1',type:'Oil'})") == "swd", "[nokey] 'SWD' in lease name -> green SWD")
                check(page.evaluate("window.__nwf.kindOf({lease:'OLD',type:'Orphan',orphan:1})") == "orphan", "[nokey] orphan wells -> red")
                # search
                page.fill("#q", "crosstimber")
                check(page.locator("#results .item").count() > 0, "[nokey] text search finds lease")
                page.fill("#q", "42-227-40039")
                check(page.locator("#results .item").count() == 1, "[nokey] API search exact match")
                page.fill("#q", "31.98, -102.01")
                check(page.is_visible("#goLL"), "[nokey] lat,long search offers go-to")
                page.fill("#q", "crosstimber 6")
                page.click("#results .item[data-id]")
                page.wait_for_timeout(300)
                check(page.is_visible("#sheet.open"), "[nokey] tapping result opens well card")
                href = page.get_attribute("#bNav", "href")
                check(href.startswith("https://www.google.com/maps/dir/?api=1&destination=32."), "[nokey] navigate link ok")
                # navigate click logs history (block the external page)
                page.route("https://www.google.com/**", lambda r: r.abort())
                page.click("#bNav"); page.wait_for_timeout(300)
                check(page.is_visible("#ask:not(.hidden)"), "[nokey] first Navigate asks 'Log this drive for taxes?'")
                page.screenshot(path=f"{SHOTS}/ask.png")
                page.click("#askNo"); page.wait_for_timeout(300)
                for pg in page.context.pages[1:]: pg.close()
                after = page.evaluate("window.__nwf.S.driveAskAfter - Date.now()")
                check(6.9 * 864e5 < after <= 7 * 864e5 and page.evaluate("window.__nwf.S.activeDrive") is None, "[nokey] 'Not now' snoozes 7 days, no drive")
                page.click("#bNav"); page.wait_for_timeout(300)
                for pg in page.context.pages[1:]: pg.close()
                check(not page.is_visible("#ask:not(.hidden)"), "[nokey] no prompt again during the snooze")
                check(page.evaluate("window.__nwf.S.history.length") == 1 and page.evaluate("window.__nwf.S.history[0].kind") == "nav", "[nokey] Navigate logs a history entry")
                check(page.locator("#bHere").count() == 0, "[nokey] no Here button (arrival is logged automatically)")
                page.evaluate("window.__nwf.selectWell(window.__nwf.S.history[0].sid)"); page.wait_for_timeout(200)
                check("Visited 1" in page.inner_text("#sheetBody"), "[nokey] card shows visit count")
                check(page.locator("#bLat").count() == 0 and "Satellite" not in page.inner_text("#sheetBody .row"), "[nokey] no wellbore or Satellite buttons on the card")
                page.screenshot(path=f"{SHOTS}/well_card.png")
                page.click("#bSave")
                page.click("#bNote"); page.fill("#dlgNote", "Gate code 1234, 2nd cattle guard left"); page.click("#dlgSave")
                check("Gate code" in page.inner_text("#sheetBody"), "[nokey] note saved on card")
                page.click(".tabs button[data-view=history]"); page.wait_for_timeout(200)
                check(page.locator("#histList .item[data-id]").count() >= 1 and "Navigated" in page.inner_text("#histList"), "[nokey] History tab lists visit")
                page.screenshot(path=f"{SHOTS}/history.png")
                # auto-arrival near another well
                w2 = page.evaluate("(()=>{const w=window.__nwf.wells.find(x=>x.lat&&!x.lease.startsWith('CROSSTIMBER'));return {sid:w.sid,lat:w.lat,lon:w.lon}})()")
                page.evaluate(f"window.__nwf.onPosition({{coords:{{latitude:{w2['lat']}+0.0005,longitude:{w2['lon']},accuracy:10,speed:0}},timestamp:Date.now()}})")
                check(page.evaluate("window.__nwf.S.history.length") == 2, "[nokey] arriving near a well logs a visit automatically")
                # drive log: Navigate -> "Round trip" -> logged at once with route miles
                page.evaluate("window.__nwf.S.driveAskAfter = 0")
                dest = page.evaluate("(()=>{const w=window.__nwf.wells.find(x=>x.lat&&x.lat>31.95&&x.lat<32.4&&x.lon>-102.6&&x.lon<-101.4)||window.__nwf.wells.find(x=>x.lat);return {sid:w.sid,lat:w.lat,lon:w.lon}})()")
                page.context.set_geolocation({"latitude": dest["lat"] - 0.145, "longitude": dest["lon"]})
                page.evaluate(f"window.__nwf.onPosition({{coords:{{latitude:{dest['lat']}-0.145,longitude:{dest['lon']},accuracy:10,speed:15}},timestamp:Date.now()}})")
                page.evaluate(f"window.__nwf.selectWell('{dest['sid']}', true)"); page.wait_for_timeout(300)
                page.click("#bNav"); page.wait_for_selector("#ask:not(.hidden)")
                check(page.is_visible("#askRound") and page.is_visible("#askYes") and page.is_visible("#askNo"), "[nokey] prompt offers round trip / one way / not now")
                page.click("#askRound"); page.wait_for_timeout(800)
                for pg in page.context.pages[1:]: pg.close()
                e = page.evaluate("window.__nwf.S.drives[0]")
                check(page.evaluate("window.__nwf.S.driveAuto") == "round" and e["round"], "[nokey] 'Round trip' remembered")
                check(e["toMiles"] and 12 < e["toMiles"] < 14 and e["backMiles"] == e["toMiles"] and e["src"] == "est",
                      f"[nokey] logged at once: {e['from']} -> {e['well']}, to {e['toMiles']} / back {e['backMiles']} mi ({e['src']})")
                page.evaluate(f"window.__nwf.selectWell('{dest['sid']}', true)"); page.wait_for_timeout(200)
                page.click("#bNav"); page.wait_for_timeout(500)
                for pg in page.context.pages[1:]: pg.close()
                check(page.evaluate("window.__nwf.S.drives.length") == 1, "[nokey] second Navigate to same well isn't double-logged")
                page.click(".tabs button[data-view=drives]"); page.wait_for_timeout(200)
                check(page.locator("#driveList .log").count() == 1 and "Return" in page.inner_text("#driveList .log"), "[nokey] log row shows to-wellsite and return miles")
                page.set_input_files("#driveList [data-rcadd]", os.path.join(ROOT, "tests", "receipt.jpg")); page.wait_for_timeout(800)
                check(page.locator("#driveList .log.open .rc").count() == 1, "[nokey] Add fuel receipt opens camera/file and expands the entry")
                page.fill("#driveList [data-amt='0']", "93.73"); page.fill("#driveList [data-gal='0']", "28.412"); page.keyboard.press("Tab"); page.wait_for_timeout(700)
                rc = page.evaluate("window.__nwf.S.drives[0].receipts")
                blob_ok = page.evaluate(f"window.__nwf.Photos.get('{rc[0]['id']}').then(b => !!b && b.size > 1000 && b.size < 600000)")
                check(rc[0]["amount"] == 93.73 and rc[0]["gallons"] == 28.412 and blob_ok, "[nokey] receipt photo + amount + gallons saved")
                tm = page.locator("#driveList .lbody [data-f=toMiles]"); tm.fill("12.5"); tm.press("Tab"); page.wait_for_timeout(300)
                e = page.evaluate("window.__nwf.S.drives[0]")
                check(e["toMiles"] == 12.5 and e["backMiles"] > 12 and e["src"] == "edited", "[nokey] miles editable")
                page.screenshot(path=f"{SHOTS}/log_open.png")
                page.evaluate("""(()=>{const N=window.__nwf; N.S.drives.push({id:'nomi',date:Date.now()-3600e3,well:'NO MILES 1H',from:'',toMiles:null,backMiles:null,round:true,purpose:'work',note:'',receipts:[],src:'manual'}); N.renderDrives();})()""")
                check(page.locator("#driveList .tag.needmi").count() == 1, "[nokey] entry without miles shows red 'Enter miles'")
                page.evaluate("(()=>{const N=window.__nwf; N.S.drives=N.S.drives.filter(d=>d.id!=='nomi'); N.renderDrives();})()")
                page.click("#dAdd"); page.wait_for_selector("#form:not(.hidden)")
                page.fill("#mWell", "Yard"); page.fill("#mTo", "42.5"); page.click("#formSave"); page.wait_for_timeout(200)
                m = page.evaluate("window.__nwf.S.drives[0]")
                check(m["toMiles"] == 42.5 and m["backMiles"] == 42.5, "[nokey] missed drive added (return = same)")
                page.evaluate("""(()=>{const N=window.__nwf; const d=new Date(); d.setDate(1); d.setMonth(d.getMonth()-1); d.setDate(14);
                  N.S.drives.push({id:'old1',date:d.getTime(),well:'OLD WELL 1H',from:'Man camp',toMiles:20,backMiles:20,round:true,purpose:'work',note:'',receipts:[],src:'manual'}); N.renderDrives();})()""")
                check(page.locator("#driveList .month").count() == 1 and page.locator("#driveList .month .log").count() == 0, "[nokey] last month collapsed under its own header")
                page.click("#driveList .mhead"); page.wait_for_timeout(200)
                check(page.locator("#driveList .month .log").count() == 1 and "40 mi" in page.inner_text("#driveList .mhead"), "[nokey] month expands, shows total miles")
                hero = page.inner_text("#driveSum .hero b")
                check(hero.startswith("$") and int(hero[1:].replace(",", "")) > 50 and "IRS rate" in page.inner_text("#driveSum") and "Fuel" in page.inner_text("#driveSum"), f"[nokey] running total {hero} + fuel")
                page.screenshot(path=f"{SHOTS}/drives.png")
                page.evaluate("window.__nwf.S.rateOverride = 100; window.__nwf.renderDrives()")
                t = page.inner_text("#driveSum")
                check("your rate" in t and "IRS rate" not in t, "[nokey] custom rate is labeled 'your rate', not IRS")
                page.screenshot(path=f"{SHOTS}/hero_custom.png")
                page.evaluate("window.__nwf.S.rateOverride = null; window.__nwf.renderDrives()")
                csv = page.evaluate("window.__nwf.drivesCSV()")
                check(csv.count("\n") == 3 and "42.5" in csv and "93.73" in csv and "28.412" in csv, "[nokey] CSV has all entries + fuel")
                page.click(".tabs button[data-view=settings]"); page.click("#fProfile summary"); page.fill("#p_company", "Barber Field Services LLC"); page.keyboard.press("Tab")
                page.click(".tabs button[data-view=drives]"); page.wait_for_timeout(200)
                if page.locator("#driveList .log.open").count() == 0: page.click("#driveList .log .lhead >> nth=0"); page.wait_for_timeout(200)
                check("Barber Field Services LLC" in page.inner_text("#driveList"), "[nokey] profile company shows in expanded log")
                page.reload(); page.wait_for_function("window.__nwf.wells.length > 0")
                st = page.evaluate("JSON.parse(localStorage.getItem('nwf.v1'))")
                check(len(st["saved"]) == 1 and len(st["drives"]) == 3 and len(st["history"]) >= 2, "[nokey] saved, drives, history survive reload")
                # pins under Saved
                page.click(".tabs button[data-view=map]")
                page.evaluate("window.__nwf.newPin(31.99,-102.08)"); page.wait_for_selector("#dialog:not(.hidden)")
                page.fill("#dlgName", "Turn off FM 1213"); page.click("#dlgSave"); page.wait_for_timeout(300)
                page.click(".tabs button[data-view=saved]"); page.click("#savedSeg button[data-v=pins]")
                check(page.locator("#pinList .item").count() == 1, "[nokey] pin listed under Saved > My pins")
                # filters by type
                page.click(".tabs button[data-view=map]")
                page.click("#filterBtn"); page.wait_for_timeout(250)
                call = int(page.inner_text("#fCount").replace(",", ""))
                page.click("#fType button[data-v='well']")
                cnw = int(page.inner_text("#fCount").replace(",", ""))
                check(cnw < call, f"[nokey] hiding wells: all={call} -> {cnw}")
                page.screenshot(path=f"{SHOTS}/filters.png")
                page.click("#fType button[data-v='well']"); page.click("#filterDone")
                page.click("#legend button[data-k='well']")
                check(page.evaluate("window.__nwf.S.filters.hide.well") is True, "[nokey] tapping legend hides wells")
                page.click("#legend button[data-k='well']")
                page.click("#zoutBtn"); page.click("#zoutBtn"); page.wait_for_timeout(200)
                page.screenshot(path=f"{SHOTS}/canvas_map.png")
            else:
                f = page.evaluate("window.__nwf.MapView._count()")
                check(f >= 40, f"[fakemap] {f} wells painted on the canvas overlay")
                # tap right on a well: canvas hit test should find it
                w0 = page.evaluate("(() => { const w = window.__nwf.wells.find(x => x.lat); return [w.sid, w.lat, w.lon]; })()")
                page.evaluate(f"__fake.map.panTo({{lat: {w0[1]}, lng: {w0[2]}}})"); page.evaluate("__fake.map.setZoom(16)")
                got = page.evaluate(f"window.__nwf.MapView._hit({w0[1]}, {w0[2]})")
                check(got is not None, f"[fakemap] tap hit-test finds a well ({got})")
                page.evaluate(f"__fake.map._fire('click', {{latLng: {{lat: () => {w0[1]}, lng: () => {w0[2]}}}}})")
                page.wait_for_timeout(300)
                check(page.is_visible("#sheet.open"), "[fakemap] tapping a dot opens the card")
                page.evaluate("__fake.map._fire('contextmenu', {latLng: {lat: () => 31.9, lng: () => -102.2}})")
                check(page.is_visible("#dialog:not(.hidden)"), "[fakemap] long-press opens new-pin dialog")
                page.click("#dlgSave"); page.wait_for_timeout(200)
                page.click("#layerBtn")
                check(page.evaluate("__fake.map.t") == "satellite", "[fakemap] layer button switches map type")
                page.evaluate("__fake.map.setZoom(14)")
                page.click(".tabs button[data-view=map]")
                page.screenshot(path=f"{SHOTS}/map_fake.png")
            # Arrive by -> Leave by, right on the card
            sid = page.evaluate("window.__nwf.wells.find(w=>w.lat).sid")
            page.evaluate(f"window.__nwf.selectWell('{sid}', true)"); page.wait_for_selector("#arrOut .lv", timeout=8000)
            page.fill("#arrTime", "06:00"); page.dispatch_event("#arrTime", "change"); page.wait_for_timeout(600)
            lv = page.inner_text("#arrOut .lv")
            check("leave by" in lv.lower() and "AM" in lv, f"[{mode}] card shows Leave by under Arrive by ({' '.join(lv.split())})")
            check("calendar.google.com" in (page.get_attribute("#arrCal", "href") or ""), f"[{mode}] calendar button built")
            page.evaluate("window.__nwf.S.places=[{id:'plcamp',name:'Man camp',lat:31.85,lon:-102.37}]; window.__nwf.renderPlaces()")
            page.evaluate(f"window.__nwf.selectWell('{sid}', false)"); page.wait_for_timeout(300)
            before = page.inner_text("#arrOut .lvinfo")
            page.select_option("#arrFrom", "plcamp"); page.wait_for_timeout(600)
            after = page.inner_text("#arrOut .lvinfo")
            check(page.evaluate("window.__nwf.S.leaveFrom") == "plcamp" and before != after, f"[{mode}] leaving from Man camp changes drive time ({' '.join(before.split())} -> {' '.join(after.split())})")
            page.screenshot(path=f"{SHOTS}/arrive_{mode}.png")
            if mode == "fakemap":
                info = page.inner_text("#arrOut .lvinfo")
                check("1 h 30 min" in info and "75 mi" in info and "away" in info.lower() and "est" not in info and routes_calls, f"[fakemap] drive time comes from Google Routes ({' '.join(info.split())})")
            g = page.evaluate("window.__nwf.geocode('31.99, -102.08')")
            check(g and abs(g["lat"] - 31.99) < 1e-6, f"[{mode}] spot from pasted coordinates")
            page.evaluate("window.__nwf.mapTapEmpty()"); page.wait_for_timeout(300)
            check(page.evaluate("document.querySelector('#sheet').classList.contains('peek') && document.querySelector('#sheet').classList.contains('open')") and page.evaluate("window.__nwf.selectedId") == sid,
                  f"[{mode}] tapping empty map tucks the card and keeps the well selected")
            page.evaluate("window.__nwf.S.leaveFrom='here'; window.__nwf.closeSheets()")
            # Drive report: date range, totals, CSV + printable report
            page.evaluate("""(()=>{const N=window.__nwf, D=s=>new Date(s+'T09:00').getTime(); N.S._bk=N.S.drives; N.S.drives=[
              {id:'r1',date:D('2026-10-05'),well:'OCT WELL',purpose:'work',toMiles:10,backMiles:10,round:true,receipts:[{id:'x1',amount:50,gallons:15}],src:'google'},
              {id:'r2',date:D('2026-10-20'),well:'OCT WELL 2',purpose:'work',toMiles:5,backMiles:0,receipts:[],src:'google'},
              {id:'r3',date:D('2026-11-02'),well:'NOV WELL',purpose:'work',toMiles:30,backMiles:30,receipts:[],src:'google'}];})()""")
            t = page.evaluate("window.__nwf.rangeTotals(window.__nwf.drivesIn('2026-10-01','2026-10-31'))")
            check(t["trips"] == 2 and abs(t["work"] - 25) < 1e-6 and t["fuel"] == 50 and t["nRc"] == 1, f"[{mode}] October range totals: {t['trips']} trips, {t['work']} mi, ${t['fuel']} fuel")
            page.evaluate("window.__nwf.exportDrives()"); page.wait_for_selector("#rpSum .rpbig")
            page.fill("#rpFrom", "2026-10-01"); page.dispatch_event("#rpFrom", "change"); page.fill("#rpTo", "2026-10-31"); page.dispatch_event("#rpTo", "change")
            check("25" in page.inner_text("#rpSum .rpbig") and "$50.00" in page.inner_text("#rpSum"), f"[{mode}] report dialog shows totals for picked dates")
            page.screenshot(path=f"{SHOTS}/report_{mode}.png")
            with page.context.expect_page() as pop:
                page.click("#rpPdf")
            rp = pop.value; rp.wait_for_function("document.title.startsWith('Mileage log')", timeout=8000)
            body = rp.inner_text("body")
            check("OCT WELL 2" in body and "NOV WELL" not in body and "Fuel receipts" in body, f"[{mode}] printable report lists only the picked dates + receipts")
            rp.screenshot(path=f"{SHOTS}/report_pdf_{mode}.png", full_page=True); rp.close()
            csv = page.evaluate("window.__nwf.drivesCSV ? '' : ''")
            page.click("#formSave")
            page.evaluate("(()=>{const N=window.__nwf; N.S.drives=N.S._bk; delete N.S._bk;})()")
            check(page.evaluate("window.__nwf.S.filters.hide.oth") is True and "off" in (page.get_attribute("#legend button[data-k='oth']", "class") or ""), f"[{mode}] 'Other' wells hidden by default")
            # All Texas wells: county file loads when zoomed in, plugged hidden, statewide lease search, API lookup
            if mode == "nokey":
                page.unroute("**/data/c/index.json"); page.route("**/data/c/index.json", aw_route); page.evaluate("window.__nwf.awInit()"); page.wait_for_timeout(300)
                page.evaluate("window.__nwf.closeSheets(); window.__nwf.MapView.focus(31.99, -102.08, 12)"); page.wait_for_timeout(1500)
                n329 = page.evaluate("window.__nwf.AW.loaded.has('TX329') ? window.__nwf.AW.loaded.get('TX329').length : 0")
                check(n329 > 5000, f"[{mode}] zoomed into Midland Co. loads its older wells ({n329})")
                check(page.evaluate("window.__nwf.S.filters.hide.plug") is True, f"[{mode}] plugged wells hidden by default")
                page.fill("#q", "hutt"); page.wait_for_selector(".awres .item.lease", timeout=6000)
                check("all leases" in page.inner_text("#results").lower(), f"[{mode}] search lists matching leases statewide")
                page.click(".awres .item.lease >> nth=0"); page.wait_for_timeout(800)
                check(page.evaluate("document.querySelector('#sheet').classList.contains('open')"), f"[{mode}] tapping a lease opens it")
                page.screenshot(path=f"{SHOTS}/lease_{mode}.png")
                page.evaluate("window.__nwf.AW.loaded.delete('TX431')")
                page.fill("#q", "42-431-30001"); page.wait_for_timeout(1500)
                found = page.evaluate("window.__nwf.AW.loaded.has('TX431')")
                check(found, f"[{mode}] typing an API for an unloaded county loads that county")
                page.fill("#q", ""); page.evaluate("document.querySelector('#results').classList.add('hidden')")
                old = page.evaluate("(()=>{const w=window.__nwf.wells.find(w=>w.src==='all'&&w.ak==='well'&&w.field); return w&&w.sid})()")
                page.evaluate(f"window.__nwf.selectWell('{old}', true)"); page.wait_for_timeout(300)
                page.evaluate("window.__nwf.S.infoOpen = true"); page.evaluate(f"window.__nwf.selectWell('{old}')"); page.wait_for_timeout(200); txt = page.inner_text("#sheetBody")
                check("field" in txt.lower() and "status" in txt.lower() and "active" in txt.lower(), f"[{mode}] older well card shows field + status")
                page.screenshot(path=f"{SHOTS}/oldwell_{mode}.png")
                # North Dakota wells from the same standard table
                page.fill("#q", "bullsnake"); page.wait_for_selector(".awres .item.lease", timeout=6000)
                check(", ND" in page.inner_text(".awres"), f"[{mode}] search finds North Dakota wells")
                page.fill("#q", "33-053-00128"); page.wait_for_timeout(1500)
                check(page.evaluate("window.__nwf.AW.loaded.has('ND053')"), f"[{mode}] ND API loads McKenzie Co. file")
                page.fill("#q", ""); page.evaluate("document.querySelector('#results').classList.add('hidden')")
                page.evaluate("window.__nwf.selectWell('A3305300128', true)"); page.wait_for_timeout(400)
                t2 = page.inner_text("#sheetBody").lower()
                check("ndic file" in t2 and "1156" in t2 and "mckenzie" in t2, f"[{mode}] ND well card: file #, county, status")
                page.screenshot(path=f"{SHOTS}/ndwell_{mode}.png")
                # Oklahoma
                page.fill("#q", "35-051-00003"); page.wait_for_timeout(1500)
                check(page.evaluate("window.__nwf.AW.loaded.has('OK051')"), f"[{mode}] OK API loads Grady Co. file")
                page.fill("#q", ""); page.evaluate("document.querySelector('#results').classList.add('hidden')")
                page.evaluate("window.__nwf.selectWell('A3505100003', true)"); page.wait_for_timeout(400)
                t3 = page.inner_text("#sheetBody").lower()
                check("grady, ok" in t3 and "drilling" in t3, f"[{mode}] OK well card: county + Drilling status")
                page.evaluate("window.__nwf.closeSheets(); window.__nwf.MapView.focus(35.9, -96.4, 11)"); page.wait_for_timeout(600)
                check(page.inner_text("#updated").startswith("OK Corp"), f"[{mode}] Oklahoma view shows OCC freshness")
                # freshness bubble follows the state on screen
                page.evaluate("window.__nwf.closeSheets(); window.__nwf.MapView.focus(31.99, -102.08, 11)"); page.wait_for_timeout(600)
                check(page.inner_text("#updated").startswith("TX RRC"), f"[{mode}] Texas view shows TX RRC freshness ({page.inner_text('#updated')})")
                page.evaluate("window.__nwf.MapView.focus(47.9, -103.2, 11)"); page.wait_for_timeout(600)
                check(page.inner_text("#updated").startswith("ND Oil"), f"[{mode}] North Dakota view shows ND agency freshness ({page.inner_text('#updated')})")
                page.evaluate("window.__nwf.closeSheets(); window.__nwf.MapView.focus(31.6, -101.8, 0); window.__nwf.MapView.zoomBy(-9)"); page.wait_for_timeout(500)
                page.evaluate("window.__nwf.MapView.focus(40, -100, 0); window.__nwf.MapView.zoomBy(-14)"); page.wait_for_timeout(600)
                check(not page.is_visible("#updated"), f"[{mode}] bubble hidden when several states are on screen")
                page.screenshot(path=f"{SHOTS}/overview_{mode}.png")
            # search follows the type toggles, with a "show hidden" escape
            lease = page.evaluate("window.__nwf.wells.find(w=>window.__nwf.kindOf(w)==='well').lease")
            page.evaluate("window.__nwf.S.filters.hide.well=true")
            page.evaluate(f"window.__nwf.search({json.dumps(lease)})")
            check(page.is_visible("#showHid"), f"[{mode}] search hides toggled-off types and offers 'Show them'")
            page.click("#showHid")
            check(page.locator("#results .item[data-id]").count() > 0, f"[{mode}] 'Show them' brings hidden results back")
            page.evaluate("window.__nwf.S.filters.hide.well=false; document.querySelector('#results').classList.add('hidden')")
            # a drive the phone paused at "getting route..." gets finished later
            page.evaluate("""(()=>{const w=window.__nwf.wells.find(x=>x.lat); window.__nwf.S.drives.unshift({id:'dpend',date:Date.now()-3600e3,sid:w.sid,well:'x',
              toMiles:null,backMiles:null,round:true,purpose:'work',receipts:[],src:'pending',o:{lat:31.99,lon:-102.08}}); window.__nwf.resumePending();})()""")
            page.wait_for_timeout(1500)
            d = page.evaluate("window.__nwf.S.drives.find(e=>e.id==='dpend')")
            check(d["src"] != "pending" and d["toMiles"] and d["backMiles"] == d["toMiles"], f"[{mode}] paused drive finishes its miles ({d['src']}, {d['toMiles']})")
            check(not console, f"[{mode}] no JS errors {console[:3]}")
            ctx.close()
        b.close()
    srv.shutdown()
    print(f"\n{len(ok)} passed, {len(errors)} failed")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(run())
