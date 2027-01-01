"""Public-source cases and the local permit comparison at phone and desktop widths."""
from playwright.sync_api import expect


def check_oddities(page, url):
    cases = page.locator("#index a")
    page.goto(url.rstrip("/") + "/oddities/")
    expect(page.locator("#forecast")).to_be_visible()
    expect(page.locator("article:visible")).to_have_count(1)
    routes = cases.evaluate_all("links => links.map(a => a.hash)")
    matches = page.locator("#vancouver #matches")
    assert len(routes) == len(set(routes)) >= 8
    for fragment in routes[1:] + [routes[0]]:
        if page.locator("#pick").is_visible():
            page.select_option("#pick", fragment)
        else:
            page.locator(f'#index [href="{fragment}"]').click()
        expect(page.locator(fragment)).to_be_visible()
        expect(page.locator("article:visible")).to_have_count(1)
        expect(page.locator("#index a[aria-current]")).to_have_attribute("href", fragment)
        assert page.locator(f"{fragment} footer a").count() >= 2
        if fragment == "#vancouver":
            expect(matches).to_have_text("1–8 of 433", timeout=16000)
            rates = page.locator("#vancouver .shares strong")
            expect(rates).to_have_text(["52.7%", "0.53%"])
            assert rates.evaluate_all("els => els.every(el => el.offsetHeight <= Math.ceil(parseFloat(getComputedStyle(el).lineHeight)))")
            page.locator("#vancouver details").first.locator("summary").click()
            expect(page.locator("#vancouver details").first).to_contain_text("359 of 433")
            page.click("#next")
            expect(matches).to_have_text("9–16 of 433")
            page.select_option("#where", "same")
            expect(page.locator("#results tr")).to_have_count(2)
            page.select_option("#where", "all")
            page.fill("#permit", "bu468027")
            expect(page.locator("#results tr")).to_have_count(1)
            expect(page.locator("#results")).to_contain_text("2017-06-07")
            expect(page.locator("#results")).to_contain_text("2017-01-11")
            assert "bu468027" not in page.url.lower()
            page.fill("#permit", "BU467876")
            expect(matches).to_have_text("No matching changes")
            page.fill("#permit", "")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), fragment
    page.click("#forward")
    expect(page.locator("#vancouver")).to_be_visible()
    page.go_back()
    expect(page.locator("#forecast")).to_be_visible()
