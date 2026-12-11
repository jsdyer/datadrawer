"""Public police, nautical chart and legal entity queries."""
import json
import re
from collections import Counter
from datetime import date, datetime, timezone
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

from bs4 import BeautifulSoup

from drawers.overseas import datapoint


def query_url(endpoint, parameters):
    return endpoint + "?" + urlencode(parameters)


def stop_searches(meta, fetch):
    coverage = json.loads(fetch("police-coverage", meta["feed"]))
    months = [r["date"] for r in coverage if meta["force"] in r["stop-and-search"]]
    if len(months) != len(set(months)):
        raise ValueError("Duplicate stop and search reporting month")
    local_zone = ZoneInfo("Europe/London")
    for month in sorted(months)[-meta["window"]:]:
        if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", month):
            raise ValueError("Invalid stop and search reporting month")
        url = query_url(meta["endpoint"], {"force": meta["force"], "date": month})
        records = json.loads(fetch("stops-" + month, url))
        if not isinstance(records, list):
            raise ValueError("Expected a published stop and search list")
        arrests = 0
        for r in records:
            recorded = datetime.fromisoformat(r["datetime"])
            if (recorded.tzinfo is None or recorded.astimezone(local_zone).strftime("%Y-%m") != month
                    or "outcome_object" not in r):
                raise ValueError("Unexpected stop and search period or schema")
            arrests += (r["outcome_object"] or {}).get("id") == "bu-arrest"
        for key, count in (("searches", len(records)), ("arrests", arrests)):
            yield month, datapoint(meta, key, count, "City of London Police · force reporting month · " + meta["labels"][key], url)


def toronto_crime(meta, fetch):
    for year in range(meta["start_year"], date.today().year):
        url = query_url(meta["endpoint"], {
            "where": "REPORT_YEAR=" + str(year), "groupByFieldsForStatistics": "CSI_CATEGORY",
            "outStatistics": json.dumps(meta["statistics"], separators=(",", ":")),
            "returnGeometry": "false", "f": "json"})
        response = json.loads(fetch("tps-" + str(year), url))
        if response.get("exceededTransferLimit") or not isinstance(response.get("features"), list):
            raise ValueError("Incomplete Toronto Police group query")
        groups = {}
        for feature in response["features"]:
            a = feature["attributes"]
            key = a["CSI_CATEGORY"]
            if key in groups or not isinstance(a["records"], int) or a["records"] < 0:
                raise ValueError("Duplicate or invalid Toronto Police count")
            groups[key] = a
        if not groups and year == date.today().year - 1:
            continue  # The newest completed year may still await publication.
        if set(meta["categories"].values()) - set(groups):
            raise ValueError("Missing Toronto Police category")
        last = datetime.fromtimestamp(max(v["last_report"] for v in groups.values()) / 1000, timezone.utc)
        if (last.year, last.month) != (year, 12):
            if year == date.today().year - 1:
                continue
            raise ValueError("Partial Toronto Police reporting year")
        for key, category in meta["categories"].items():
            yield str(year), datapoint(meta, key, groups[category]["records"], f"REPORT_YEAR {year} · {category} · offence/victim rows", url)


def chart_vintages(meta, fetch):
    totals = Counter()
    for start in range(meta["first_decade"], date.today().year // 10 * 10, 10):
        for key, layer in meta["layers"].items():
            url = query_url(f"{meta['endpoint']}/{layer}/query", {
                "where": f"SORDAT LIKE '{str(start)[:3]}%'", "returnCountOnly": "true", "f": "json"})
            count = json.loads(fetch(f"enc-{layer}-{start}", url)).get("count")
            if not isinstance(count, int) or count < 0:
                raise ValueError("Unusable NOAA ENC layer count")
            totals[key] += count
            yield str(start), datapoint(meta, key, count, f"Harbour usage band · layer {layer} · source dates in the {start}s", url)
    if any(totals[key] == 0 for key in meta["layers"]):
        raise ValueError("NOAA ENC returned no dated features in a configured layer")


def historical_charts(meta, fetch):
    html = BeautifulSoup(fetch("noaa-historical", meta["feed"]), "html.parser")
    table = html.select_one("#chartTable")
    if not table or not table.tbody:
        raise ValueError("NOAA historical catalogue did not return its results table")
    headings = [cell.get_text(" ", strip=True) for cell in table.select("thead tr:first-child th")]
    if headings[4:7] != ["Location", "Type", "Year Published"]:
        raise ValueError("NOAA catalogue columns changed")
    editions = {}
    for tr in table.tbody.find_all("tr", recursive=False):
        cells = [c.get_text(" ", strip=True) for c in tr.find_all("td", recursive=False)]
        if len(cells) < 11 or cells[4:6] != [meta["state"], meta["chart_type"]] or not cells[10].isdigit():
            raise ValueError("Unexpected NOAA chart type, state or image identifier")
        raw = cells[6]
        if raw in ("0", "", "Unknown"):
            continue
        if not re.fullmatch(r"(?:1[5-9]|20)\d{2}", raw):
            raise ValueError("Invalid chart publication year")
        ident, year = cells[10], int(raw)
        if ident in editions and editions[ident] != year:
            raise ValueError("Conflicting publication dates for a NOAA catalogue image")
        editions[ident] = year
    if len(editions) < meta["minimum_images"]:
        raise ValueError("Incomplete NOAA historical image catalogue")
    counts = Counter(editions.values())
    for year in range(min(counts), max(counts) + 1):
        yield str(year), datapoint(meta, "charts", counts[year], f"{meta['state']} · {meta['chart_type']} · unique dated image IDs", meta["feed"])


def lei_registrations(meta, fetch):
    edition = None
    for year in range(meta["start_year"], date.today().year):
        for country in meta["labels"]:
            url = query_url(meta["endpoint"], {"filter[entity.legalAddress.country]": country,
                "filter[registration.initialRegistrationDate]": f"{year}-01-01T00:00:00Z..{year}-12-31T23:59:59Z", "page[size]": 1})
            data = json.loads(fetch(f"lei-{country}-{year}", url))
            release = data["meta"]["goldenCopy"]["publishDate"]
            if edition is not None and release != edition:
                raise ValueError("GLEIF release changed during the country comparison")
            edition = release
            count = data["meta"]["pagination"]["total"]
            if not isinstance(count, int) or count < 0 or len(data["data"]) != min(1, count):
                raise ValueError("GLEIF result count disagrees with first page")
            if count:
                sample = data["data"][0]["attributes"]
                if (sample["entity"]["legalAddress"]["country"] != country or
                        sample["registration"]["initialRegistrationDate"][:4] != str(year)):
                    raise ValueError("GLEIF country or registration year filter failed")
            yield str(year), datapoint(meta, country, count, f"Legal address {country} · initial registration {year} · Golden Copy {release[:10]}", url)


def records(meta, fetch):
    readers = {
        "uksearches": stop_searches,
        "torontocsi": toronto_crime,
        "encsource": chart_vintages,
        "noaacharts": historical_charts,
        "leiregistrations": lei_registrations,
    }
    yield from readers[meta["id"]](meta, fetch)
