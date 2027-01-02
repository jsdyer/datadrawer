"""Exercise real saved records at desktop and mobile widths, without logging visits."""

from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from functools import partial
import os, shutil
from playwright.sync_api import sync_playwright
from exercise import check, ready
from try_permit_browser import check_permits
from check_oddities import check_oddities
from check_scan import check_scan
from check_thai_debt import check_thai_debt
from wall_check import check_wall, check_stream, check_profiles, check_world, check_digitalnz

root = Path(__file__).resolve().parents[1]


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


server = ThreadingHTTPServer(
    ("127.0.0.1", 0), partial(Quiet, directory=str(root / "dist"))
)
Thread(target=server.serve_forever, daemon=True).start()
live = os.environ.get("CHECK_URL")
url = live or f"http://127.0.0.1:{server.server_port}/"
out = root / "browser-checks"
out.mkdir(exist_ok=True)
with sync_playwright() as p:
    b = p.chromium.launch(
        executable_path=os.environ.get("CHROME_BIN"),
        proxy=(
            {"server": os.environ["HTTPS_PROXY"]}
            if live and os.getenv("HTTPS_PROXY")
            else None
        ),
    )
    for width in (1280, 375):
        c = b.new_context(
            ignore_https_errors=bool(live),
            viewport=dict(width=width, height=900),
            reduced_motion="reduce",
        )
        c.add_init_script(
            "Object.defineProperty(navigator,'globalPrivacyControl',{get:()=>true})"
        )

        def route(r):
            if (
                r.request.method != "GET"
                or "/assets/tool-" in r.request.url
                and not live
            ):
                r.fulfill(status=200, content_type="text/javascript", body="")
            else:
                r.continue_()

        c.route("**/*", route)
        page = c.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(url.rstrip("/") + "/international/?county=53033&start=2010#i5")
        scope = page.locator("#county-chart")
        scope.get_by_text("King County, WA · 2010–2020").wait_for(timeout=9000)
        assert scope.locator("tbody tr").count() == 2
        scope.get_by_label("Washington county").select_option("53073")
        scope.get_by_label("Start year").select_option("1970")
        assert scope.locator("tbody tr").count() == 6
        assert scope.get_by_role("cell", name="100,064").is_visible()
        assert scope.get_by_text("CSV", exact=True).get_attribute("download") == "wa-53073-1970-2020.csv"
        assert scope.evaluate("el => el.scrollWidth <= el.clientWidth + 1")
        from network_check import check_network
        check_network(page, url)
        check_digitalnz(page, url)
        from play_check import check_play
        from urllib.parse import parse_qs, urlsplit
        page.goto(url+"?drawer=localcpi&id=CA-NS&from=2025-10&to=2026-10#explore")
        receipt=page.locator('#exhibitLinks a[href*="/releasereceipt/"]')
        args=parse_qs(urlsplit(receipt.get_attribute("href")).query)
        assert args["vectorAt"] == ["41691513"] and args["period"] == ["2026-10"]
        assert args["from"] == ["2025-10"] and args["captured"][0].endswith("Z")
        page.select_option("#series","CA-HFX")
        assert receipt.count() == 0
        page.goto(url+"?card=p-4f8455fde6b85ca8&at=2026-10&pin=2025-10")
        card_link=page.locator("#prints [data-receipt]").first
        chart=parse_qs(urlsplit(card_link.get_attribute("href")).query)
        assert chart["captured"] == args["captured"] and chart["pin"] == ["2025-10"]
        assert chart["card"] == ["p-4f8455fde6b85ca8"]
        check_play(page,url,out,width)
        from explorer_check import check_explorer
        check_explorer(page,url)
        from focus_check import check_focus
        check_focus(page,url)
        check_wall(page,url)
        check_stream(page,url)
        check_profiles(page,url)
        check_world(page,url)
        from expansion_browser import check_expansion
        from deep_climate_browser import check_deep_climate, check_debt_service
        check_expansion(page,url)
        check_deep_climate(page,url)
        check_debt_service(page,url)
        page.goto(url+"world/?challenge=CA-HFX&end=2022-06&cut=2021-12")
        page.wait_for_selector("#guess-rate")
        assert "8.1%" in page.inner_text("#clue")
        assert "9.1%" not in page.text_content("#challenge")
        assert page.locator("#game-table tr").last.text_content().endswith("Hidden")
        assert len(page.get_attribute('[data-line="local"]',"points").split()) == 18
        assert len(page.get_attribute('[data-line="country"]',"points").split()) == 24
        replay = page.locator("#game-link").evaluate("a=>a.href")
        assert "edition=" in replay and "cut=2021-12" in replay
        page.fill("#guess-rate","7.9")
        page.press("#guess-rate","Enter")
        assert "9.1%" in page.inner_text("#game-answer")
        assert "1.2 percentage points below" in page.inner_text("#game-answer")
        assert len(page.get_attribute('[data-line="local"]',"points").split()) == 24
        assert page.url == replay and "7.9" not in replay
        page.click("#game-answer summary")
        assert "v41692858" in page.inner_text("#game-answer")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.click("#game-answer a")
        page.wait_for_selector("#readings strong")
        assert "9.10%" in page.inner_text("#readings") and "2022" in page.inner_text("#date")
        page.goto(replay)
        page.wait_for_selector("#guess-rate")
        assert page.input_value("#guess-rate") == "4.4"
        assert "9.1%" not in page.text_content("#challenge")
        page.click("#game-options summary")
        page.select_option("#game-area","CA-VAN")
        page.select_option("#game-end","2021-06")
        page.select_option("#game-cut","2021-05")
        page.click("#choose-round button")
        page.wait_for_selector("#prompt:has-text('Vancouver')")
        assert page.locator("#game-table td",has_text="Hidden").count()==1
        page.goto(replay+"0")
        page.wait_for_selector("#status a")
        assert "changed" in page.inner_text("#status") and page.is_hidden("#challenge")
        page.click("#status a")
        page.wait_for_selector("#guess-rate")
        assert page.url == replay
        page.goto(url+"?view=archive", timeout=90000)
        page.locator(ready).first.wait_for(timeout=60000)
        page.screenshot(path=out / f"{width}.png", full_page=True)
        assert page.evaluate(
            "document.documentElement.scrollWidth <= innerWidth"
        ), width
        check(page, width)
        page.goto(
            url + "yearbook/?first=2014&last=2024&group=lakeice&play=winter",
            timeout=90000,
        )
        card = page.locator("#pairs article").first
        card.wait_for(timeout=45000)
        assert (
            "92.3" in card.inner_text()
            and "76.3 percentage points" in card.inner_text()
        )
        assert "from=2014-01&to=2024-01" in card.locator("h2 a").get_attribute("href")
        page.fill("#words", "Ontario")
        page.wait_for_function(
            "document.querySelector('#pairs h2')?.textContent === 'Lake Ontario'"
        )
        assert "words=Ontario" in page.locator("#permalink").get_attribute("href")
        game = page.locator("[data-ending]")
        slider = game.locator("input")
        slider.press("Home")
        assert "2024" not in game.locator("table").text_content()
        game.locator(".end-reveal").click()
        assert "16%" in game.locator('[role="status"]').inner_text()
        assert "2024" in game.locator("table").text_content()
        game.locator(".end-head button").click()
        assert slider.is_enabled()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.goto(
            url
            + "?drawer=phones&id=CAN&from=2001-01&to=2024-01&search=landlines#explore",
            timeout=90000,
        )
        page.locator("#moreYears a[href*=landlines]").first.wait_for(timeout=45000)
        assert "first=2001&last=2024" in page.locator(
            "#moreYears a"
        ).first.get_attribute("href")
        assert page.locator("#askDrawer a[href*=landlines]").count() == 1
        page.goto(url + "yearbook/?place=CAN&at=2006#phones", timeout=90000)
        page.locator("#line-values a").first.wait_for(timeout=45000)
        page.locator("#pairs article").first.wait_for()
        page.wait_for_function(
            "Math.abs(document.querySelector('#phones').getBoundingClientRect().top)<150"
        )
        assert "2005 and 2006" in page.inner_text("#lead")
        page.locator("#line-slider").press("ArrowLeft")
        assert "at=2005" in page.locator("#line-share").get_attribute("href")
        page.click("#jump")
        assert page.input_value("#line-slider") == "2006"
        page.select_option("#economy", "JPN")
        page.wait_for_function(
            "document.querySelector('#lead').textContent.includes('1999 and 2000')"
        )
        assert "id=JPN" in page.locator("#line-values a").first.get_attribute("href")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.goto(url+"world/?topic=prices")
        page.wait_for_selector("#plot svg")
        page.select_option("#b", "DEFOOD")
        page.select_option("#range", "12")
        assert page.locator("#values tr").count() == 13
        page.click("#swap")
        assert "a=DEFOOD" in page.get_attribute("#share", "href")
        def pick_topic(key):
            if page.locator("#topic-picker").is_visible():
                page.select_option("#topic-picker", "?topic="+key)
                page.wait_for_url("**/world/?topic="+key)
            else:
                page.click("#"+key)
        pick_topic("births")
        page.wait_for_selector("#plot svg")
        page.select_option("#b", "NOR")
        page.select_option("#range", "2024")
        page.click("#latest")
        assert "2024" in page.inner_text("#date")
        assert "births" in page.inner_text("#readings")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        pick_topic("rates")
        page.wait_for_selector("#plot svg")
        page.click("#near")
        assert "Equal" in page.inner_text("#gap")
        page.goto(url+"world/?topic=prices&a=CAN&b=BR&range=60")
        page.wait_for_selector("#plot svg")
        assert page.locator("#a option").count() >= 48
        assert "brazilprices" in page.get_attribute("#second-record","href")
        page.select_option("#a","PH-RICE")
        page.select_option("#b","PH-LOW-RICE")
        assert "lowest 30%" in page.inner_text("#explain")
        page.select_option("#a", "CA-VAN")
        page.select_option("#b", "HK")
        assert "Hong Kong" in page.inner_text("#source-note")
        page.click("#canada")
        assert page.input_value("#a") == "CAN" and page.input_value("#b") == "HK"
        pick_topic("fisheries")
        page.wait_for_selector("#plot svg")
        assert "tonnes" in page.inner_text("#readings")
        page.select_option("#a","CA-SWO")
        page.select_option("#b","SPC-SWO")
        assert "assessment" in page.inner_text("#readings")
        pick_topic("oil")
        page.wait_for_selector("#plot svg")
        assert "Norway" in page.inner_text("#readings")
        page.click("#canada")
        assert page.input_value("#a") == "CAN"
        pick_topic("sales")
        page.wait_for_selector("#plot svg")
        assert "reports" in page.inner_text("#readings")
        pick_topic("municipal")
        page.wait_for_selector("#plot svg")
        assert "Cape Town" in page.inner_text("#readings")
        assert "National Treasury" in page.inner_text("#source-note")
        page.select_option("#a","CA-BC")
        page.select_option("#b","CA-ON")
        assert "local sector" in page.inner_text("#explain")
        pick_topic("banknotes")
        page.wait_for_selector("#plot svg")
        assert "Bank of Japan" in page.inner_text("#source-note")
        assert "CAD" in page.inner_text("#readings") and "JPY share" in page.inner_text("#readings")
        page.get_by_text("View the numbers", exact=True).click()
        assert "MACCV2@01 / MACCV2" in page.inner_text("#values")
        export = page.locator("#csv").evaluate("async a => (await fetch(a.href)).text()")
        assert "JP-10000_denomination_value" not in export and "JP-10000_total_notes_value" not in export
        assert "CA-100_denomination_value" in export and "JPY,MACCV2@01" in export
        pick_topic("births")
        page.wait_for_selector("#plot svg")
        page.select_option("#a","CA-ON")
        page.select_option("#b","KOR")
        assert "filing month" in page.inner_text("#explain")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        pick_topic("cars")
        page.wait_for_selector("#plot svg")
        assert "cars" in page.inner_text("#readings") and " of " in page.inner_text("#readings")
        pick_topic("mines")
        page.wait_for_selector("#plot svg")
        assert "tonnes" in page.inner_text("#readings")
        if page.locator("#example-picker").is_visible():
            page.select_option("#example-picker", label="Gold")
        else:
            page.click("button:text-is('Gold')")
        assert "kg" in page.inner_text("#readings")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        pick_topic("morocco")
        page.wait_for_selector("#plot svg")
        page.select_option("#a", "FRA")
        assert page.locator("#b option[value=AGA]").count() == 0
        assert "guest nights" in page.inner_text("#finding")
        pick_topic("cape")
        page.wait_for_selector("#plot svg")
        assert page.locator("#a option").count() >= 7
        assert "radarscenes/africa/?month=" in page.get_attribute("#surface", "href")
        page.select_option("#b", "bergriver")
        assert page.locator("#surface").is_hidden()
        pick_topic("policy")
        page.wait_for_selector("#plot svg")
        page.select_option("#b","ARG")
        assert page.locator("#plot polyline").count() > 2
        page.goto(url+"households/?country=KE&survey=KE2022DHS&item=mobile")
        page.wait_for_function("document.body.innerText.includes('93.5')")
        assert page.locator("#country option").count() >= 77
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.goto(url+"compare-places/?topic=world&metric=annualcpi&a=CAN&b=TUR")
        page.wait_for_selector("#lines path")
        assert " pp" in page.inner_text("#headline")
        assert page.locator("#amount").get_attribute("aria-pressed") == "true"
        page.click("#percent")
        assert "pp" in page.inner_text("#cards")
        page.goto(url+"compare-places/?topic=world&metric=internet&a=KEN&b=IND&challenge=1")
        page.locator("#answers button").first.wait_for()
        assert "higher percentage change" in page.inner_text("#question")
        assert "smaller percentage drop" in page.inner_text("#game")
        page.locator("#answers button").first.click()
        assert page.evaluate("document.activeElement.id") == "question"
        assert page.locator("#cards article").count() == 2
        assert page.locator("#measure option").count() >= 19
        assert not page.locator("#feedback").is_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.goto(url+"new-charts/eclipse/")
        page.locator("#lab").wait_for()
        assert page.inner_text("#solar") == "80 MW"
        assert page.inner_text("#demand") == "15,930 MW"
        page.locator('[data-view=demand]').click()
        page.locator("#next").click()
        assert page.inner_text("#demand") == "15,219 MW"
        page.locator("#reset").click()
        page.locator('[data-view=mondays]').click()
        assert "Only April 8" in page.inner_text("#hint")
        page.locator("#pairs button").first.click()
        assert page.input_value("#day") == "1"
        page.reload()
        page.locator("#lab").wait_for()
        assert page.input_value("#day") == "1"
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.goto(url+"new-charts/#spring")
        page.select_option("#pair-display select[name=region]", "ON")
        page.select_option("#pair-display select[name=a]", "ON-ice-ice-off")
        page.select_option("#pair-display select[name=b]", "ON-frog-spring-peeper")
        page.locator(".pair-lines button").last.click()
        assert "row=" in page.url
        page.reload()
        page.wait_for_selector(".pair-fact")
        assert page.input_value("select[name=region]") == "ON"
        assert page.locator(".pair-lines button").last.get_attribute("aria-pressed") == "true"
        for pair, label in (("camps", "Labour Day"), ("peaks", "river peaked")):
            page.click("#" + pair)
            page.wait_for_selector(".pair-fact")
            assert label in page.inner_text(".pair-fact")
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.goto(url+"tool-apis/?scope=signup")
        page.wait_for_selector("#apiFilter:enabled")
        assert "DataStream" in page.inner_text("#companionList")
        page.select_option("#scope","open")
        page.fill("#apiFilter","FAOSTAT")
        assert "Harvest Compare" in page.inner_text("#companionList")
        page.fill("#apiFilter","setlist.fm")
        assert page.locator("#companionList li").count()==0
        page.fill("#apiFilter","")
        page.select_option("#scope","recent")
        page.fill("#apiFilter","SunriseSunset.io")
        assert "SunriseSunset.io" in page.inner_text("#companionList")
        page.fill("#apiFilter","")
        page.select_option("#scope","picks")
        assert page.locator("#tryTools a").count()>=10
        assert page.locator("#tryTools a").first.get_attribute("href").endswith("portals/#a=BC&b=UK&q=water")
        page.select_option("#facet","datasetexplorer")
        assert page.locator("#tryTools").is_hidden()
        assert page.locator("#companionList li").count()==20
        page.fill("#apiFilter","Japan")
        assert page.locator("#companionList li").count()==1
        assert "G-Spatial" in page.inner_text("#companionList")
        page.reload()
        page.wait_for_selector("#apiFilter:enabled")
        assert page.input_value("#facet")=="datasetexplorer"
        page.click("#clearFilter")
        page.select_option("#scope","access")
        assert "Météo-France" in page.inner_text("#companionList")
        assert "Prize Paths" not in page.inner_text("#companionList")
        page.select_option("#scope","ideas")
        for slug in ("prizepaths", "chordsteps", "openingdiary", "pinballyears"):
            assert page.locator(f"#companionList a[href='https://coolcode.ca/{slug}/']").count()==1
        page.select_option("#facet", "pinballyears")
        assert "Pinball Map access is pending" in page.inner_text("#companionList")
        page.select_option("#scope", "api")
        page.fill("#apiFilter", "pinball")
        assert page.locator("#companionList li").count()==0
        page.fill("#apiFilter", "Chess.com")
        assert page.locator("#companionList a[href*='github.com/jsdyer/openingdiary/blob/']").count()>=1
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        check_thai_debt(page, url)
        check_permits(page, url)
        check_oddities(page, url)
        check_scan(page, url)
        assert not errors, errors
        c.close()
    b.close()
server.shutdown()
