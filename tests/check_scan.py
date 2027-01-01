"""Ensure automatic checks, dated links and recoverable downloads keep working."""
import csv
import gzip
import hashlib
from playwright.sync_api import expect


def check_scan(page, url):
    base = url.rstrip("/") + "/oddities/scan/"
    def visit(params):
        page.goto(base + "?" + params)
        expect(page.locator("#review")).to_be_visible(timeout=25000)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), params

    visit("reason=permit_date&pair=1")
    expect(page.locator("#range")).to_have_text("1–12 of 435")
    page.click("#next")
    expect(page.locator("#range")).to_have_text("13–24 of 435")
    page.fill("#find","bu468027")
    expect(page.locator("#list article")).to_have_count(1)
    expect(page.locator("#list .entries strong")).to_have_text(["2017-01-11","2017-06-07"])
    assert "bu468027" not in page.url.lower()
    with page.expect_download() as export:
        page.click("#export")
    with export.value.path().open(encoding="utf-8-sig") as f:
        records = list(csv.DictReader(f))
    assert len(records) == 1 and records[0]["record_id"] == "BU468027"
    assert records[0]["value"] == "2017-06-07"
    page.click("#clear")
    expect(page.locator("#reason")).to_have_value("focus")
    visit("drawer=honey")
    page.fill("#find", "Quebec 2025")
    expect(page.locator("#list")).to_contain_text("15,611,000")
    visit("reason=standard_target")
    page.fill("#find","2023-2024")
    expect(page.locator("#list")).to_contain_text("CNSC")
    visit("view=files&drawer=vanpermits")
    page.fill("#find", "e245e157abd9f7e2")
    article = page.locator("#list article").first
    with page.expect_download() as download:
        article.locator("a[download]").click()
    data = gzip.decompress(download.value.path().read_bytes())
    assert hashlib.sha256(data).hexdigest() == article.locator("code").inner_text()
    visit("view=errors")
    assert page.locator("#list").inner_text()
    visit("month=2026-12")
    expect(page.locator("#help")).to_contain_text("2026-12 UTC")
    page.fill("#find","Quebec honey 2025")
    expect(page.locator("#list")).to_contain_text("15,611,000")
    page.locator("#coverage summary").click()
    with page.expect_download() as inventory:
        page.locator('#coverage a[download]').click()
    with inventory.value.path().open(encoding="utf-8-sig") as f:
        months = {r["capture_month_utc"]:r for r in csv.DictReader(f) if r["collection"] == "vanpermits"}
    assert months["2026-12"]["file_captures"] == "0"
    assert int(months["2027-01"]["accepted_file_captures"]) >= 3
