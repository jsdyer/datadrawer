"""Age of the records listed in Japan's e-Gov law catalogue at each check."""

from collections import Counter, defaultdict
from datetime import date
import json
import time

from drawers import get, now, row

TYPES = {"Act", "CabinetOrder", "MinisterialOrdinance", "Rule", "ImperialOrder"}


def inventory(fetch):
    offset, expected = 0, None
    seen, years = set(), defaultdict(Counter)
    while True:
        page = fetch(offset)
        if expected is None:
            expected = page["total_count"]
        if (page["total_count"] != expected or not page["laws"]
                or page["count"] != len(page["laws"])):
            raise ValueError("Incomplete or changing e-Gov page")
        for item in page["laws"]:
            info = item["law_info"]
            identifier = info["law_id"]
            if not identifier or identifier in seen:
                raise ValueError("Missing or duplicate e-Gov law ID")
            seen.add(identifier)
            year = date.fromisoformat(info["promulgation_date"]).year
            kind = info["law_type"]
            if not kind or not set(kind.split(",")) <= TYPES | {"Constitution"}:
                raise ValueError("Unexpected e-Gov instrument type")
            # A mixed type is one identifier. Never count it in two groups.
            years[year][kind if kind in TYPES else "other"] += 1
            years[year]["total"] += 1
        next_offset = page.get("next_offset")
        if next_offset is None:
            break
        if next_offset != len(seen) or next_offset >= expected:
            raise ValueError("Invalid e-Gov page offset")
        offset = next_offset
    if len(seen) != expected:
        raise ValueError("Incomplete e-Gov catalogue")
    return years


def collect_source(meta, seed, index, errors):
    captured = now()

    def page(offset):
        if seed:
            return json.loads((seed / f"{offset}.json").read_bytes())
        if offset:
            time.sleep(0.5)
        return json.loads(get(meta["feed"].rsplit("offset=", 1)[0] + f"offset={offset}"))

    years = inventory(page)
    if (not 1800 <= min(years) <= 1872 or max(years) < 2026
            or max(years) > int(captured[:4]) + 1 or sum(x["total"] for x in years.values()) < 9000):
        raise ValueError("Check scope and dates of the e-Gov catalogue")
    if meta["labels"].keys() != TYPES | {"total", "other"}:
        raise ValueError("Check e-Gov type labels")
    for year in range(min(years), max(years) + 1):
        source = ("https://laws.e-gov.go.jp/api/2/laws?"
                  f"promulgation_date_from={year}-01-01&promulgation_date_to={year}-12-31&limit=1000")
        rows = [row(code, label, years[year][code],
                    f"Catalogue entries with original promulgation in {year}", source=source)
                for code, label in meta["labels"].items()]
        yield f"{year}-01", source, rows, captured
