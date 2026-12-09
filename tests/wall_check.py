"""Exercise both browsing modes without sending analytics or a guess."""

import re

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
    assert "2025-annual-report" in card.get_by_text("Source for 2025").get_attribute(
        "href"
    )
    card.locator("input[type=range]").press("Home")
    assert (
        card.get_by_text("Source for 2012").get_attribute("href").endswith("#page=38")
    )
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


def check_stream(page, url):
    page.goto(url + "?stream=1&seed=47", timeout=90000)
    first = page.locator("#prints article").first
    first.locator(".readout").wait_for(timeout=60000)
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    assert first.locator(".creditLine a").get_attribute("href").startswith("https://")
    # Pass the ordinary wall's stopping point. Distant graphics should be released.
    for n in range(12, 31, 6):
        page.locator("#loadMore").evaluate("e=>e.scrollIntoView()")
        page.wait_for_function(
            "n=>document.querySelectorAll('#prints article').length>=n", arg=n
        )
    page.locator("#pauseStream").click()
    page.locator("#loadMore").evaluate("e=>e.scrollIntoView()")
    page.wait_for_timeout(250)
    assert page.locator("#prints article").count() == 30
    assert page.locator("#prints .picture").count() < 14
    target = page.locator("#prints article").nth(27)
    target.evaluate("e=>e.scrollIntoView()")
    target.locator(".readout").wait_for()
    slug = target.get_attribute("data-slug")
    href = target.locator("h2 a").get_attribute("href")
    assert "?card=" + slug in href
    target.locator("h2 a").click()
    page.wait_for_url(href)
    page.go_back()
    expect(page.locator("#pauseStream")).to_have_text("Resume scroll")
    expect(target).to_have_attribute("data-slug", slug)
    expect(target.locator(".picture")).to_be_in_viewport()
    page.click("#filterStream")
    page.fill("#q", "Dune")
    expect(first).to_have_attribute("data-slug", "dune")
    expect(page.locator("#streamEnd")).to_be_visible()
    first.get_by_text("Check this number", exact=True).click()
    expect(first.locator(".receipt")).to_contain_text("2021-10")
    link = first.locator(".receipt p a")
    assert "checkoutmonth=10" in link.get_attribute("href")
    first.get_by_text("Pin date", exact=True).click()
    first.get_by_text("High", exact=True).click()
    expect(first.locator(".difference")).to_contain_text("higher")
    expect(link).to_have_attribute("href", re.compile(".*checkoutmonth=4.*"))
    page.fill("#q", "Perimeter Institute")
    expect(page.locator("#prints article")).to_have_count(0)
    page.select_option("#sources", "all")
    expect(page.locator("#prints article").first.locator(".readout")).to_be_visible()
    page.goto(url + "?stream=1&card=wheat-canola")
    first.get_by_text("Check this number", exact=True).click()
    expect(first.locator(".receipt p")).to_have_count(2)
    first.locator("input[type=range]").press("Home")
    expect(first.locator(".receipt p")).to_have_count(1)
    expect(first.locator(".receipt")).to_contain_text("v114995671")

    page.goto(url + "?stream=1&via=tools&card=bread-price")
    expect(page.locator("#via")).to_have_value("tools")
    expect(first.locator(".priceSlip a")).to_have_count(5)
    expect(first.locator(".priceSlip")).to_contain_text("4.3¢")
    expect(first.locator(".priceSlip a").first).to_have_attribute(
        "href", re.compile(r"https://publications.gc.ca/.*#page=\d+")
    )
    first.get_by_text("Latest", exact=True).click()
    expect(first.locator(".priceSlip")).to_contain_text("1970")
    origin = first.locator(".fromTool a").first
    expect(origin).to_have_attribute(
        "href", re.compile(r"/yesterdaysgroceries/#s=urban&p=1970&q=bread.1$")
    )
    page.select_option("#via", "tuitiontrail")
    expect(origin).to_have_text("Open in Tuition Trail →")
    assert "via=tuitiontrail" in page.url
    page.goto(url + "?stream=1&card=luna&at=2012-01")
    expect(first.locator(".sameYear")).to_contain_text("2012")
    expect(first.locator(".nameBar").first).to_contain_text("Charlie")
    expect(first.locator(".rankLists > div").last).to_contain_text("Max")
    expect(origin).to_have_attribute(
        "href", re.compile("/petnamewaves/#name=LUNA&year=2012$")
    )
    first.locator("input[type=range]").press("ArrowRight")
    expect(first.locator(".sameYear")).to_contain_text("2013")
    expect(origin).to_have_attribute("href", re.compile("year=2013$"))
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")

    # The local server hosts only this repository. Substitute small image fixtures
    # to exercise selection, alignment and the divider without a network dependency.
    def image(route):
        route.fulfill(
            content_type="image/svg+xml",
            body='<svg xmlns="http://www.w3.org/2000/svg" width="20" height="12"/>',
        )

    def maps(route):
        route.fulfill(
            json={
                "url": "https://example.org/{year}/{y}/{x}",
                "places": [
                    {
                        "area": "CAN002014",
                        "slug": "langley",
                        "title": "Langley",
                        "tiles": [[18, 25]],
                    }
                ],
            }
        )

    page.route("**/radarscenes/data/*.png", image)
    page.route("**/cityglow/maps/*.webp", image)
    page.route("**/cityglow/maps/index.json", maps)
    try:
        # Ordinary scrolling stays on charts. Opening the optional image
        # must carry the selected day into the detailed view.
        page.goto(url + "?stream=1&group=radar")
        images = first.get_by_role("link", name="See satellite images")
        expect(images).to_be_visible()
        expect(first.locator(".passView")).to_have_count(0)
        dates = first.locator("input[type=range]")
        dates.press("Home")
        for _ in range(3):
            dates.press("ArrowRight")
        expect(images).to_have_attribute("href", re.compile("at=2022-05-09"))
        images.click()
        expect(first.locator(".passView img")).to_have_attribute(
            "src", "/radarscenes/data/2022-05-09.png"
        )
        page.goto(url + "?stream=1&card=radar")
        first.get_by_text("Later", exact=True).click()
        expect(first.locator(".passView img")).to_have_attribute(
            "src", "/radarscenes/data/2022-05-09.png"
        )
        expect(origin).to_have_attribute("href", re.compile("2022-05-09"))
        expect(first.locator(".readout")).to_contain_text("2022-05-09")
        page.goto(url + "?stream=1&card=langley-glow")
        slider = first.locator(".nightView input")
        slider.press("End")
        expect(slider).to_have_attribute("aria-valuetext", re.compile("^100%"))
        expect(first.locator(".nightPair img")).to_have_count(2)
    finally:
        page.unroute("**/radarscenes/data/*.png", image)
        page.unroute("**/cityglow/maps/*.webp", image)
        page.unroute("**/cityglow/maps/index.json", maps)

    # The site feed displays the same chart on another route. Its evidence
    # must still resolve inside this archive and follow the selected date.
    page.route(
        "**/feed/example/",
        lambda route: route.fulfill(
            content_type="text/html",
            body='<div id="before"></div><div id="after"></div>',
        ),
    )
    from urllib.parse import urljoin

    try:
        page.goto(urljoin(url, "/feed/example/"))
        page.evaluate(
            """async root=>{
          const {attach}=await import(root+'feed-card.mjs');
          const index=await (await fetch(root+'feed/index.json')).json();
          const card=index.cards.find(c=>c.slug==='bread-price');
          card.group=index.groups[card.k];
          const data=await (await fetch(root+'feed/bread-price.json')).json();
          const update=attach({card,data,before:document.querySelector('#before'),after:document.querySelector('#after'),select:()=>{}});
          update(0);
        }""",
            url,
        )
        expect(page.locator(".priceSlip")).to_contain_text("1914")
        page.locator(".evidence summary").click()
        expect(page.locator(".receipt")).to_contain_text("4.3")
        assert (
            page.locator(".receipt small a")
            .last.get_attribute("href")
            .startswith(url + "data/grocer/")
        )
    finally:
        page.unroute("**/feed/example/")
