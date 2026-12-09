"""Exercise both browsing modes without sending analytics or a guess."""

from playwright.sync_api import expect


def check_wall(page, url):
    page.goto(url, timeout=90000)
    card = page.locator(".printCard").first
    card.locator(".readout").wait_for(timeout=60000)
    assert card.locator("img").evaluate(
        "async i=>{await i.decode();return i.naturalWidth>0}"
    )
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    slug = card.get_attribute("data-slug")
    page.click("#shuffle")
    assert card.get_attribute("data-slug") != slug
    page.fill("#q", "Shubenacadie")
    expect(page.locator("[data-slug=groundhog]")).to_be_visible()
    page.goto(url + "?card=perimeter-talks")
    expect(card.locator(".readout")).to_contain_text("288")
    card.locator("input[type=range]").press("ArrowLeft")
    expect(card.locator(".readout")).to_contain_text("Eight months")
    assert "2025-annual-report" in card.get_by_text("Source for 2025").get_attribute("href")
    card.locator("input[type=range]").press("Home")
    assert card.get_by_text("Source for 2012").get_attribute("href").endswith("#page=38")
    assert card.locator('a[href*="/sciencearcade/quantum-computer/"]').count()
    page.goto(url + "?q=FRED")
    expect(page.locator("[data-slug=eggs-dozen]")).to_be_visible(timeout=20000)
    expect(page.locator("[data-slug=eclipses]")).to_have_count(0)
    page.goto(url + "?card=p-a433d9bc758ce505&at=2017-01")
    expect(card.locator(".readout")).to_contain_text("2017–18 · 41 listed")
    expect(card.locator(".readout")).not_to_contain_text("510")
    expect(card.locator(".byline")).to_contain_text("Original counts")
    card.get_by_text("Which 41 numbers were listed in 2017?").click()
    expect(card.locator("details[open]")).not_to_contain_text("491")
    card.locator("input[type=range]").press("ArrowRight")
    expect(card.locator(".readout")).to_contain_text("CPSC 491")
    expect(card.locator("details[open]")).to_contain_text("491")
    expect(card.locator(".readout")).not_to_contain_text("107")
    page.goto(url + "?card=p-2fd66fd7254d9a94")
    expect(card.locator(".readout")).to_contain_text("CPSC 510")
    page.goto(url + "?card=ferry")
    expect(card.locator(".readout")).to_contain_text("2020-04")
    card.locator("input[type=range]").press("Home")
    assert "at=2017-01" in card.get_by_text("Chart link", exact=True).get_attribute(
        "href"
    )
    card.get_by_text("☆ Save").click()
    if page.locator("#extra").is_visible():
        page.click("#extra")
    page.select_option("#shelf", "saved")
    page.reload()
    expect(card).to_have_attribute("data-slug", "ferry")
    with page.expect_download(timeout=30000) as dl:
        card.get_by_text("Save image").click()
    assert dl.value.path().read_bytes()[:4] == b"\x89PNG"
    page.goto(url + "?guess=1&card=sunspots")
    before_guess = page.url
    card.locator("input[type=number]").fill("42")
    assert not card.locator(".picture").count()
    assert page.url == before_guess
    assert page.url == url + "?guess=1&card=sunspots"
    card.get_by_text("Reveal the ending").click()
    expect(card.locator(".answer")).to_contain_text("You guessed 42")
    expect(card.locator(".picture img")).to_be_visible()
    expect(card.locator(".follow a")).to_have_attribute("href", url + "?card=eclipses")
    card.get_by_text("Try again").click()
    assert not card.locator(".answer").count()
    page.goto(url + "#find")
    page.locator("#gallery a").first.wait_for(timeout=60000)
