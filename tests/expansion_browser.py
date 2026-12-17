"""Routed selections and handoffs for the Data Drawer expansion, at both widths."""
from urllib.parse import parse_qs, urlsplit


def check_expansion(page, url):
    # The calling smoke test collects page errors. Inspect outgoing destinations
    # without visiting another CoolCode tool or requesting a publisher's files.
    def visit(path, ready):
        response = page.goto(url + path)
        assert response and response.ok, (path, response and response.status)
        page.wait_for_selector(ready)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), path

    def link(selector, **params):
        target = page.locator(selector).first.get_attribute("href")
        values = parse_qs(urlsplit(target).query)
        for name, value in params.items():
            assert values.get(name) == [value], (selector, target)
        return target

    visit("life-in-minutes/?activity=Sleep&slot=96", "#clock")
    assert page.inner_text("#face") == "8:00 am"
    assert page.inner_text("#v0") == "27.3%" and page.inner_text("#v1") == "38%"
    assert link("#drawer", card="canada-day").endswith("Sleep%7E96")
    page.click("#game")
    assert page.inner_text("#v1") == "?" and page.is_hidden("#timeline")
    page.click("#reveal")
    assert "You guessed" in page.inner_text("#diff") and "%" in page.inner_text("#v1")

    visit("building-energy/?site=tpl-AB&year=2024&metric=ghg", "#result")
    assert "Albion" in page.inner_text("#title") and "2024" in page.inner_text("#period")
    link("#timeline", drawer="onbuildingghg", id="library")
    page.click("#energy")
    link("#timeline", drawer="onbuildingenergy", id="library")

    visit("emissions/?id=agriculture&from=2005&to=2023", "#report")
    assert "Mt" in page.inner_text("#change")
    link("#archive", drawer="caemissions", id="agriculture", to="2023-01")
    assert "revisions/" in link("#review", drawer="caemissions", period="2023-01", id="agriculture")

    visit("measurement/?year=2024&sector=fishing&sort=devices", "#app")
    assert "Fishing" in page.inner_text("#sector") and page.is_visible("#duplicate")
    trend = link("#trend", drawer="measures", id="fishing")
    span = parse_qs(urlsplit(trend).query)
    assert span["from"] == ["2024-01"] and span["to"][0] >= "2025-01"
    page.click("#rate")
    link("#share", sector="fishing", sort="value")

    visit("minerals/?metal=copper&form=322&month=2024-12", "#lab")
    assert "Unwrought copper" in page.inner_text("#summary")
    link("#trade", drawer="camineraltrade", id="X322", compare="M322")
    page.select_option("#form", "152")
    link("#trade", id="X152", compare="M152")
    link("#share", metal="copper", month="2024-12", form="152")

    visit("rail-freight/?commodity=3&unit=cars&month=2025-01", "#analysis")
    assert "rail cars" in page.inner_text("#headline")
    page.select_option("#unit", "tonnes")
    assert "tonnes" in page.inner_text("#headline")
    link("#timeline", drawer="railfreight", id="ea03", compare="we03", to="2025-01")
    link("#share", commodity="3", unit="tonnes", month="2025-01")

    visit("revisions/?drawer=honey&period=2025-01&id=v47879&earlier=0&later=1", "#focus")
    focus = page.inner_text("#focus")
    assert "Honey production" in focus and "631,000 lb" in focus
    link("#links a", drawer="honey", id="v47879", to="2025-01")

    visit("revisions/?view=recent", "#recent-list .change")
    page.select_option("#collection", "honey")
    page.fill("#find", "Canada 2025 production")
    assert page.locator("#recent-list .change").count() == 1
    assert "-631,000 lb" in page.inner_text("#recent-list")
    assert "find" not in parse_qs(urlsplit(page.url).query)
    assert parse_qs(urlsplit(page.url).fragment)["find"] == ["Canada 2025 production"]
    link("#recent-list a", drawer="honey", period="2025-01", id="v47879", earlier="0", later="1")
    with page.expect_download() as saved:
        page.click("#recent-download")
    assert '"-631000"' in saved.value.path().read_text()
    page.click("#recent-list a")
    page.wait_for_selector("#focus")
    page.click("#open-recent")
    page.wait_for_selector("#recent-list .change")
    assert page.input_value("#collection") == "honey"
    assert page.input_value("#find") == "Canada 2025 production"
    page.fill("#find", "No results whatsoever")
    assert page.is_disabled("#recent-download")
    visit("revisions/?drawer=caemissions&period=2020-01&id=canada", "#focus")
    page.click("#adjacent")
    assert int(page.input_value("#last")) - int(page.input_value("#first")) == 1
    link("#links a:nth-child(2)", drawer="caemissions", earlier=page.input_value("#first"))
    page.click("#range")
    assert page.input_value("#first") == "0"

    visit("waste/?area=59&year=2024&material=All+organic+materials", "#viewer")
    assert "British Columbia" in page.inner_text("#headline")
    assert "All organic materials" in page.inner_text("#detail")
    assert "/depotfinder/" in page.get_attribute("#depot", "href")
