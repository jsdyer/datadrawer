from drawers import *
from bs4 import BeautifulSoup
from concurrent.futures import ThreadPoolExecutor
import re

urls = read(Path(__file__).with_name("airports.json"))


def extract(city, b, url, observed):
    soup = BeautifulSoup(b, "html.parser")
    rows = []
    for tr in soup.select("#block-catsawaittimes tr"):
        cells = [" ".join(n.stripped_strings) for n in tr.select("td")]
        if len(cells) != 2:
            continue
        name, band = cells
        band = " ".join(band.split())
        bounds = re.fullmatch(r"(\d+)\s*[–—-]\s*(\d+)\s*min(?:utes)?", band, re.I)
        low, high = map(int, bounds.groups()) if bounds else (None, None)
        if bounds and high < low:
            raise ValueError("Reversed range")
        if not bounds and band.lower() not in [
            "not available",
            "closed",
            "n/a",
            "unavailable",
        ]:
            raise ValueError("Review wait label " + band[:35])
        rows.append(
            row(
                city + "|" + name,
                city + " · " + name,
                high,
                band,
                lower=low,
                source=url,
                read_at=observed,
            )
        )
    if not rows:
        raise ValueError("No checkpoint rows")
    return rows


def collect(seed, index, errors):
    def task(city):
        try:
            b = (seed / ("air" + city)).read_bytes() if seed else get(urls[city])
            return extract(
                city, b, urls[city], mtime(seed / ("air" + city)) if seed else now()
            )
        except Exception as e:
            errors.append(city + " · " + str(e)[:90])
            return []

    with ThreadPoolExecutor(3) as t:
        rows = sum(t.map(task, urls), [])
    stamp = max(r["read_at"] for r in rows)
    yield stamp, "https://www.catsa-acsta.gc.ca/en/current-wait-times", rows, stamp
