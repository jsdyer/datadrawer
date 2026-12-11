"""National pipeline trends, retrospective storm seasons and an ADMIRALTY inventory."""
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

from drawers.civic_files import csv_records, package_file
from drawers.overseas import datapoint


def pipeline_flags(meta, fetch):
    with ZipFile(io.BytesIO(fetch("phmsa", meta["feed"]))) as z:
        for system, sheet in meta["sheets"].items():
            with z.open(sheet + ".xlsx") as file:
                book = load_workbook(io.BytesIO(file.read()), data_only=True, read_only=True)
            try:
                rows = iter(book[sheet].values)
                columns = {v: i for i, v in enumerate(next(rows))}
                counts = Counter()
                identifiers = set()
                as_of = None
                for record in rows:
                    ident = record[columns["REPORT_NUMBER"]]
                    if not ident:
                        if all(v is None for v in record):
                            continue
                        raise ValueError("Missing PHMSA report number")
                    year = int(record[columns["IYEAR"]])
                    serious = record[columns["SERIOUS"]]
                    edition = record[columns["DATAFILE_AS_OF"]]
                    if (ident in identifiers or serious not in ("YES", "NO") or not isinstance(edition, datetime)
                            or as_of is not None and as_of != edition):
                        raise ValueError("Duplicate report or inconsistent PHMSA edition")
                    as_of = edition
                    identifiers.add(ident)
                    counts[year, "all"] += 1
                    counts[year, "serious"] += serious == "YES"
                if not as_of or not identifiers:
                    raise ValueError("Empty PHMSA workbook")
                for year in range(meta["start_year"], min(date.today().year, as_of.year)):
                    if not counts[year, "all"]:
                        raise ValueError("Missing PHMSA system and year")
                    for category in ("all", "serious"):
                        key = system + "-" + category
                        yield str(year), datapoint(meta, key, counts[year, category],
                                f"{sheet}.xlsx · IYEAR {year} · distinct reports · {category}", meta["feed"])
            finally:
                book.close()


def canadian_incidents(meta, fetch):
    url = package_file(meta, fetch)
    rows = csv_records(fetch("cer-incidents", url), encoding="cp1252")
    counts = Counter()
    ids = set()
    years = set()
    for record in rows:
        key = record["Incident Number"]
        year = int(record["Year"])
        if (not key or key in ids or record["Significant"] not in ("Yes", "No")
                or datetime.strptime(record["Reported Date"].split()[0], "%m/%d/%Y").year != year):
            raise ValueError("Unexpected CER incident identifier, report year or significant flag")
        ids.add(key)
        years.add(year)
        counts[year, "national"] += 1
        counts[year, "significant"] += record["Significant"] == "Yes"
        counts[year, "bc"] += record["Province"] == "British Columbia"
    if not years or min(years) != meta["start_year"] or not sum(v for (_, k), v in counts.items() if k == "bc"):
        raise ValueError("Incomplete CER incident coverage")
    for year in range(min(years), min(max(years), date.today().year)):
        if year not in years:
            raise ValueError("Missing CER reporting year")
        for key in meta["labels"]:
            yield str(year), datapoint(meta, key, counts[year, key], f"Reported to the CER in {year} · distinct incident number", url)


def atlantic_seasons(meta, fetch):
    # NOAA links each edition by its end year and revision date.
    page = BeautifulSoup(fetch("nhc-index", meta["feed"]), "html.parser")
    candidates = set()
    for a in page.select("a[href]"):
        name = urlsplit(urljoin(meta["feed"], a["href"])).path
        m = re.fullmatch(r"/data/hurdat/hurdat2-1851-(\d{4})-\d{6}\.txt", name)
        if m:
            candidates.add((int(m[1]), name))
    if not candidates:
        raise ValueError("Atlantic HURDAT2 download missing from NOAA index")
    end, path = max(candidates)
    if sum(year == end for year, _ in candidates) != 1:
        raise ValueError("Ambiguous latest Atlantic best-track edition")
    url = urljoin(meta["download_origin"], path)
    rows = iter(csv.reader(io.StringIO(fetch("nhc-atlantic", url).decode("ascii"))))
    storms = set()
    counts = Counter()
    for header in rows:
        if not header:
            continue
        ident = header[0].strip()
        if not re.fullmatch(r"AL\d{6}", ident) or ident in storms:
            raise ValueError("Unexpected HURDAT2 Atlantic storm header")
        year = int(ident[-4:])
        n = int(header[2])
        if not meta["start_year"] <= year <= end or n <= 0:
            raise ValueError("Unexpected HURDAT2 season or empty track")
        storms.add(ident)
        tropical = hurricane = major = False
        for _ in range(n):
            point = next(rows, None)
            if not point or len(point) < 8 or not re.fullmatch(r"\d{8}", point[0].strip()):
                raise ValueError("Short or malformed HURDAT2 track")
            status = point[3].strip()
            tropical |= status in {"TS", "HU"}
            hurricane |= status == "HU"
            major |= status == "HU" and int(point[6]) >= 96
        counts[year, "tracks"] += 1
        for key, value in (("tropical", tropical), ("hurricanes", hurricane), ("major", major)):
            counts[year, key] += value
    if not counts[meta["start_year"], "tracks"] or not counts[end, "tracks"]:
        raise ValueError("Incomplete Atlantic best-track edition")
    for year in range(meta["start_year"], end + 1):
        for key in meta["labels"]:
            yield str(year), datapoint(meta, key, counts[year, key], f"Atlantic HURDAT2 · storm ID season {year} · {key}", url)


def route_layers(meta, fetch):
    layers = {}
    for name, layer in meta["layers"].items():
        base = f"{meta['feed']}/{layer}/query?"
        params = {"where": "1=1", "groupByFieldsForStatistics": "feature_ty",
                  "outStatistics": json.dumps(meta["statistics"], separators=(",", ":")),
                  "returnGeometry": "false", "f": "json"}
        url = base + urlencode(params)
        result = json.loads(fetch(f"uk-route-{layer}", url))
        total = json.loads(fetch(f"uk-count-{layer}", base + urlencode(
            {"where": "1=1", "returnCountOnly": "true", "f": "json"})))["count"]
        groups = {}
        for feature in result["features"]:
            attrs = feature["attributes"]
            kind = (attrs["feature_ty"] or "").strip() or "No type specified"
            n = attrs["records"]
            if kind in groups or not isinstance(n, int) or n < 0:
                raise ValueError("Invalid ADMIRALTY feature count")
            groups[kind] = n
        if result.get("exceededTransferLimit") or not groups or total != sum(groups.values()):
            raise ValueError("Incomplete ADMIRALTY layer totals")
        layers[name] = {"types": groups, "count": total, "source": url}
    return layers, sum(layer["count"] for layer in layers.values())


def records(meta, fetch):
    readers = {"phmsaincidents": pipeline_flags, "cerincidents": canadian_incidents, "atlanticseasons": atlantic_seasons}
    yield from readers[meta["id"]](meta, fetch)
