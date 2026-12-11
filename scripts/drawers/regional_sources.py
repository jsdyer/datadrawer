"""Station observations from JMA, Cape Town water storage and Brazilian Pix registrations."""
import calendar
import csv
import io
import json
import math
import re
from datetime import date
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup

from drawers.agency_series import continuous_months
from drawers.civic_files import csv_records, published_url
from drawers.overseas import datapoint


def jma_csv(blob, spec, stations):
    table = csv.reader(io.StringIO(blob.decode("cp932")))
    if next(table)[:2] != [spec["kind"], spec["name"]]:
        raise ValueError("Unexpected JMA observation file")
    header = next(table)
    columns = {int(y): i for i, y in enumerate(header) if re.fullmatch(r"[0-9]{4}", y)}
    # JMA labels the final remark before its normals column "e" in this edition.
    if not columns or any(header[i + 1] != "rm" and header[i + 1:i + 3] != ["e", "平年値"]
                          for i in columns.values()):
        raise ValueError("Missing JMA observation remark columns")
    wanted = {v["code"]: k for k, v in stations.items()}
    dates, seen, years = {}, set(), set()
    for cells in table:
        if not cells or cells[0] not in wanted:
            continue
        key = wanted[cells[0]]
        if key in seen or cells[1].strip() != stations[key]["name"]:
            raise ValueError("Unexpected or duplicate JMA station")
        seen.add(key)
        for year, col in columns.items():
            value, flag = map(int, cells[col:col + 2])
            if flag not in (0, 3, 4, 6, 7, 8, 9) or bool(value) != bool(flag):
                raise ValueError("Invalid JMA date or remark")
            if value:
                years.add(year)
            if flag in (8, 9):
                dates[key, year] = date(year, value // 100, value % 100)
    if seen != set(stations) or not years:
        raise ValueError("Incomplete JMA station selection")
    return dates, max(years)


def jma_recent(blob, spec, stations):
    page = BeautifulSoup(blob.decode("utf-8-sig"), "html.parser")
    if page.pre is None or page.title is None or spec["name"] not in page.title.get_text():
        raise ValueError("Unexpected JMA historical table")
    wanted = {v["name"]: k for k, v in stations.items()}
    dates, seen, years = {}, set(), []
    for line in page.pre.get_text().splitlines():
        parts = line.split()
        if not parts:
            continue
        if parts[0] == "地点名":
            years = [int(y) for y in parts if re.fullmatch(r"[0-9]{4}", y)]
            continue
        if parts[0] not in wanted:
            continue
        key = wanted[parts[0]]
        if not years or key in seen:
            raise ValueError("Duplicate JMA station or missing year header")
        seen.add(key)
        cells = iter(parts[2:] if parts[1:2] == ["*"] else parts[1:])
        parsed = {}
        # Each annual observation and the trailing normal use M D, or a single dash.
        for year in [*years, None]:
            month = next(cells)
            if month == "-":
                continue
            day = int(next(cells))
            if year is not None:
                parsed[key, year] = date(year, int(month), day)
        if not list(cells):  # A named substitute species is outside this collection.
            dates.update(parsed)
    if seen != set(stations):
        raise ValueError("JMA historical table omitted a configured station")
    return dates


def blossoms(meta, fetch):
    directory = BeautifulSoup(fetch("jma-directory", meta["url"]).decode("utf-8-sig"), "html.parser")
    stages = {}
    for key, spec in meta["stages"].items():
        dates, last_csv_year = jma_csv(fetch("jma-" + key, spec["csv"]), spec, meta["stations"])
        href, = {a["href"] for a in directory.select("a[href]") if a.get_text(strip=True) == spec["link_label"]}
        url = published_url(urljoin(meta["url"], href), "www.data.jma.go.jp")
        recent = jma_recent(fetch("jma-" + key + "-recent", url), spec, meta["stations"])
        result = {point: (day, spec["csv"]) for point, day in dates.items()}
        result.update({point: (day, url) for point, day in recent.items() if point[1] > last_csv_year})
        stages[key] = result
    for key, year in sorted(stages["open"].keys() & stages["full"].keys()):
        first, opening_url = stages["open"][key, year]
        full, full_url = stages["full"][key, year]
        days = (full - first).days
        if days < 0:
            raise ValueError("Full bloom precedes first flowering")
        details = f"JMA station {meta['stations'][key]['code']} · first flowering {first} · full bloom {full}"
        point = datapoint(meta, key, days, details, full_url)
        point["opening_source"] = opening_url
        yield str(year), point


def reservoirs(meta, fetch):
    item = json.loads(fetch("cape-item", meta["feed"]))
    if (item["id"], item["orgId"], item["owner"], item["type"]) != (
        meta["item"], meta["organisation"], "cctgis", "Feature Service"
    ):
        raise ValueError("Unexpected City of Cape Town catalogue item")
    if not item["url"].endswith("/FeatureServer/" + str(meta["layer"])):
        raise ValueError("City catalogue layer changed")
    url = f"https://hub.arcgis.com/api/download/v1/items/{item['id']}/csv?layers={meta['layer']}"
    reader = csv_records(fetch("cape-storage", url))
    if not {"day", *meta["fields"].values()} <= set(reader.fieldnames or []):
        raise ValueError("Missing City storage columns")
    months, seen = {}, set()
    for src in reader:
        stamp = date.fromisoformat(src["day"].split()[0].replace("/", "-"))
        month = stamp.isoformat()[:7]
        if stamp in seen:
            raise ValueError("Duplicate reservoir reporting day")
        seen.add(stamp)
        if month not in months or stamp > months[month][0]:
            months[month] = stamp, src
    continuous_months(months)
    for month, (stamp, src) in sorted(months.items()):
        for key, field in meta["fields"].items():
            value = float(src[field]) if src[field].strip() else None
            if value is not None and (not math.isfinite(value) or value < 0):
                raise ValueError("Invalid gross storage percentage")
            details = f"City of Cape Town · {stamp} · {field} · " + (
                "no value reported" if value is None else "% of gross storage capacity"
            )
            yield month, datapoint(meta, key, value, details, url)


def pix(meta, fetch):
    url, seen_urls, months = meta["feed"], set(), set()
    while url:
        parts, expected = urlsplit(url), urlsplit(meta["feed"])
        if (parts.scheme, parts.netloc, parts.path) != ("https", expected.netloc, expected.path) or url in seen_urls:
            raise ValueError("Unexpected or repeated Pix data page")
        seen_urls.add(url)
        page = json.loads(fetch(f"pix-{len(seen_urls)}", url))
        for src in page["value"]:
            stamp = date.fromisoformat(src["DataGraficosPix"])
            month = stamp.isoformat()[:7]
            counts = {k: src[col] for k, col in meta["fields"].items()}
            if stamp.day != calendar.monthrange(stamp.year, stamp.month)[1] or month in months:
                raise ValueError("Unexpected or duplicate Pix month end")
            if any(type(v) is not int or v < 0 for v in counts.values()):
                raise ValueError("Invalid Pix registration count")
            if counts["people"] + counts["entities"] != counts["total"]:
                raise ValueError("Pix individual and legal-entity counts do not reconcile")
            months.add(month)
            for key, value in counts.items():
                detail = f"DICT · {stamp} · {meta['fields'][key]}"
                yield month, datapoint(meta, key, value, detail, url)
        nxt = page.get("@odata.nextLink")
        url = urljoin(url, nxt) if nxt else None
    if not months or min(months) != meta["first_month"]:
        raise ValueError("Missing first Pix reporting month")
    continuous_months(months)


def records(meta, fetch):
    readers = {"jmasakura": blossoms, "capedams": reservoirs, "brazilpix": pix}
    yield from readers[meta["id"]](meta, fetch)
