"""Checks for the two dedicated Data Drawer timelines at each smoke test width."""
import csv
from urllib.parse import urlsplit, parse_qs


def download(page, button):
    with page.expect_download() as item:
        page.click(button)
    with item.value.path().open(encoding="utf-8", newline="") as stream:
        return list(csv.reader(stream))


def check_deep_climate(page, url):
    page.goto(url + "deep-climate/")
    page.wait_for_selector("#recent")
    page.wait_for_selector("#ready")
    assert page.inner_text("#gas-value") == "190.87 ppm"
    assert "-9.25" in page.inner_text("#ice-value").replace("−", "-")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.click("#pin")
    page.click('[data-age="125000"]')
    page.click('[data-span="40000"]')
    assert "+84.65 ppm" in page.inner_text("#difference")
    assert "+10.36 °C" in page.inner_text("#difference")
    page.reload()
    page.wait_for_selector("#compare")
    assert page.input_value("#age") == "125000"
    assert "outside zoom" in page.inner_text("#pin-title")
    page.click("#switch")
    assert page.input_value("#age") == "21000"
    page.click("#pin")
    assert page.locator("#compare").is_hidden()
    page.locator("#years").fill("2000")
    assert "2000" in page.inner_text("#year")
    assert "drawer=co2&id=mlo&from=1959-01&to=2000-01" in page.get_attribute("#mauna", "href")
    page.click('[data-age="400000"]')
    page.reload()
    page.wait_for_selector("#recent")
    assert page.input_value("#years") == "2000"
    assert len(download(page, "#ice-csv")) == 5801
    assert len(download(page, "#gas-csv")) == 1902
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


def check_debt_service(page, url):
    page.goto(url + "debt-service/")
    page.wait_for_selector("#ready")
    assert page.locator("#table tr").count() == 7
    count = page.locator("#to option").count() + 1
    assert count >= 147
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.click('[data-back="0"]')
    assert page.input_value("#from") == "1990-01"
    assert page.inner_text("#earlier").startswith("1990 Q1")
    page.select_option("#to", "2026-07")
    page.locator("#table button").last.click()
    assert page.input_value("#measure") == "v1001696819"
    assert "v1001757403" in page.locator("#math").text_content()
    query = parse_qs(urlsplit(page.get_attribute("#archive", "href")).query)
    assert query == {"id": ["v1001696819"], "from": ["1990-01"], "to": ["2026-07"], "drawer": ["debtservice"]}
    page.reload()
    page.wait_for_selector("#ready")
    assert page.input_value("#measure") == "v1001696819"
    assert page.input_value("#to") == "2026-07"
    lines = download(page, "#csv")
    assert len(lines) == 1 + count * 7 and lines[7][5] == "v1001757403"
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
