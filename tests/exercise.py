ready = "#chart circle"


def check(p, w):
    assert len(p.locator("#chart circle").all()) >= 47
    p.locator("#cursor").press("Home")
    assert "2023-01" in p.inner_text("#point")
    with p.expect_download() as f:
        p.click("#csv")
    assert "British Columbia" in f.value.path().read_text()
    p.click("#collections summary")
    p.click("#drawers [value=provincialland]")
    p.wait_for_function(
        "document.querySelector('#rows').textContent.includes('SQ-M') || document.querySelector('#rows').textContent.includes('HA')"
    )
    p.fill("#q", "B0067295")
    assert "cedar" in p.inner_text("#seriesName").lower()
    p.reload()
    p.wait_for_function("document.getElementById('series').value==='B0067295'")
    p.click("#collections summary")
    for k in ["licences", "webeditions", "checkpointtime", "parkingspaces", "dropday"]:
        p.click("#drawers [value=" + k + "]")
        p.wait_for_function(
            "k=>new URL(location).searchParams.get('drawer')===k&&!document.getElementById('results').hidden",
            arg=k,
        )
        assert p.locator("#rows tr").count() > 0

    p.fill("#search", "Langley")
    p.wait_for_selector("#gallery a[href*='bcmun']")
    assert "Langley, City" in p.inner_text("#gallery")
    assert p.locator("#gallery .onward[href*=census-lens]").count() > 0
    p.locator("#gallery a[href*='15001']").first.click()
    p.wait_for_function("document.getElementById('series').value==='15001'")
    p.select_option("#other", "15002")
    assert "Langley, City" in p.inner_text("#legend")
    assert (
        p.locator("#toolLinks a")
        .first.get_attribute("href")
        .endswith("/census-lens/?left=2021A00055915001&right=2021A00055915002")
    )
    assert p.locator("#figures .paired strong").count() == 2
    assert "Langley, City" in p.inner_text("#figures")
    p.reload()
    p.wait_for_function("document.getElementById('other').value==='15002'")
    assert p.input_value("#search") == "Langley"
    p.fill("#search", "Gov Tracker Census Langley")
    p.wait_for_selector("#gallery a[href*='municipal-langley-township']")
    p.locator("#gallery a[href*='municipal-langley-township']").first.click()
    p.wait_for_function(
        "document.getElementById('series').value==='municipal-langley-township'"
    )
    p.select_option("#other", "municipal-langley-city")
    assert p.locator("#toolLinks a[href*='#visit=']").count() == 2
    for label, key in [
        ("Cookies", "webcookies"),
        ("Outside domains", "webdomains"),
        ("Requests", "webeditions"),
    ]:
        p.get_by_role("button", name=label, exact=True).click()
        p.wait_for_function(
            "key=>new URL(location).searchParams.get('drawer')===key && !document.getElementById('results').hidden",
            arg=key,
        )
        assert p.input_value("#other") == "municipal-langley-city"
        assert p.locator("#toolLinks a[href*='#visit=']").count() == 2
        assert p.locator("#neighbors a[href*='drawer=web']").count() == 2
    p.fill("#search", "sunspots")
    p.locator("#gallery a[href*='drawer=sun&']").first.click()
    p.wait_for_function("document.getElementById('a').value==='1700-01'")
    assert p.locator("#chart circle").count() >= 325
    assert "Aurora Trace" in p.inner_text("#toolLinks")
    p.fill("#search", "climate")
    p.locator("#gallery a[href*='drawer=temp&']").first.click()
    p.wait_for_function("document.getElementById('series').value==='global'")
    assert p.locator("#chart circle").count() > 140
    p.fill("#search", "Washington climate")
    p.locator("#gallery a[href*='drawer=ustemp&']").first.click()
    p.wait_for_selector("#neighbors a[href*='drawer=usrain&']")
    p.select_option("#a", "2020-01")
    p.select_option("#b", "2024-01")
    p.check("#zoom")
    assert p.locator("#chart circle").count() == 5
    share = p.get_attribute("#share", "href")
    assert share.endswith("#explore")
    p.goto(share)
    p.wait_for_function("document.getElementById('zoom').checked")
    assert p.locator("#chart circle").count() == 5
    p.fill("#search", "Nova Scotia migration")
    p.locator("#gallery a[href*='drawer=move&']").first.click()
    p.wait_for_selector("#neighbors a[href*='drawer=pop&']")
    p.select_option("#other", "Nova Scotia-in")
    with p.expect_download() as f:
        p.click("#csv")
    data = f.value.path().read_text()
    assert '"Nova Scotia-in"' in data and '"Nova Scotia"' in data
    assert p.evaluate("document.documentElement.scrollWidth <= innerWidth")
    p.click(".updatesLink a")
    p.wait_for_selector("#updates[open] #updateFilter")
    from urllib.parse import urljoin
    archive = p.url
    p.locator("#updates a[href='./chart-apis/']").click()
    p.wait_for_selector("#apiFilter:enabled")
    assert 'direct APIs' in p.inner_text("#totals")
    p.fill("#apiFilter","GeoNames")
    assert p.locator("#companionList a[href*='snapshots/']").count()
    p.fill("#apiFilter","STM")
    assert not p.locator("#companionList a[href*='transitreceipt']").count()
    p.select_option("#scope","shared")
    p.fill("#apiFilter","aircraft")
    assert p.locator("#companionList a[href*='topic=airports']").count()==1
    p.locator("main a[href='../tool-apis/']").click()
    p.wait_for_selector("#apiFilter:enabled")
    p.fill("#apiFilter","FIRMS")
    assert p.locator("#companionList a[href*='github.com/jsdyer/firefootprints/blob/']").count()
    p.fill("#apiFilter","OpenSky")
    assert "No matching" in p.inner_text("#apiMatches")
    p.click("#otherLists a[href*='scope=planned']")
    p.wait_for_selector('#apiFilter:enabled')
    assert 'Written agreement' in p.inner_text('#companionList')
    p.select_option("#scope","api")
    p.fill("#apiFilter","STM")
    assert p.locator("#otherLists a[href*='scope=feed']").count()==1
    p.select_option("#scope","feed")
    p.fill("#apiFilter","STM")
    assert "GTFS" in p.inner_text("#companionList")
    assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
    p.goto(urljoin(archive,"?view=archive&apis=1&apiQuery=STM#updates"))
    p.wait_for_url("**/tool-apis/?scope=notes&apiQuery=STM")
    p.wait_for_selector("#apiFilter:enabled")
    assert p.input_value("#apiFilter")=="STM"
    p.fill("#apiFilter", "marine salinity")
    assert p.locator("#companionList a[href*='oceanobservatory']").count() >= 1
    p.fill("#apiFilter", "patentattic")
    assert "European Patent Office" in p.inner_text("#companionList")
    p.click("#companionList summary")
    assert "ops.epo.org" in p.inner_text("#companionList")
    for term, page in [("RIDB", "recreationatlas"), ("SaferProducts", "recallradar"), ("NASADEM", "radarscenes"), ("CORDIS", "researchgrants")]:
        p.fill("#apiFilter", term)
        assert p.locator(f"#companionList a[href*='{page}']").count() >= 1
    for term, path in [("NSWWS", "warningreplay/?view=uk"),
                       ("direct GTFS-RT", "transitreceipt/?view=routes&city=stm"),
                       ("Transitland STM", "transitreceipt/?view=routes&city=stm"),
                       ("GHCN-Daily", "weatherarchive/climate/"),
                       ("monthly CORDIS", "researchgrants/?view=europe&eu=canada")]:
        p.fill("#apiFilter", term)
        assert p.locator(f"#companionList a[href*='{path}']").count() >= 1
    p.fill("#apiFilter", "STM")
    assert "apiQuery=STM" in p.locator("#apiShare").get_attribute("href")
    assert "Energy-Charts" not in p.inner_text("#companionList")
    p.fill("#apiFilter", "direct GTFS-RT")
    p.locator("#companionList summary").first.click()
    assert "tripUpdates" in p.inner_text("#companionList")
    p.fill("#apiFilter", "Transitland STM")
    p.locator("#companionList summary").first.click()
    assert p.evaluate("document.documentElement.scrollWidth <= innerWidth")
    p.fill("#apiFilter", "weekly ridb")
    assert "Weekly check" in p.inner_text("#companionList")
    p.fill("#apiFilter", "live govgrade")
    assert "Weekly collection and live search" in p.inner_text("#companionList")
    assert "PageSpeed Insights" not in p.inner_text("#companionList")
    p.fill("#apiFilter", "xyz-no-such-service-here")
    assert "No matching" in p.inner_text("#apiMatches")
    p.fill("#apiFilter", "")
    p.goto(archive)
    p.wait_for_selector("#updates[open] #updateFilter")
    p.fill("#updateFilter", "non-commercial")
    assert "Airport screening queues" in p.inner_text("#updateList")
    p.fill("#updateFilter", "weekly")
    assert "Last successful check" in p.inner_text("#updateList")
    p.reload()
    p.wait_for_selector("#updates[open] #updateFilter")
    assert p.evaluate("document.documentElement.scrollWidth <= innerWidth")
    p.wait_for_selector("#gallery a")
    # A new collection enters the gallery only after its first successful import.
    if p.locator("#scope option[value=maple]").count():
        p.fill("#search", "maple syrup")
        assert "in 1 collection." in p.inner_text("#found")
        assert "Maple syrup production" in p.locator("#gallery a").first.inner_text()
        p.locator("#gallery a[href*='drawer=maple&']").first.click()
        p.wait_for_selector("#neighbors a[href*='drawer=pop&']")
        p.wait_for_function(
            "document.querySelector('#credit').textContent.includes('Adapted from Statistics Canada')"
        )
        with p.expect_download() as out:
            p.click("#csv")
        assert "Statistics Canada Open Licence" in out.value.path().read_text()
    if p.locator("#scope option[value=cal]").count():
        p.fill("#search", "Calgary")
        assert "Calgary Transit ridership" in p.locator("#gallery a").first.inner_text()
        assert p.locator("#gallery a strong").first.inner_text() == "Ridership"
    if p.locator("#scope option[value=cstation]").count():
        p.fill("#search", "Calgary CTrain stations")
        p.locator("#gallery a[href*='drawer=cstation&']").first.click()
        p.wait_for_function(
            "document.querySelector('#credit').textContent.includes('City of Calgary')"
        )
        assert p.locator("#bars button, #chart circle").count() > 0
        if p.locator('#series option[value="City Hall"]').count():
            p.select_option("#series", "City Hall")
            standings = p.locator("#stationStanding")
            assert standings.is_visible()
            before = standings.inner_text()
            if "2025" in standings.locator("h3").inner_text():
                assert "1,097,447 more" in before and "11.3%" in before
                p.select_option("#series", "Somerset-Bridlewood")
                assert "Rank 2 of 45" in standings.inner_text()
            p.fill("#q", "City Hall")
            assert standings.inner_text() == before
            p.fill("#q", "")

    p.select_option("#scope", "")
    p.fill("#search", "")
    if w <= 620:
        assert p.locator("#examples").bounding_box()["height"] < 85
    p.select_option("#kind", "random")
    assert p.is_disabled("#eventYear")
    p.wait_for_selector("#gallery a")
    p.click("#allCharts")
    p.click("#surprise")
    p.wait_for_selector("#gallery .eventBadge")
    initial = p.locator("#gallery a").first.get_attribute("href")
    p.click("#surprise")
    p.wait_for_function(
        "url=>document.querySelector('#gallery a')?.getAttribute('href') && document.querySelector('#gallery a').getAttribute('href')!==url",
        arg=initial,
    )
    shuffled = p.locator("#gallery a").first.get_attribute("href")
    p.reload()
    p.wait_for_selector("#gallery .eventBadge")
    assert p.locator("#gallery a").first.get_attribute("href") == shuffled
    p.fill("#search", "coal")
    p.select_option("#kind", "cross")
    p.fill("#eventYear", "2016")
    p.locator("#gallery a[href*='NGETPUS'][href*='CLETPUS']").first.click()
    p.wait_for_function(
        "document.getElementById('other').value==='CLETPUS' && document.getElementById('a').value==='2015-01'"
    )
    assert p.input_value("#b") == "2016-01"
    assert p.evaluate("document.documentElement.scrollWidth <= innerWidth")
    p.goto(p.get_attribute("#share", "href"))
    p.wait_for_selector("#gallery .eventBadge")
    assert p.input_value("#eventYear") == "2016" and p.input_value("#kind") == "cross"
    p.click("#allCharts")
    p.fill("#search", "Halifax radio")
    assert p.locator("#reading a").first.get_attribute("href").endswith("pdf#page=149")
    p.fill("#search", "cloud consumption")
    assert "/cloud-ledger/stories/statcan-azure/#consumption" in p.locator(
        "#reading a"
    ).first.get_attribute("href")
    if p.locator("#scope option[value=sam]").count():
        p.fill("#search", "groundhog")
        p.locator("#gallery a[href*='drawer=sam&']").first.click()
        p.wait_for_function(
            "document.getElementById('legend').textContent.includes('early springs')"
        )
        assert "Shadow" in p.inner_text("#point")
    if p.locator("#scope option[value=eclipse]").count():
        p.fill("#search", "solar eclipses")
        p.locator("#gallery a[href*='drawer=eclipse&']").first.click()
        p.wait_for_function("document.getElementById('a').value==='1601-01'")
        assert p.input_value("#b") == "2100-01"
        assert "SE2001-2100.html" in p.locator("#point a").first.get_attribute("href")
    assert p.evaluate("document.documentElement.scrollWidth <= innerWidth")
    base = p.url.split("?")[0].split("#")[0]
    p.goto(base + "?drawer=particles&id=E209178#calendar")
    p.locator("#calendar button:enabled").first.click()
    assert "reported hours" in p.inner_text("#calendar")
    url = p.locator('#calendar a[href*="worldview.earthdata.nasa.gov"]').get_attribute(
        "href"
    )
    assert p.input_value("#b") in url and "Thermal_Anomalies" in url
    assert p.evaluate("document.documentElement.scrollWidth <= innerWidth")
    p.locator("#before summary").click()
    p.fill("#organization", "A&B")
    assert p.locator("#orgLinks a").first.get_attribute("href").endswith("#q=A%26B")
    p.goto(
        base + "?drawer=standards&id=passport-actual&compare=passport-target#explore"
    )
    p.wait_for_function(
        "document.querySelector('#legend').textContent.includes('target')"
    )
    for drawer, key, route in [
        ("medtitles", "microplastics", "/researchledger/?view=trends"),
        ("scititles", "wildfire", "/researchledger/?view=trends"),
        ("routetables", "route-views.linx", "/routearchaeologist/?view=collectors"),
        ("radar", "weak", "/radarscenes/#"),
        ("streets", "MAIN+ST", "/licencestreets/#street=MAIN+ST"),
        ("mergers", "all", "/mergerdiary/#year="),
        ("petitions", "e-7850", "/petitionpulse/#id=e-7850"),
        ("outages", "timed", "/powerreturn/"),
    ]:
        p.goto(base + "?drawer=" + drawer + "&id=" + key + "#explore")
        a = p.locator("#toolLinks a").first
        a.wait_for()
        assert route in a.get_attribute("href"), a.get_attribute("href")
        if drawer in ("medtitles", "scititles"):
            p.select_option("#series", "sea-ice")
            p.select_option("#other", "wildfire")
            assert "sea ice" in p.inner_text("#question") and "wildfire" in p.inner_text("#question")
            p.locator("#cursor").press("Home")
            assert "topic=sea-ice&other=wildfire&year=2016" in a.get_attribute("href")
        if drawer == "routetables":
            p.locator("#cursor").press("Home")
            assert "measure=v6&a=route-views.linx&date=2017-01-01" in a.get_attribute("href")
        if drawer in ("radar", "streets", "mergers"):
            p.locator("#cursor").press("Home")
            assert p.locator("#cursor").input_value() == "0"
            assert dict(radar="2022-04-03", streets="1997", mergers="2015")[
                drawer
            ] in a.get_attribute("href")
        assert p.evaluate("document.documentElement.scrollWidth <= innerWidth")
    p.goto(base + "changes/")
    assert p.locator("article").count() > 0
    assert p.evaluate("document.documentElement.scrollWidth <= innerWidth")
