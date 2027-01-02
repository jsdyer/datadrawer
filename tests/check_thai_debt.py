"""Check the same saved quarters in the chart wall and record explorer."""
from playwright.sync_api import expect


def check_thai_debt(page, url):
    page.goto(url + "?card=thai-household-debt")
    card = page.locator('[data-slug="thai-household-debt"]').first
    expect(card.locator(".readout")).to_be_visible(timeout=12000)
    card.locator("input[type=range]").press("Home")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.goto(url + "?drawer=thaidebt#explore")
    page.wait_for_selector("#figures .paired")
    assert page.input_value("#series") == "gdp"
    assert page.input_value("#other") == "income"
    assert page.locator("#figures .pairedValue").count() == 4
    page.select_option("#a", "2026-04")
    page.select_option("#b", "2026-07")
    assert "2026 Q2" in page.inner_text("#figures") and "2026 Q3" in page.inner_text("#figures")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.select_option("#other", "")
    assert page.locator("#figures .paired").count() == 0
    assert page.locator("#figures .big").count() == 2
