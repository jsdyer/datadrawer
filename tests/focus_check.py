"""Check chart enlargement, exact readings, isolated printing and shelf changes."""

from playwright.sync_api import expect


def check_focus(page, url):
    page.goto(url + "?card=ferry")
    expand = page.locator('#prints [data-slug="ferry"] .ddExpand')
    expand.click()
    dialog = page.locator("dialog.ddFocus")
    expect(dialog).to_be_visible()
    assert dialog.evaluate("d => d.scrollWidth <= d.clientWidth")
    dialog.get_by_role("button", name="2× zoom").click()
    chart = dialog.locator(".ddViewport")
    assert chart.evaluate("v => v.scrollWidth > v.clientWidth")
    dialog.get_by_role("button", name="Previous reading").click()
    expect(dialog.locator(".readout")).to_contain_text("2020-03")
    dialog.get_by_role("button", name="Pin date", exact=True).click()
    dialog.get_by_role("button", name="Next reading").click()
    expect(dialog.locator(".difference")).to_contain_text("2020-03")
    page.emulate_media(media="print")
    try:
        page.evaluate("window.dispatchEvent(new Event('beforeprint'))")
        expect(page.locator("#main")).to_be_hidden()
        expect(dialog.locator(".byline")).to_be_visible()
        expect(dialog.locator(".ddCitation")).to_contain_text("at=2020-04&pin=2020-03")
        assert chart.evaluate("v => v.scrollWidth <= v.clientWidth")
    finally:
        page.emulate_media(media="screen")
    page.keyboard.press("Escape")
    expect(expand).to_be_focused()
    expect(page.locator('#prints [data-slug="ferry"] .readout')).to_contain_text("2020-04")
    expand.click()
    expect(dialog.locator(".difference")).to_contain_text("2020-03")
    save = dialog.locator(".actions button").first
    if save.get_attribute("aria-pressed") == "false":
        save.click()
        page.goto(url + "?shelf=saved")
        expand.click()
        save.click()
        expect(dialog).to_have_count(0)
        expect(expand).to_have_count(0)
    page.goto(url + "?card=canada-day")
    page.locator('#prints [data-slug="canada-day"] .ddExpand').click()
    expect(dialog.locator(".exPanel")).to_be_visible()
    expect(dialog.locator(".ddSteps")).to_have_count(0)
    dialog.get_by_role("button", name="Close chart").click()
    expect(page.locator('#prints [data-slug="canada-day"] .exPanel')).to_be_visible()
