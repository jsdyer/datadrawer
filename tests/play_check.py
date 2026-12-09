from playwright.sync_api import expect


def check_play(p, url, out, width):
    l = p.locator
    p.goto(url + "play/?mode=draw&card=ice-cream", timeout=90000)
    expect(l(".sketch")).to_be_visible(timeout=60000)
    assert "4.64" not in l("#stage").inner_text().split("Read the visible history")[0]
    l(".handles input").last.press("ArrowRight")
    p.screenshot(path=out / f"play-{width}.png")
    l(".sketch").click(
        position={"x": int(l(".sketch").bounding_box()["width"] * 0.85), "y": 65}
    )
    p.get_by_text("Reveal the line", exact=True).click()
    expect(l(".answer")).to_contain_text("average absolute miss")
    assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
    l(".result").get_by_text("Similar shapes").click()
    expect(l(".duo .result")).to_have_count(4, timeout=60000)
    l(".overlay select").select_option("2")
    l(".overlay input").press("End")
    expect(l(".overlay p").first).to_contain_text("2025")
    assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
    l("#search").fill("impossiblewordzz")
    p.get_by_text("Deal a chart").click()
    expect(l("#stage")).to_contain_text("No playable")
    p.goto(url + "play/")
    for i in range(5):
        label = [
            "Just reveal it",
            "Reveal the line",
            "Show the dates",
            "Just reveal it",
            "Reveal the line",
        ][i]
        p.get_by_text(label, exact=True).click(timeout=60000)
        expect(l(".answer")).to_be_visible()
        assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
        l("#advance button").click()
    expect(l("#stage h2")).to_have_text("Your five discoveries")
    expect(l("#stage .result")).to_have_count(5)
