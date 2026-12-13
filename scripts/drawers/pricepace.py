"""Year-over-year CPI rates from the Destatis public table and Bank of Canada Valet."""

from datetime import date
import json
import re

from bs4 import BeautifulSoup
from drawers import get, now, row


SERIES = "STATIC_TOTALCPICHANGE"
MONTHS = "January February March April May June July August September October November December".split()
CAPTION = "Consumer price index for Germany % changes on the previous year"
HEADINGS = ["Year, month", "Consumer price index overall", "Food and non-alcoholic beverages 01"]


def text(cell):
    return " ".join(cell.get_text(" ", strip=True).split())


def percent(raw, *, destatis=False):
    value = str(raw).strip().replace("−", "-")
    # Destatis denotes exact zero by a dash. Blanks, dots and withheld
    # values must never silently turn into zero or a partial comparison.
    if destatis and value in ("-", "–"):
        return 0.0
    if not re.fullmatch(r"[+-]?[0-9]+(?:\.[0-9]+)?", value):
        raise ValueError("Missing or invalid CPI change")
    return float(value)


def monthly(records):
    values = {}
    for month, value in records:
        if month in values:
            raise ValueError(f"Duplicate CPI month {month}")
        values[month] = value
    if not values:
        raise ValueError("No monthly CPI observations")
    previous = None
    for key in sorted(values):
        year, month = map(int, key.split("-"))
        ordinal = 12 * year + month
        if previous is not None and ordinal != previous + 1:
            raise ValueError(f"Gap in CPI history before {key}")
        previous = ordinal
    return values


def germany(html):
    # The site repeats both captions and overall figures across multiple
    # tables. Select by frequency, measure and division, never table number.
    matches = []
    for table in BeautifulSoup(html, "html.parser").find_all("table"):
        if table.caption and text(table.caption) == CAPTION and table.thead:
            headings = table.thead.find_all("th")
            if [text(x) for x in headings[:3]] == HEADINGS and headings[0].get("colspan") == "2":
                matches.append((table.tbody, len(headings) - 1))
    if len(matches) != 1 or not matches[0][0]:
        raise ValueError("Expected one monthly Destatis table for all items and food")
    body, width = matches[0]
    remaining = 0
    for tr in body.find_all("tr", recursive=False):
        heads = tr.find_all("th", recursive=False)
        cells = tr.find_all("td", recursive=False)
        if len(heads) != (1 if remaining else 2) or len(cells) != width:
            raise ValueError("Unexpected Destatis columns or year span")
        if not remaining:
            year = text(heads[0])
            remaining = int(heads[0].get("rowspan", "1"))
            if not re.fullmatch(r"[0-9]{4}", year) or not 1 <= remaining <= 12:
                raise ValueError("Invalid Destatis year or span")
        month = text(heads[-1])
        abbr = heads[-1].find("abbr")
        full = abbr.get("title") if abbr else month
        options = [i for i, name in enumerate(MONTHS, 1)
                   if month in (name[:3], name) and full in (name[:3], name)]
        if len(options) != 1:
            raise ValueError("Invalid Destatis month")
        key = f"{year}-{options[0]:02d}"
        yield key, (percent(text(cells[0]), destatis=True), percent(text(cells[1]), destatis=True))
        remaining -= 1
    if remaining:
        raise ValueError("Truncated Destatis year span")


def canada(doc):
    detail = doc["seriesDetail"][SERIES]
    if (detail["label"] != "Total CPI, percentage change year-over-year (unadjusted)"
            or detail["metadata"]["unit"] != "Percent" or detail["metadata"]["frequency"] != "Monthly"):
        raise ValueError("Unexpected Canadian CPI series or units")
    for item in doc["observations"]:
        stamp = date.fromisoformat(item["d"])
        if stamp.day != 1:
            raise ValueError("Unexpected Canadian CPI date")
        yield stamp.isoformat()[:7], percent(item[SERIES]["v"])


def collect_source(meta, seed, index, errors):
    sources = {s["service"]: s for s in meta["sources"]}
    de_url = sources["Destatis · consumer price table"]["url"]
    ca_url = sources["Bank of Canada Valet"]["url"]
    captured = now()
    de = monthly(germany((seed / "destatis.html").read_bytes() if seed else get(de_url)))
    ca = monthly(canada(json.loads((seed / f"{SERIES}.json").read_bytes() if seed else get(ca_url))))
    # Destatis rotates out a year at a time. Guard the beginning of the
    # overlap as well as the internal gaps checked by monthly().
    if not min(de).endswith("-01") or min(ca) != ca_url.split("?start_date=")[1][:7]:
        raise ValueError("Truncated CPI history")
    labels = meta["labels"]
    for month in sorted(ca.keys() & de.keys()):
        total, food = de[month]
        ca_source = ca_url.split("?")[0] + f"?start_date={month}-01&end_date={month}-01"
        yield month, de_url, [
            row("CAN", labels["CAN"], ca[month], f"{month} · Total CPI, unadjusted · Statistics Canada via Bank of Canada",
                source=ca_source),
            row("DEU", labels["DEU"], total, f"{month} · Overall CPI · Destatis", source=de_url),
            row("DEFOOD", labels["DEFOOD"], food, f"{month} · Food and non-alcoholic beverages, division 01 · Destatis",
                source=de_url),
        ], captured
