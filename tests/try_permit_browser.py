"""Exercise the Vancouver evidence trail after building Data Drawer."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
from threading import Thread
from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def check_permits(page, url):
    route = url.rstrip("/") + "/revisions/"
    trail = page.locator("#permit-trail")
    focus = page.locator("#focus")
    page.goto(route + "?drawer=honey")
    expect(focus).to_be_visible()
    expect(trail).to_be_hidden()
    page.locator('.try a[href*="vanpermits"]').click()
    expect(trail).to_be_visible()
    expect(focus).to_contain_text("609 permit records")
    expect(focus).to_contain_text("608 permit records")
    assert page.locator("#first").input_value() == "3"
    assert page.locator("#last").input_value() == "4"
    expect(trail.locator("h2")).to_be_in_viewport()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.locator("#permit-counts summary").press("Enter")
    expect(trail).to_contain_text("Grandview-Woodland")
    expect(page.locator("#permit-pairs tr")).to_have_count(7)
    expect(page.locator("#permit-pairs tr").first).to_contain_text("2017-03-23")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    entry = page.locator("#permit-id")
    events = page.locator("#permit-events")
    status = page.locator("#permit-status")
    requests = []

    def collect(request):
        requests.append(request.url + (request.post_data or ""))

    page.on("request", collect)
    try:
        entry.fill(" bu467876 ")
        entry.press("Enter")
        expect(events.locator("li").first).to_contain_text("2019-09-18", timeout=20000)
        expect(events.locator("li").first).to_contain_text("No area listed")
        expect(events.locator("li").first).to_contain_text("2027-01-01")
        assert "BU467876" not in page.url.upper()
        entry.fill("BP-2017-00761")
        page.locator("#permit-form button").click()
        expect(events.locator("li").first).to_contain_text("Downtown")
        expect(events.locator("li").first).to_contain_text("2017-03")
        entry.fill("ZZ-9999-77777")
        entry.press("Enter")
        expect(status).to_contain_text("not found")
        expect(events).to_be_hidden()
        entry.fill("<invalid>")
        entry.press("Enter")
        expect(status).to_contain_text("hyphens")
        assert all(k not in req.upper() for req in requests
                   for k in ("BU467876", "BP-2017-00761", "ZZ-9999-77777"))
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    finally:
        page.remove_listener("request", collect)
    trail.locator('.permit-total').last.click()
    expect(focus).to_contain_text("Area unspecified · 2019-09")
    expect(focus).to_contain_text("5 permit records")
    expect(focus).to_contain_text("6 permit records")
    expect(focus).to_be_in_viewport()
    page.locator("#drawer").select_option("honey")
    expect(trail).to_be_hidden()
    expect(focus).to_be_visible()


if __name__ == "__main__":
    root = os.getenv("PERMIT_BUILD_DIR", ROOT / "dist")

    class Quiet(SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=str(root))) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=os.getenv("CHROME_BIN"))
            for width in (320, 390, 1260):
                page = browser.new_page(viewport={"width": width, "height": 844})
                check_permits(page, f"http://127.0.0.1:{server.server_port}/")
                page.close()
                print("Permit history passed at", width)
            browser.close()
        server.shutdown()
