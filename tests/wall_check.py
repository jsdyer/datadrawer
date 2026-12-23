"""Exercise both browsing modes without sending analytics or a guess."""

import csv
import json
import re

from playwright.sync_api import expect


def check_digitalnz(page, url):
    page.goto(url + "?card=new-zealand-catalogue-decades")
    card = page.locator(".printCard").first
    expect(card.locator(".byline")).to_contain_text("DigitalNZ, National Library of New Zealand")
    expect(card.locator(".readout")).to_contain_text("Images")
    card.locator('input[type="range"]').press("Home")
    expect(card.locator(".readout")).to_contain_text("1850s")
    expect(card.get_by_text("Compare saved counts")).to_have_attribute("href", re.compile("period=1850-01"))
    expect(card.locator('a[href*="api.digitalnz.org"]').first).to_have_attribute("href", re.compile("per_page=0"))
    card.get_by_text("Switch to Newspapers").click()
    expect(card.locator(".readout")).to_contain_text("Newspapers")
    with page.expect_download() as transfer:
        card.get_by_text("Download JSON").click()
    rows = json.loads(transfer.value.path().read_text())
    assert len(rows) == 17 and set(rows[0]) == {
        "decade_start", "decade_end", "newspapers_records", "checked_utc"
    }
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    page.goto(url + "?drawer=nzdecades&id=images&compare=newspapers#explore")
    expect(page.locator("#seriesName")).to_contain_text("Images")
    assert page.locator("#pair").is_hidden() and not page.locator("#other").input_value()
    with page.expect_download() as transfer:
        page.locator("#csv").click()
    rows = list(csv.DictReader(transfer.value.path().read_text().splitlines()))
    assert len(rows) == 17 and set(rows[0]) == {
        "decade_start", "decade_end", "images_records", "checked_utc"
    }


def check_canadian_exports(page, url):
    card = page.locator(".printCard").first
    for slug, reading, source, earliest in [
        ("iqaluit-eggs", "5.22", "priceatlas", "item=eggs-large"),
        ("peace-arch-standard", "94.89%", "borderpulse", "month=2019-04"),
        ("federal-it-target", "44.44%", "servicepromise", "month=2019-04"),
        ("highway-3-november", "4 days", "roadpulse", "year=2006"),
        ("alberta-child-care", "3,087 programs", "carecompass", "month=2021-03"),
    ]:
        page.goto(url + "?card=" + slug)
        expect(card).to_have_attribute("data-slug", slug)
        expect(card.locator(".readout")).to_contain_text(reading)
        link = card.locator(f'a.handoff[href*="/{source}/"]')
        expect(link).to_be_visible()
        card.locator('input[type="range"]').press("Home")
        expect(link).to_have_attribute("href", re.compile(earliest))
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


def check_wall(page, url):
    check_canadian_exports(page, url)
    page.goto(url + "?card=computers-for-schools")
    devices = page.locator('[data-slug="computers-for-schools"]').first
    expect(devices.locator(".readout")).to_contain_text("25,699")
    expect(devices.locator(".readout")).to_contain_text("23,154")
    devices.locator("input[type=range]").press("ArrowLeft")
    expect(devices.locator(".readout")).to_contain_text("29,051")
    with page.expect_download() as transfer:
        devices.get_by_role("link", name="All four device types (CSV)").click()
    rows = list(csv.DictReader(transfer.value.path().read_text().splitlines()))
    assert len(rows) == 6 and rows[0]["Fiscal Year"] == "2021-2022"
    assert rows[0]["Printers"] == "12144" and rows[0]["Monitors"] == "1512"
    page.goto(url, timeout=90000)
    card = page.locator(".printCard").first
    card.locator(".readout, .exPanel").wait_for(timeout=60000)
    if card.locator(".exPanel").count():
        expect(card.locator(".exFoot a").first).to_be_visible()
    else:
        assert card.locator("img").evaluate(
            "async i=>{await i.decode();return i.naturalWidth>0}"
        )
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    slug = card.get_attribute("data-slug")
    page.click("#shuffle")
    assert card.get_attribute("data-slug") != slug
    page.locator("#quickFind").get_by_text("Eggs", exact=True).click()
    expect(card).to_have_attribute("data-slug", "eggs-price")
    expect(card.locator("a.handoff")).to_have_attribute("href", re.compile(r".*priceatlas/\?product=v1353834290&"))
    page.fill("#q", "Halifax inflation")
    expect(page.locator("#prints [data-slug=halifax-vancouver-inflation]")).to_be_visible()
    expect(page.locator("#prints [data-slug]")).to_have_count(1)
    page.fill("#q", "rent in Halifax")
    expect(page.locator("#prints [data-slug=extra-bedroom] a.handoff")).to_have_attribute(
        "href", re.compile(r".*/housing-pulse/\?.*market=Halifax%2C"))
    page.fill("#q", "milk prices")
    expect(page.locator("#relatedPrices a")).to_have_attribute(
        "href", re.compile(r".*/priceatlas/\?product=v1353834283&"))
    page.fill("#q", "ice cores")
    expect(page.locator("#relatedPrices")).to_be_hidden()
    exhibit = page.locator("#relatedExhibits a")
    expect(exhibit).to_be_visible()
    expect(exhibit).to_have_attribute("href", re.compile(r".*/deep-climate/$"))
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    exhibit.click()
    expect(page.locator("h1")).to_contain_text("800,000 years in ice")
    page.goto(url + "?q=CO2")
    expect(page.locator("#relatedExhibits")).to_contain_text("Deep Climate")
    page.fill("#q", "Shubenacadie")
    expect(page.locator("#relatedExhibits")).to_be_hidden()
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
    related = card.locator('a[href*="/sciencearcade/quantum-computer/"]')
    expect(related).to_have_count(1)
    expect(related).to_be_hidden()
    card.get_by_text("Source, context & more links").click()
    expect(related).to_be_visible()
    # Seed 4 puts eggs beyond the first batch in the current collection.
    # Wait for the actual tally. An instantaneous visibility check on the
    # paging button can run before layout or while auto-loading another batch.
    page.goto(url + "?q=economic+history&seed=4")
    tally = page.locator("#tally")
    expect(tally).to_have_text(re.compile(r"^[0-9,]+ charts"), timeout=60000)
    count = int(tally.inner_text().split()[0].replace(",", ""))
    results = page.locator("#prints > article")
    page.wait_for_function(
        """count => {
          if (document.querySelectorAll('#prints > article').length >= count) return true;
          const next = document.getElementById('loadMore');
          next.scrollIntoView({block: 'center'});
          if (!next.hidden && next.getBoundingClientRect().height) next.click();
          return false;
        }""", arg=count, timeout=30000
    )
    expect(results).to_have_count(count)
    expect(page.locator("[data-slug=eggs-dozen] .readout")).to_be_visible(timeout=20000)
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
    page.goto(url + "?shelf=recent&card=extra-bedroom")
    expect(page.locator("#tally")).to_contain_text("Just added")
    expect(card.locator("a.handoff")).to_have_attribute("href", re.compile(r".*housing-pulse/.*market=Halifax.*"))
    page.goto(url + "?card=stanfield-boardings&at=2025-10")
    expect(card.locator(".yearAgo")).to_be_disabled()
    card.locator("input[type=range]").press("ArrowRight")
    card.get_by_role("button", name="Compare with November 2024").click()
    expect(card.locator(".difference")).to_contain_text("2024-11")
    expect(card.get_by_text("Chart link", exact=True)).to_have_attribute("href", re.compile(r".*at=2025-11&pin=2024-11"))
    page.goto(url + "?card=ferry")
    expect(card.locator(".readout")).to_contain_text("2020-04")
    card.locator("input[type=range]").press("Home")
    assert "at=2017-01" in card.get_by_text("Chart link", exact=True).get_attribute(
        "href"
    )
    card.get_by_role("button", name="Pin date", exact=True).click()
    card.locator(".jumps").get_by_text("Latest", exact=True).click()
    comparison = card.get_by_text("Chart link", exact=True).get_attribute("href")
    assert "&pin=2017-01" in comparison and "&at=" in comparison
    card.get_by_text("Chart link", exact=True).click()
    expect(card.locator(".difference")).to_contain_text("34,756")
    expect(card.locator(".jumps")).to_contain_text("Unpin")
    with page.expect_download(timeout=30000) as data:
        card.get_by_text("Download CSV", exact=True).click()
    with data.value.path().open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert rows[0]["series_id"] == "FerryDH" and rows[0]["value"] == "34756"
    assert rows[0]["period_key"] == "2017-01" and rows[-1]["period_key"] in comparison
    card.get_by_text("☆ Save").click()
    if page.locator("#extra").is_visible():
        page.click("#extra")
    page.select_option("#shelf", "saved")
    page.reload()
    expect(card).to_have_attribute("data-slug", "ferry")
    expect(card.locator(".difference")).to_contain_text("34,756")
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
    first.locator(".readout, .exPanel").wait_for(timeout=60000)
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    assert first.locator(".creditLine a, .exFoot a").first.get_attribute("href").startswith("https://")
    # Pass the ordinary wall's stopping point. Distant graphics should be released.
    for n in range(12, 31, 6):
        # Charts expanding above the button can move it away before the next
        # frame. Keep scrolling to the end as a reader would. Never click it.
        page.wait_for_function(
            """n => {
              if (document.querySelectorAll('#prints article').length >= n) return true;
              const end = document.querySelector('#loadMore');
              const box = end.getBoundingClientRect();
              if (box.top >= innerHeight || box.bottom <= 0) end.scrollIntoView();
              return false;
            }""", arg=n
        )
    page.locator("#pauseStream").click()
    page.locator("#loadMore").evaluate("e=>e.scrollIntoView()")
    page.wait_for_timeout(250)
    assert page.locator("#prints article").count() == 30
    assert page.locator("#prints .picture").count() < 14
    target = page.locator("#prints article").nth(27)
    target.evaluate("e=>e.scrollIntoView()")
    target.locator(".readout, .exPanel").wait_for()
    slug = target.get_attribute("data-slug")
    href = target.locator("h2 a").get_attribute("href")
    assert "?card=" + slug in href
    # Leave the heading near the foot of the screen with the preceding
    # chart still visible. Back should show the chart we chose.
    target.locator("h2").evaluate(
        "e => scrollBy(0, e.getBoundingClientRect().top - innerHeight * 0.75)"
    )
    target.locator("h2 a").click()
    page.wait_for_url(href)
    page.go_back()
    expect(page.locator("#pauseStream")).to_have_text("Resume scroll")
    expect(target).to_have_attribute("data-slug", slug)
    expect(target.locator(".picture, .exPanel")).to_be_in_viewport()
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

    # Old collection bookmarks still resolve, without adding tool panels.
    page.goto(url + "?stream=1&via=tools&card=bread-price")
    expect(page.locator("#via, #tryTools, .priceSlip")).to_have_count(0)
    expect(page.locator("#subjectPicker #topic")).to_be_visible()
    expect(first.locator(".creditLine a")).to_be_visible()
    origin = first.get_by_text("Records via Yesterday’s Groceries", exact=True)
    receipt = first.get_by_text("Grocery receipt in The Feed →")
    expect(receipt).to_have_count(1)
    expect(receipt).to_be_hidden()
    first.get_by_text("Latest", exact=True).click()
    first.locator(".moreWays > summary").click()
    expect(receipt).to_have_attribute(
        "href", re.compile("/feed/\\?item=chart-bread-price&at=1970-01$")
    )
    expect(origin).to_have_attribute(
        "href", re.compile(r"/yesterdaysgroceries/#s=urban&p=1970&q=bread.1$")
    )
    page.goto(url + "?stream=1&via=tuitiontrail")
    expect(first.get_by_text("Records via Tuition Trail")).to_have_count(1)
    page.click("#clearWall")
    page.select_option("#topic", "Space")
    expect(first.locator(".caption a")).to_have_text("Space")
    assert "topic=Space" in page.url and "via=" not in page.url
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    # With the shared footer below the button, a fast jump can anchor the
    # viewport to that button and skip all the newly appended charts.
    page.add_style_tag(content=".stream footer {min-height: 110vh}")
    page.locator("#loadMore").evaluate("e=>e.scrollIntoView()")
    page.wait_for_function("document.querySelectorAll('#prints article').length >= 12")
    assert (
        page.locator("#prints article")
        .nth(6)
        .evaluate("e=>e.getBoundingClientRect().bottom > 0")
    )
    page.goto(url + "?stream=1&card=radar")
    expect(first.locator(".readout")).to_be_visible()
    expect(first.locator(".passView, .fromTool, .deeper")).to_have_count(0)
    dates = first.locator("input[type=range]")
    dates.press("Home")
    for _ in range(3):
        dates.press("ArrowRight")
    first.locator(".moreWays > summary").click()
    images = first.get_by_role("link", name="Satellite images in The Feed")
    expect(images).to_have_attribute(
        "href", re.compile(r"/feed/\?item=chart-radar&at=2022-05-09$")
    )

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
    # Exercise the real helper used by the site feed. Its extra views live
    # outside the chart scroll, but the evidence must resolve in Data Drawer.
    from urllib.parse import urljoin

    page.route(
        "**/feed/example/",
        lambda route: route.fulfill(
            content_type="text/html",
            body='<div id="before"></div><div id="after"></div>',
        ),
    )

    def show(slug, at):
        page.goto(urljoin(url, "/feed/example/"))
        page.evaluate(
            """async ([root,slug,at])=>{
          const {attach}=await import(root+'feed-card.mjs');
          const index=await (await fetch(root+'feed/index.json')).json();
          const card=index.cards.find(c=>c.slug===slug);
          card.group=index.groups[card.k];
          const data=await (await fetch(root+'feed/'+slug+'.json')).json();
          const update=attach({card,data,before:document.querySelector('#before'),after:document.querySelector('#after'),select:i=>update(i)});
          window.pick=date=>update(data.points.findIndex(p=>p[0]===date));
          window.pick(at || data.focus);
        }""",
            [url, slug, at],
        )

    try:
        show("radar", "2022-04-27")
        page.get_by_text("Later", exact=True).click()
        expect(page.locator(".passView img")).to_have_attribute(
            "src", "/radarscenes/data/2022-05-09.png"
        )
        origin = page.locator("#after > a")
        expect(origin).to_have_attribute("href", re.compile("2022-05-09"))
        show("langley-glow", None)
        slider = page.locator(".nightView input")
        slider.press("End")
        expect(slider).to_have_attribute("aria-valuetext", re.compile("^100%"))
        expect(page.locator(".nightPair img")).to_have_count(2)
        show("luna", "2012-01")
        expect(page.locator(".nameBar").first).to_contain_text("Charlie")
        expect(page.locator(".rankLists > div").last).to_contain_text("Max")
        expect(origin).to_have_attribute(
            "href", re.compile("/petnamewaves/#name=LUNA&year=2012$")
        )
        page.evaluate("pick('2013-01')")
        expect(page.locator(".sameYear")).to_contain_text("2013")
        expect(origin).to_have_attribute("href", re.compile("year=2013$"))
        show("bread-price", "1914-01")
        expect(page.locator(".priceSlip a")).to_have_count(5)
        expect(page.locator(".priceSlip")).to_contain_text("4.3¢")
        expect(page.locator(".priceSlip a").first).to_have_attribute(
            "href", re.compile(r"https://publications.gc.ca/.*#page=\d+")
        )
        page.locator(".evidence summary").click()
        expect(page.locator(".receipt")).to_contain_text("4.3")
        assert (
            page.locator(".receipt small a")
            .last.get_attribute("href")
            .startswith(url + "data/grocer/")
        )
        page.evaluate("pick('1970-01')")
        expect(page.locator(".priceSlip")).to_contain_text("1970")
    finally:
        page.unroute("**/radarscenes/data/*.png", image)
        page.unroute("**/cityglow/maps/*.webp", image)
        page.unroute("**/cityglow/maps/index.json", maps)
        page.unroute("**/feed/example/")


def check_experiments(page, url):
    page.goto(url + "?stream=1&shelf=interactive&card=canada-day", timeout=90000)
    expect(page.locator("#shelf")).to_have_value("interactive")
    expect(page.locator("#prints article").first.locator(".exPanel")).to_be_visible(timeout=45000)
    card = page.locator("#prints article").first
    for slug in (
        "canada-day",
        "solar-roofs",
        "moving-ground",
        "land-slices",
        "telescope-week",
        "first-estimate",
        "fraser-fields",
        "halifax-freezing",
        "dial-up",
    ):
        page.goto(
            url
            + "?stream=1&card="
            + slug
            + ("&sources=all" if slug == "dial-up" else ""),
            timeout=90000,
        )
        panel = card.locator(".exPanel, .dateProfile")
        panel.wait_for(timeout=45000)
        expect(card.locator(".caption a")).to_be_visible()
        if slug == "telescope-week":
            topic = card.locator(".caption a")
            expect(topic).to_have_text("Space")
            expect(topic).to_have_attribute("href", re.compile(r"[?&]topic=Space(?:&|$)"))
        elif slug == "canada-day":
            panel.get_by_text("Noon", exact=True).click()
            expect(panel).to_contain_text("12:00 pm")
            card.get_by_text("Link to this view").click()
            expect(panel).to_contain_text("12:00 pm")
        elif slug == "solar-roofs":
            expect(panel).to_contain_text("Halifax")
            panel.locator("input[type=search]").first.fill("Whitehorse")
            expect(panel).to_contain_text("Whitehorse")
        elif slug == "first-estimate":
            panel.get_by_text("First release", exact=True).click()
            expect(panel).to_contain_text("2024-11-29")
        elif slug == "fraser-fields":
            panel.locator("input").first.fill("3")
            panel.locator(".pfHistory button").first.click()
            expect(panel.locator("strong").first).to_contain_text("2019")
        elif slug == "halifax-freezing":
            assert panel.locator(".pfFrost b").nth(4).evaluate("b => b.scrollWidth <= b.clientWidth")
            panel.locator("input").fill("45")
            expect(panel.locator(".pfFrost .chosen")).to_have_attribute(
                "title", re.compile("-02-14")
            )
        elif slug == "dial-up":
            panel.locator("select").select_option("3000000")
            expect(panel).to_contain_text(" ms")
        else:
            panel.locator("input[type=range]").fill("13")
            expect(card.get_by_text("Link to this view")).to_have_attribute(
                "href", re.compile("~13$")
            )
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")


def check_profiles(page, url):
    check_experiments(page, url)
    from playwright.sync_api import expect

    for slug in ("moon-size", "ontario-births", "fremont-hours", "dollar-bills"):
        page.goto(url + "?stream=1&card=" + slug, timeout=90000)
        card = page.locator("#prints article").first
        panel = card.locator(".dateProfile")
        panel.wait_for(timeout=45000)
        assert panel.evaluate(
            "p => getComputedStyle(p.querySelector('small')).color === getComputedStyle(p).color"
        )
        if slug == "moon-size":
            panel.locator("input").fill("2026-12-15")
            expect(card.locator(".readout")).to_contain_text("2026-12-15")
            expect(panel.locator("a")).to_contain_text("2026")
            panel.get_by_text("Far and bright").click()
            expect(panel).to_contain_text("equally wide")
        elif slug == "ontario-births":
            expect(panel).to_contain_text("Oct had")
            panel.get_by_text("Per calendar day").click()
            expect(panel).to_contain_text("Sep had")
            panel.locator(".pfFind summary").click()
            jump = panel.locator(".pfFind button").first
            year = jump.inner_text()[:4]
            jump.click()
            expect(card.locator(".readout")).to_contain_text(year)
            expect(panel).to_contain_text("daily average")
        elif slug == "fremont-hours":
            panel.locator(".pfFind summary").click()
            panel.locator(".pfFind button").first.click()
            panel.locator("select").select_option("15")
            expect(panel).to_contain_text("3 pm to 4 pm")
        else:
            panel.get_by_text("Count dollars").click()
            expect(panel).to_contain_text("Billions of US dollars")
        card.locator(".evidence summary").click()
        expect(card.locator(".receipt a").first).to_be_visible(timeout=30000)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


def check_crawl(page, url):
    page.goto(url + "?card=https-web&at=2016-01", timeout=90000)
    card = page.locator(".printCard").first
    panel = card.locator(".dateProfile")
    expect(panel.locator(".crawlDots i")).to_have_count(100, timeout=45000)
    expect(panel.locator(".filled")).to_have_count(14)
    picker = panel.get_by_label("Look inside this year")
    picker.select_option(index=1)
    assert picker.input_value().startswith("CC-MAIN-2016-")
    expect(panel.locator("strong")).not_to_contain_text("13.59%")
    card.locator("input[type=range]").press("End")
    expect(picker).to_have_value("")
    expect(card.locator('a[href*="cc-crawl-statistics/master/plots"]').first).to_be_attached()
    page.goto(url + "?card=read-the-web&at=2023-01")
    expect(panel).to_contain_text("years.", timeout=45000)
    panel.get_by_label("Imagine opening").select_option("1000")
    expect(panel).to_contain_text("days.")
    page.goto(url + "?card=web-inuktitut&at=2026-01")
    expect(panel).to_contain_text("About 1 in", timeout=45000)
    expect(panel.locator(".filled")).to_have_count(0)
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")


def check_directory(page, url):
    page.goto(url + "?view=archive&inputs=open#updates", timeout=90000)
    method = page.locator("#inputMethod")
    expect(method).to_be_enabled(timeout=60000)
    expect(method).to_have_value("open")
    page.locator("#serviceIndex summary").click()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.locator("#serviceIndex").get_by_text("UN System Data Commons", exact=True).click()
    expect(page.locator("#inputService")).to_have_value("UN System Data Commons", timeout=45000)
    items = page.locator("#updateList article")
    expect(items.filter(has_text="directly affected by disasters")).to_have_count(1)
    page.fill("#updateFilter", "UNESCO")
    expect(items).to_have_count(1)
    expect(items).to_contain_text("Researchers per million")
    assert "service=UN+System+Data+Commons" in page.url
    page.locator("#inputShare").click()
    page.reload()
    expect(method).to_be_enabled(timeout=60000)
    expect(items).to_have_count(1)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.fill("#updateFilter", "")
    method.select_option("file")
    page.fill("#updateFilter", "RXI_N.B.CA")
    expect(items.first).to_contain_text("Federal Reserve Board")
    page.fill("#updateFilter", "")
    method.select_option("open")
    page.select_option("#inputService", "NASA JPL Fireball")
    items.get_by_text("Browse 1 chart →").click()
    card = page.locator(".printCard").first
    expect(card.locator(".shareRows > div")).to_have_count(12, timeout=45000)
    card.locator("input[type=range]").press("Home")
    expect(card.locator(".dateProfile")).to_contain_text("1994")
    page.goto(url + "?card=bid-relief&at=2026-01",timeout=90000)
    expect(card.locator(".dateProfile")).to_contain_text("43 of 412",timeout=45000)
    expect(card.locator(".dateProfile")).to_contain_text("50%")
    expect(card.locator('a[href*="gao-27-900747"]').first).to_be_attached()
    page.goto(url + "?card=fcc-internet&at=2025-01",timeout=90000)
    expect(card.locator(".shareRows")).to_contain_text("Internet",timeout=45000)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.goto(url + "?card=research-city&at=2019-01",timeout=90000)
    panel = card.locator(".worldCompare")
    panel.locator("summary").click(timeout=45000)
    expect(panel).to_contain_text("Japan",timeout=45000)
    expect(card.locator('a[href*="data.un.org/core/api/v2/observation"]').first).to_be_attached()


def check_networks(page, url):
    card = page.locator("#prints article").first
    panel = card.locator(".dateProfile")

    def open_chart(slug, date=""):
        page.goto(url+"?card="+slug+("&at="+date if date else ""),timeout=90000)
        panel.wait_for(timeout=60000)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"),slug

    open_chart("bank-doors","1984-01")
    expect(panel).to_contain_text("56,121 offices")
    panel.locator("button").nth(1).click()
    expect(panel).not_to_contain_text("1984 · same scale")
    panel.get_by_role("button",name="Show 1984").click()
    expect(panel).to_contain_text("1984 · same scale")
    panel.get_by_role("button",name="Banks and branches").click()
    expect(panel).to_contain_text("41,625")
    card.locator("input[type=range]").press("Home")
    expect(panel).to_contain_text("1934")
    open_chart("money-relief")
    panel.get_by_role("button",name="Was the response timely?").click()
    expect(panel).to_contain_text("timeliness")
    open_chart("uk-complaints","2026-01")
    expect(panel).to_contain_text("January to June 2026")
    expect(panel.locator("a")).to_have_attribute("href",re.compile("https://www.data.gov.uk/dataset/"))
    expect(panel.locator(".shareRows > div")).to_have_count(5)
    open_chart("routing-table")
    panel.get_by_role("button",name="Index values").click()
    card.locator("input[type=range]").press("Home")
    expect(panel).to_contain_text("2012")
    expect(panel.locator(".shareRows b")).to_have_text(["100","100"])
    open_chart("seattle-routes","2024-01")
    expect(panel).to_contain_text("142")
    expect(card.locator('a[href*="/transit/2024-01-13/00001/routes.json"]').first).to_be_attached()
    open_chart("ferry-months","2020-04")
    expect(panel).to_contain_text("Apr 2019")
    pair=card.locator(".worldCompare")
    pair.locator("summary").click()
    expect(pair).to_contain_text("Cable Car",timeout=20000)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    open_chart("release-days")
    expect(panel.locator(".shareRows > div")).to_have_count(12)
    pair.locator("summary").click()
    expect(pair).to_contain_text("Vue",timeout=20000)
    open_chart("area-code-years","1947-01")
    expect(panel).to_contain_text("Canada")
    open_chart("fire-bill","2021-01")
    expect(panel).to_contain_text("Interior agencies")
    page.goto(url+"?card=network-birthdays",timeout=90000)
    pair.locator("summary").click(timeout=60000)
    expect(pair).to_contain_text("United States",timeout=20000)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


def check_world_data(page, url):
    card = page.locator("#prints article").first
    panel = card.locator(".dateProfile")
    pair = card.locator(".worldCompare")

    def open_chart(slug, date=""):
        page.goto(url + "?card=" + slug + ("&at=" + date if date else ""), timeout=90000)
        panel.wait_for(timeout=60000)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), slug

    open_chart("langley-heat", "2021-01")
    expect(panel.locator(".heatMonths > span")).to_have_count(12)
    card.locator(".evidence summary").click()
    proof = card.locator(".evidence .receipt")
    expect(proof).to_contain_text("ERA5 estimate near Langley", timeout=20000)
    expect(proof.locator('a[href*="archive-api.open-meteo.com"]')).to_have_attribute(
        "href", re.compile("start_date=2021-01-01&end_date=2021-12-31")
    )
    panel.locator("select").select_option("35")
    expect(panel).to_contain_text("at or above 35 °C")
    panel.get_by_role("button", name=re.compile("first peak")).click()
    pair.locator("summary").click()
    expect(pair).to_contain_text("Halifax", timeout=20000)
    expect(pair).to_contain_text("30 °C")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

    open_chart("shopping-online", "2008-01")
    expect(panel).to_contain_text("£4.20 online")
    panel.get_by_role("button", name="Highest share").click()
    expect(panel).to_contain_text("a year earlier")
    pair.locator("summary").click()
    expect(pair).to_contain_text("Mainly food stores", timeout=20000)
    open_chart("nasa-spending", "2025-01")
    expect(panel).to_contain_text("October 2024 to September 2025")
    expect(card.locator('a[href*="/agency/080/budgetary_resources/"]').first).to_be_attached()
    card.locator("input[type=range]").press("Home")
    expect(panel).to_contain_text("October 2016")
    open_chart("leaving-home", "2025-01")
    expect(panel).to_contain_text("Finland")
    expect(panel.locator(".shareRows > div")).to_have_count(3)
    pair.locator("summary").click()
    expect(pair).to_contain_text("Croatia", timeout=20000)

    open_chart("routing-table")
    panel.locator("summary").click()
    chart = panel.get_by_role("link", name="Open IODA charts")
    expect(chart).to_have_attribute("href", "https://ioda.inetintel.cc.gatech.edu/country/CA?from=1657152000&until=1657497600")
    panel.locator("select").select_option("US")
    expect(chart).to_have_attribute("href", re.compile("/country/US"))
    panel.locator("input[type=date]").fill("")
    expect(chart).to_have_count(0)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


def check_world(page, url):
    check_world_data(page, url)
    check_networks(page, url)
    check_directory(page, url)
    check_crawl(page, url)
    page.goto(url + "?card=treasury-debt&at=1843-01", timeout=90000)
    first = page.locator(".printCard").first
    expect(first.locator(".readout")).to_contain_text("1843-01-01", timeout=45000)
    expect(first.locator(".readout")).to_contain_text("1843-07-01")
    page.goto(url + "?card=growth-zero&at=2020-01", timeout=90000)
    compare = first.locator(".worldCompare")
    compare.locator("summary").click()
    expect(compare).to_contain_text("percentage points", timeout=45000)
    expect(compare).to_contain_text("China")
    page.goto(url + "?card=map-anchors&sources=all", timeout=90000)
    first.get_by_label("Old map").select_option("Ho Chi Minh City, Vietnam")
    first.get_by_label("Point A").select_option("3")
    expect(first).to_contain_text(re.compile(r"latitude, longitude\) 10\.\d+, 10[67]\."), timeout=45000)
    expect(first).to_contain_text("metres apart")
    expect(first.locator('a[href*="gallica.bnf.fr"]')).to_have_count(1)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    first.get_by_text("Link to this view").click()
    expect(first.get_by_label("Point A")).to_have_value("3", timeout=45000)
    page.goto(url + "?stream=1&shelf=world&card=bread-bananas", timeout=90000)
    card = page.locator(".printCard").first
    expect(card).to_have_attribute("data-slug", "bread-bananas", timeout=45000)
    panel = card.locator(".worldCompare")
    panel.locator("summary").click()
    panel.locator("input").fill("20")
    card.locator("input[type=range]").press("Home")
    expect(panel).to_contain_text("1980-01")
    expect(panel).to_contain_text("39.92 lb")
    panel.locator("select").last.select_option("APU0000712112")
    expect(panel).to_contain_text("No reading")
    panel.locator("select").last.select_option("APU0000711211")
    expect(panel).not_to_contain_text("No reading")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.goto(url + "?card=india-china", timeout=90000)
    panel.locator("summary").click()
    panel.locator("select").first.select_option("CAN")
    panel.locator("select").last.select_option("USA")
    expect(panel).to_contain_text("Difference")
    panel.get_by_text("Chart this selection over time").click()
    expect(page.locator("#series")).to_have_value("CAN", timeout=45000)
    expect(page.locator("#other")).to_have_value("USA")
    page.goto(url + "?card=money-complaints&at=2019-01", timeout=90000)
    card.locator(".evidence summary").click()
    expect(card.locator(".receipt a[href*=date_received_min]").first).to_have_attribute(
        "href", re.compile("date_received_min=2019-01-01&date_received_max=2019-12-31")
    )
