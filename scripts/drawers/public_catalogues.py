"""Public provider, scholarly, environmental, network and complaint metadata."""
import csv
import io
import json
import re
from collections import Counter
from datetime import date, datetime
from urllib.parse import urlencode, urljoin, urlsplit
from zipfile import ZipFile

from bs4 import BeautifulSoup
from openpyxl import load_workbook

from drawers.civic_files import published_url
from drawers.international import complaint_total
from drawers.overseas import datapoint


def npi_deactivations(meta, fetch):
    index = BeautifulSoup(fetch("npi-index", meta["feed"]), "html.parser")
    editions = set()
    for a in index.select("a[href]"):
        url = urljoin(meta["feed"], a["href"])
        match = re.fullmatch(r'NPPES_Deactivated_NPI_Report_(\d{6})_V2\.zip', urlsplit(url).path.rsplit("/", 1)[-1], re.I)
        if match:
            editions.add((datetime.strptime(match[1], "%m%d%y").date(), published_url(url, meta["download_host"])))
    if not editions:
        raise ValueError("No monthly CMS deactivation file found")
    as_of, url = max(editions)
    with ZipFile(io.BytesIO(fetch("npi-file", url))) as archive:
        name, = [n for n in archive.namelist() if n.lower().endswith(".xlsx")]
        book = load_workbook(io.BytesIO(archive.read(name)), read_only=True, data_only=True)
    try:
        rows = iter(book["DeactivatedNPIs"].values)
        header = next(rows)[0]
        stamp = datetime.strptime(header, "NPPES Deactivated Records as of %b %d %Y").date()
        if stamp != as_of or tuple(next(rows))[:2] != ("NPI", "NPPES Deactivation Date"):
            raise ValueError("NPPES edition or columns changed")
        seen, counts = set(), Counter()
        for ident, day, *_ in rows:
            when = day.date() if isinstance(day, datetime) else datetime.strptime(day, "%m/%d/%Y").date()
            if not re.fullmatch(r"\d{10}", str(ident)) or ident in seen or when > stamp:
                raise ValueError("Invalid NPPES identifier or deactivation date")
            seen.add(ident)
            counts[when.year] += 1
        for year in range(meta["start_year"], as_of.year):
            if not counts[year]:
                raise ValueError("Incomplete deactivation history")
            note = f"Full replacement file dated {stamp} · identifiers with deactivation dates in {year}"
            yield str(year), datapoint(meta, "deactivated", counts[year], note, url)
    finally:
        book.close()


def journal_articles(meta, fetch):
    for key, issn in meta["journals"].items():
        url = meta["feed"] + "/" + issn + "/works?" + urlencode(meta["parameters"])
        data = json.loads(fetch("crossref-" + key, url))
        block = data["message"]
        grouping = block["facets"]["published"]
        values = grouping["values"]
        if (data["status"] != "ok" or data["message-type"] != "work-list" or block["items"]
                or grouping["value-count"] != len(values) or not values
                or any(not re.fullmatch(r"\d{4}", y) or type(n) is not int or n < 0 for y, n in values.items())
                or sum(values.values()) != block["total-results"]):
            raise ValueError("Crossref published-year facets do not cover the complete selection")
        for year in range(max(meta["start_year"], min(map(int, values))), date.today().year):
            yield str(year), datapoint(meta, key, values.get(str(year), 0), f"ISSN {issn} · journal-article · published year {year}", url)


def monthly_measurements(meta, fetch):
    end = date.today().replace(day=1)
    start = date.fromisoformat(meta["since"])
    for key, country in meta["countries"].items():
        params = dict(probe_cc=country, test_name=meta["test"], since=start.isoformat(), until=end.isoformat(),
                      axis_x="measurement_start_day", time_grain="month")
        url = meta["feed"] + "?" + urlencode(params)
        result = json.loads(fetch("ooni-" + country, url))
        months = {}
        if result["dimension_count"] != 1 or result.get("v") != 0:
            raise ValueError("OONI aggregation dimensions changed")
        for r in result["result"]:
            day = date.fromisoformat(r["measurement_start_day"])
            n = r["measurement_count"]
            if day in months or not start <= day < end or day.day != 1 or type(n) is not int or n < 0:
                raise ValueError("Invalid OONI month or measurement count")
            months[day] = n
        if len(months) != (end.year - start.year) * 12 + end.month - start.month:
            raise ValueError("Incomplete OONI monthly reporting window")
        for day, n in sorted(months.items()):
            yield day.isoformat()[:7], datapoint(meta, key, n, f"Probe country {country} · Web Connectivity measurement count", url)


def state_water(meta, fetch):
    for year in range(meta["start_year"], date.today().year):
        url = meta["feed"] + "?" + urlencode({"p_year": year, "output": "csv"})
        source = io.StringIO(fetch("echo-" + str(year), url).decode("utf-8-sig"))
        intro = [source.readline().strip().strip('"') for _ in range(3)]
        if intro[0] != "State Statistics and Loadings" or not re.fullmatch(r"Search Criteria:\s+Reporting year = "+str(year), intro[1]):
            raise ValueError("Unexpected EPA ECHO table or reporting year")
        seen = set()
        for r in csv.DictReader(source):
            state = r["State"]
            if state not in meta["states"]:
                continue
            loaded, listed = int(r["# of Majors w/ Pollutant Loadings"]), int(r["# of Majors in ICIS-NPDES"])
            if state in seen or not 0 <= loaded <= listed:
                raise ValueError("Duplicate state or inconsistent ECHO permit counts")
            seen.add(state)
            yield str(year), datapoint(meta, meta["states"][state], loaded, f"{state} · major individual permits with pollutant loadings", url)
        if seen != set(meta["states"]):
            raise ValueError("Missing selected EPA state")


def state_complaints(meta, fetch):
    for year in range(meta["start_year"], date.today().year):
        for state, key in meta["states"].items():
            params = dict(size=0, no_aggs="true", date_received_min=f"{year}-01-01", date_received_max=f"{year}-12-31", state=state)
            url = meta["feed"] + "?" + urlencode(params)
            data = json.loads(fetch(f"cfpb-{state}-{year}", url))
            yield str(year), datapoint(meta, key, complaint_total(data, year, allow_zero=True),
                                       f"Published database entries · consumer state {state} · receipt year {year}", url)


def records(meta, fetch):
    readers = {"npideactivations": npi_deactivations, "crossrefjournals": journal_articles, "oonivolume": monthly_measurements,
               "echowater": state_water, "cfpbnorthwest": state_complaints}
    yield from readers[meta["id"]](meta, fetch)
