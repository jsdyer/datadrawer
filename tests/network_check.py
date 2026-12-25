"""Public, delayed response sizes. Isolate this fixture from the rest of the tool."""
from playwright.sync_api import expect


def check_network(page, url):
    feed = "**/robotwatch/data/requests.json"
    archive = dict(start="2025-12-20", through="2025-12-22", days=[
        dict(day="2025-12-20", sampled=True, partial=True, bots=[
            dict(family="CoolCode checks", requests=10, bytes=4000),
            dict(family="Second label", requests=20, bytes=4000)]),
        dict(day="2025-12-22", sampled=False, partial=False, bots=[])
    ])
    loads = []
    def fixture(route):
        assert "referer" not in route.request.headers
        loads.append(route.request.url)
        route.fulfill(json=archive)
    page.route(feed, fixture)
    try:
        page.goto(url)
        page.locator("#openWays").click()
        assert not loads
        page.locator('#ways a[href="?view=checks"]').click()
        expect(page.locator("#fileBars")).to_contain_text("89.9% smaller")
        page.select_option("#fileChoice", "1")
        expect(page.locator("#fileBars")).to_contain_text("90.9% smaller")
        expect(page.locator("#dayBars")).to_contain_text("400 B")
        expect(page.locator("#dayBars")).to_contain_text("partial day")
        expect(page.locator("#dayStatus")).to_contain_text("1 of 3 days")
        page.select_option("#familyChoice", "Second label")
        expect(page.locator("#dayBars")).to_contain_text("200 B")
        page.select_option("#endDate", "2025-12-20")
        expect(page.locator("#dayBars .sizeRow")).to_have_count(1)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert len(loads) == 1
    finally:
        page.unroute(feed, fixture)
