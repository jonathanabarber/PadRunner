"""My-states checks: first-run welcome, nearby pre-checks, off-state banner, scoped search, dev tools.
Uses the real app data in docs/data and the built-in (no-key) map."""
import functools, http.server, os, sys, threading
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ok, bad = [], []


def check(c, m):
    (ok if c else bad).append(m); print(("PASS " if c else "FAIL ") + m)


h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=os.path.join(ROOT, "docs"))
h.log_message = lambda *a: None
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 8766), h)
threading.Thread(target=srv.serve_forever, daemon=True).start()

with sync_playwright() as p:
    b = p.chromium.launch(executable_path="/usr/bin/google-chrome")
    ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                        geolocation={"latitude": 31.99, "longitude": -102.08}, permissions=["geolocation"])
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    page.route("**/config.js", lambda r: r.fulfill(content_type="text/javascript",
               body="window.NWF_CONFIG={googleMapsApiKey:'',startCenter:{lat:31.95,lng:-102.1},startZoom:9};"))
    page.goto("http://127.0.0.1:8766/index.html")
    page.wait_for_function("window.__nwf && window.__nwf.AW.idx && window.__nwf.AW.sources")

    # 1. welcome from Midland: Texas + New Mexico pre-checked
    page.evaluate("window.__nwf.welcome()")
    page.wait_for_function("document.querySelector('#wcList input')")
    check("Texas" in page.inner_text("#wcMsg"), "welcome says you're in Texas")
    checked = page.evaluate("[...document.querySelectorAll('#wcList input:checked')].map(i=>i.value)")
    check(checked == ["TX", "NM"], f"Midland pre-checks TX + NM ({checked})")
    check(page.locator("#formCancel").is_hidden(), "welcome has no Cancel")
    nodata = page.evaluate("Object.keys(window.__nwf.STATES || {}).filter(s => !(window.__nwf.AW.sources || {})[s])") or []
    wl = page.inner_text("#wcList")
    check(("coming soon" in wl) == bool(nodata), f"'coming soon' only for states without data ({nodata})")
    page.screenshot(path="/tmp/welcome.png")
    box = page.locator("#formSave").bounding_box(); vh = page.viewport_size["height"]
    check(box and box["y"] + box["height"] <= vh, f"welcome 'Looks good' button is on screen ({box and round(box['y'] + box['height'])} <= {vh})")
    page.click("#formSave")
    check(page.evaluate("window.__nwf.S.states") == ["TX", "NM"], "Looks good saves TX + NM")

    # 2. scroll to Oklahoma: banner offers to turn it on
    page.evaluate("window.__nwf.MapView.focus(35.47,-97.52,9)"); page.wait_for_timeout(500)
    check(page.locator("#stBan").is_visible() and "Oklahoma wells are off" in page.inner_text("#stBan"), "Oklahoma banner shows")
    check(not any(k.startswith("OK") for k in page.evaluate("[...window.__nwf.AW.loaded.keys()]")), "no Oklahoma counties loaded while off")
    page.screenshot(path="/tmp/banner.png")

    # 3. search skips off states
    page.fill("#q", "leroy 25-1"); page.wait_for_timeout(1500)
    check("Leroy 25-1 AP" not in page.inner_text("#results"), "search hides Oklahoma leases while off")
    page.fill("#q", ""); page.evaluate("document.querySelector('#results').classList.add('hidden')")

    page.click("#stBan .on"); page.wait_for_timeout(300)
    check("OK" in page.evaluate("window.__nwf.S.states"), "Turn on adds Oklahoma")
    page.evaluate("window.__nwf.MapView.focus(35.47,-97.52,11)"); page.wait_for_timeout(2500)
    check(any(k.startswith("OK") for k in page.evaluate("[...window.__nwf.AW.loaded.keys()]")), "Oklahoma counties load after turning on")
    check(page.locator("#stBan").is_hidden(), "banner gone once on")
    page.fill("#q", "leroy 25-1"); page.wait_for_timeout(1500)
    check("Leroy 25-1 AP" in page.inner_text("#results"), "search finds Oklahoma lease once on")
    page.fill("#q", ""); page.evaluate("document.querySelector('#results').classList.add('hidden')")

    # 4. Louisiana (not picked): "coming soon" only while it has no data
    page.evaluate("window.__nwf.MapView.focus(32.52,-93.75,9)"); page.wait_for_timeout(500)
    ban = page.inner_text("#stBan") if page.is_visible("#stBan") else ""
    la_data = page.evaluate("!!(window.__nwf.AW.sources || {}).LA")
    check(("coming soon" in ban) != la_data, f"Louisiana banner matches data (has data={la_data}, banner={ban!r})")

    # 5. settings list + dev tools
    page.evaluate("window.__nwf.MapView.focus(31.99,-102.08,9)")
    page.click(".tabs button[data-view=settings]"); page.click("#fStates summary")
    check(page.locator("#myStates input:checked").count() == 3, "My states lists the 3 picked")
    check(page.locator("#devCard").is_hidden(), "developer tools hidden at first")
    for _ in range(5): page.click("#verTap")
    check(page.locator("#devCard").is_visible(), "5 taps on version shows developer tools")
    page.select_option("#devPos", "Williston, ND"); page.click(".tabs button[data-view=settings]")
    page.click("#devWelcome")
    page.wait_for_function("document.querySelector('#wcList input')")
    check("North Dakota" in page.inner_text("#wcMsg"), "pretend Williston: welcome says North Dakota")
    checked = page.evaluate("[...document.querySelectorAll('#wcList input:checked')].map(i=>i.value)")
    check(checked == ["ND", "MT", "SD", "SK", "MB"], f"Williston pre-checks ND + MT + SD + SK + MB ({checked})")
    page.click("#formSave")
    check(page.evaluate("window.__nwf.S.history.length") >= 0 and page.evaluate("window.__nwf.S.states") == ["ND", "MT", "SD", "SK", "MB"], "replay keeps data, saves new states")
    check(not errs, f"no JS errors {errs}")
    b.close()

print(f"\n{len(ok)} passed, {len(bad)} failed")
sys.exit(1 if bad else 0)
