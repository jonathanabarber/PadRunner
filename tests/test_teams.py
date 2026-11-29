"""PadRunner Teams end-to-end with a fake Firebase (tests/fakefb): boss creates company, invites a driver,
sends a job; driver joins, sees it, goes en route -> on location -> done; boss's app + dispatch board update live.
Run: python tests/test_teams.py"""
import os, sys, re
sys.path.insert(0, os.path.dirname(__file__))
import test_app as T
from playwright.sync_api import sync_playwright

FAKE = os.path.join(os.path.dirname(__file__), "fakefb")
CONF = ("window.NWF_CONFIG={googleMapsApiKey:'',startCenter:{lat:31.95,lng:-102.1},startZoom:9,"
        "firebase:{apiKey:'fake',authDomain:'x',projectId:'padrunner-test',appId:'1'}};")

def routes(page):
    page.route("**/config.js", lambda r: r.fulfill(content_type="text/javascript", body=CONF))
    page.route("**/data/wells.json", lambda r: r.fulfill(path=T.SAMPLE, content_type="application/json"))
    page.route("**/data/c/index.json", lambda r: r.fulfill(status=404, body=""))
    def fake(mod):
        return lambda route: route.fulfill(content_type="text/javascript", path=os.path.join(FAKE, mod + ".js"))
    for mod in ("app", "auth", "firestore"):
        page.route(f"https://www.gstatic.com/firebasejs/*/firebase-{mod}.js", fake(mod))

def main():
    T.make_sample(); srv = T.serve(); bad, good = [], []
    def check(c, m): (good if c else bad).append(m); print(("PASS " if c else "FAIL ") + m)
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path="/usr/bin/google-chrome")
        ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                            geolocation={"latitude": 31.99, "longitude": -102.08}, permissions=["geolocation"])
        errs = []
        def mk():
            pg = ctx.new_page(); routes(pg)
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.on("console", lambda m: m.type == "error" and "404" not in m.text and "ERR_" not in m.text and errs.append(m.text))
            pg.on("dialog", lambda d: d.accept())
            pg.goto("http://127.0.0.1:8765/index.html"); pg.wait_for_function("window.__nwf && window.__nwf.wells.length > 0")
            return pg
        boss = mk()
        boss.click(".tabs button[data-view='settings']"); boss.wait_for_selector("#teamCard:not(.hidden)")
        check("padrunner teams" in boss.inner_text("#teamCard").lower(), "Team card shows in More")
        boss.click("#tmOpen"); boss.wait_for_selector("#tmUp")
        boss.click("#tmUp"); boss.fill("#aName", "Jonathan Barber"); boss.fill("#aEmail", "boss@x.com"); boss.fill("#aPw", "secret1"); boss.click("#formSave")
        boss.wait_for_selector("#tmNew"); boss.click("#tmNew"); boss.fill("#cName", "Red Dirt Well Service"); boss.click("#formSave")
        boss.wait_for_selector("#tmShift")
        check("Red Dirt Well Service" in boss.inner_text("#teamCard") and "Admin" in boss.inner_text("#teamCard"), "boss created company and is Admin")
        boss.screenshot(path=f"{T.SHOTS}/team_boss.png")
        boss.click("#tmInvD"); boss.wait_for_selector(".invcode"); code = boss.inner_text(".invcode").strip(); boss.click("#formSave")
        check(re.fullmatch(r"[A-Z0-9]{6}", code) is not None, f"invite code made ({code})")

        drv = mk()
        drv.click(".tabs button[data-view='settings']"); drv.wait_for_selector("#tmOpen, #tmUp")
        if drv.is_visible("#tmOpen"): drv.click("#tmOpen")
        drv.wait_for_selector("#tmUp")
        drv.click("#tmUp"); drv.fill("#aName", "Gary O'Leary"); drv.fill("#aEmail", "gary@x.com"); drv.fill("#aPw", "secret2"); drv.click("#formSave")
        drv.wait_for_selector("#tmJoin"); drv.click("#tmJoin"); drv.fill("#jCode", code.lower()); drv.click("#formSave")
        drv.wait_for_selector("#tmShift")
        check("Driver" in drv.inner_text("#teamCard") and "Invite a driver" not in drv.inner_text("#teamCard"), "driver joined with code (no boss buttons)")
        drv.check("#tmShift"); drv.wait_for_timeout(1200)
        boss.wait_for_timeout(600)
        check("On shift" in boss.inner_text(".tmcrew"), "boss sees driver on shift")

        # boss sends a well to the driver
        sid = boss.evaluate("window.__nwf.wells.find(w => w.lat).sid")
        boss.evaluate(f"window.__nwf.selectWell('{sid}', true)"); boss.wait_for_selector("#bSend")
        boss.click("#bSend"); boss.select_option("#sWho", label=boss.eval_on_selector("#sWho", "s => [...s.options].find(o => o.text.includes('Gary')).text")); boss.fill("#sTime", "05:45"); boss.fill("#sNote", "Gate code 1234, bring the ball valve")
        boss.click("#formSave"); boss.wait_for_timeout(800)
        check("Gary" in boss.inner_text("#sheetBody"), "well card shows the crew assignment")
        drv.wait_for_timeout(800)
        drv.click(".tabs button[data-view='saved']"); drv.click("#jobsSegBtn"); drv.wait_for_selector("#jobList .item.job")
        check("Gate code 1234" in drv.inner_text("#jobList") and "Assigned" in drv.inner_text("#jobList"), "driver's Jobs list has it, with notes")
        drv.screenshot(path=f"{T.SHOTS}/team_driver_jobs.png")
        drv.click("#jobList .item.job"); drv.wait_for_selector(".jobban")
        check("arrive by" in drv.inner_text(".jobban").lower() and drv.input_value("#arrTime") == "05:45", "job banner on well card; Arrive by set from job")
        drv.screenshot(path=f"{T.SHOTS}/team_driver_card.png")
        drv.evaluate(f"window.onNavigateWell('{sid}')"); drv.wait_for_timeout(700)
        boss.wait_for_timeout(500)
        boss.click(".tabs button[data-view='saved']"); boss.click("#jobsSegBtn")
        check("En route" in boss.inner_text("#jobList"), "Navigate -> boss sees En route")
        drv.evaluate(f"window.onArriveWell('{sid}')"); drv.wait_for_timeout(700)
        check("On location" in boss.inner_text("#jobList"), "arrival -> boss sees On location")

        # dispatch board (boss signs in on a fresh tab)
        disp = ctx.new_page(); routes(disp); disp.on("pageerror", lambda e: errs.append(str(e)))
        disp.goto("http://127.0.0.1:8765/dispatch.html"); disp.wait_for_selector("#em")
        disp.fill("#em", "boss@x.com"); disp.fill("#pw", "secret1"); disp.click("#go"); disp.wait_for_selector("#main:not([hidden])")
        txt = disp.inner_text("main")
        check("Gary O'Leary" in txt and "On location" in txt and "Red Dirt" in disp.inner_text("header"), "dispatch board: crew on shift + job status")
        disp.set_viewport_size({"width": 1280, "height": 800}); disp.screenshot(path=f"{T.SHOTS}/team_dispatch.png")

        drv.click(".tabs button[data-view='map']"); drv.evaluate(f"window.__nwf.selectWell('{sid}', true)"); drv.wait_for_selector("#jDone")
        drv.click("#jDone"); disp.wait_for_timeout(900)
        check("Done" in disp.inner_text("#jobs"), "driver taps Job done -> dispatch board shows Done")
        drv.click(".tabs button[data-view='settings']"); drv.uncheck("#tmShift"); boss.wait_for_timeout(600)
        boss.click(".tabs button[data-view='settings']")
        check("Off shift" in boss.inner_text(".tmcrew"), "off shift -> boss sees Off shift (location cleared)")
        check(not errs, f"no JS errors {errs[:3]}")
        b.close()
    srv.shutdown()
    print(f"{len(good)} passed, {len(bad)} failed"); return 1 if bad else 0

if __name__ == "__main__":
    sys.exit(main())
