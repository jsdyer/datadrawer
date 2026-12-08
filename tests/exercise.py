ready = "#chart circle"


def check(p, w):
    assert len(p.locator("#chart circle").all()) >= 47
    p.locator("#cursor").press("Home")
    assert "2023-01" in p.inner_text("#point")
    with p.expect_download() as f:
        p.click("#csv")
    assert "British Columbia" in f.value.path().read_text()
    p.click("[value=provincialland]")
    p.wait_for_function(
        "document.querySelector('#rows').textContent.includes('SQ-M') || document.querySelector('#rows').textContent.includes('HA')"
    )
    p.fill("#q", "B0067295")
    assert "cedar" in p.inner_text("#seriesName").lower()
    p.reload()
    p.wait_for_function("document.getElementById('series').value==='B0067295'")
    for k in ["licences", "webeditions", "checkpointtime", "parkingspaces", "dropday"]:
        p.click("#drawers [value=" + k + "]")
        p.wait_for_function(
            "k=>new URL(location).searchParams.get('drawer')===k&&!document.getElementById('results').hidden",
            arg=k,
        )
        assert p.locator("#rows tr").count() > 0
