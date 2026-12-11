"""Public statistical interfaces and UK Department for Transport data tables."""
import csv
import io
import json
import re
from datetime import date
from urllib.parse import urlencode, urljoin, urlsplit
from xml.etree import ElementTree
from zipfile import ZipFile

from bs4 import BeautifulSoup

from drawers import row


def datapoint(meta, series, value, detail, url):
    return row(series, meta["labels"][series], value, detail, source=url)


def years_complete(years, first, last):
    if set(years) != set(range(first, last + 1)):
        raise ValueError("Missing or unexpected reporting year")


def hours(meta, fetch):
    seen = set()
    for record in csv.DictReader(io.StringIO(fetch("oecd-hours", meta["feed"]).decode("utf-8-sig"))):
        place = record["REF_AREA"]
        year = int(record["TIME_PERIOD"])
        if (record["DATAFLOW"] != "OECD.ELS.SAE:DSD_HW@DF_AVG_ANN_HRS_WKD(1.0)"
                or any(record[k] != v for k, v in meta["dimensions"].items())
                or place not in meta["labels"] or (place, year) in seen):
            raise ValueError("Unexpected OECD series or duplicate country-year")
        seen.add((place, year))
        if not record["OBS_VALUE"]:
            continue
        value = float(record["OBS_VALUE"])
        if not 0 < value <= 8784:
            raise ValueError("Unexpected annual hours")
        yield str(year), datapoint(meta, place, value, "All workers · " + place + " · " + record["OBS_STATUS"], meta["feed"])
    if {key for key, year in seen} != set(meta["labels"]):
        raise ValueError("Missing OECD country")


def passengers(meta, fetch):
    data = json.loads(fetch("eurostat-passengers", meta["feed"]))
    dims = data["dimension"]
    if data["id"] != ["freq", "unit", "tra_meas", "tra_cov", "schedule", "geo", "time"]:
        raise ValueError("Unexpected Eurostat dimension order")
    for dim, code in meta["dimensions"].items():
        if dims[dim]["category"]["index"] != {code: 0}:
            raise ValueError("Unexpected Eurostat selection for " + dim)
    places = dims["geo"]["category"]["index"]
    times = dims["time"]["category"]["index"]
    if set(places) != set(meta["labels"]) or data["size"] != [1]*5 + [len(places), len(times)]:
        raise ValueError("Incomplete Eurostat dimensions")
    for place, i in places.items():
        present = 0
        for year, j in times.items():
            pos = str(i * len(times) + j)
            if pos not in data["value"]:
                continue
            value = data["value"][pos]
            if not isinstance(value, int) or value < 0:
                raise ValueError("Invalid passenger count")
            flag = (data.get("status") or {}).get(pos)
            detail = "avia_paoc · PAS_CRD · total transport · " + place
            if flag:
                detail += " · Eurostat flag " + flag
            yield year, datapoint(meta, place, value, detail, meta["feed"])
            present += 1
        if not present:
            raise ValueError("No passenger observations for " + place)


def annual_search(meta, fetch):
    request = meta["request"]
    api = request["url"]
    end_year = date.today().year
    start_year = meta["start_year"]
    if meta["id"] == "tednotices":
        start_year = max(start_year, end_year - 9)
    for year in range(start_year, end_year):
        if meta["id"] == "tednotices":
            query = request["body"]["query"].replace("{year}", str(year))
            body = dict(request["body"], query=query)
            answer = json.loads(fetch(f"ted-{year}", api, body))
            count = answer["totalNoticeCount"]
            if (answer["timedOut"] or not isinstance(count, int) or not 0 < count < 10000
                    or len(answer["notices"]) != 1 or "MLT" not in answer["notices"][0]["buyer-country"]):
                raise ValueError("Incomplete or unexpected TED search result")
            source = "https://ted.europa.eu/en/search/result?" + urlencode({"search-scope": "ALL", "query": query})
            detail = "All published notice types · Malta buyer · calendar year " + str(year)
        else:
            body = dict(request["body"], listName=request["body"]["listName"].replace("{year}", str(year)))
            response = json.loads(fetch(f"home-{year}", api, body))["d"]
            if not response["success"] or not response["data"]:
                raise ValueError("The annual disclosure list was unavailable")
            references = set()
            for entry in response["data"]:
                reference = " ".join(entry["Title"].upper().split())
                if not reference or not re.fullmatch(r"\d{8}", entry["FOIDisclosureDate_Sort"]):
                    raise ValueError("Missing disclosure reference or date")
                references.add(reference)
            count = len(references)
            source = meta["url"].rsplit("/", 1)[0] + "/" + str(year)
            detail = "Distinct reference labels in the " + str(year) + " disclosure log"
        yield str(year), datapoint(meta, meta["default"], count, detail, source)


TABLE = "{urn:oasis:names:tc:opendocument:xmlns:table:1.0}"
OFFICE = "{urn:oasis:names:tc:opendocument:xmlns:office:1.0}"


def ods_rows(data, sheet):
    with ZipFile(io.BytesIO(data)) as book:
        xml = ElementTree.fromstring(book.read("content.xml"))
    tab, = [t for t in xml.iter(TABLE + "table") if t.get(TABLE + "name") == sheet]
    for tr in tab.iter(TABLE + "table-row"):
        values = []
        for cell in tr:
            if cell.tag not in (TABLE + "table-cell", TABLE + "covered-table-cell"):
                continue
            text = cell.get(OFFICE + "value") or "".join(cell.itertext()).strip()
            copies = int(cell.get(TABLE + "number-columns-repeated", "1"))
            values.extend([text] * min(64 - len(values), copies))
            if len(values) == 64:
                break
        yield values


def published_ods(meta, fetch):
    page = BeautifulSoup(fetch(meta["table"] + "-index", meta["feed"]), "html.parser")
    files = set()
    for a in page.select("a[href]"):
        href = a["href"]
        label = " ".join(a.stripped_strings)
        if href.lower().endswith("/" + meta["table"] + ".ods") or (
            meta.get("attachment_title") and label.startswith(meta["attachment_title"])
            and href.lower().endswith(".ods")
        ):
            files.add(urljoin(meta["feed"], href))
    url, = files
    if urlsplit(url).netloc != "assets.publishing.service.gov.uk" or urlsplit(url).scheme != "https":
        raise ValueError("Unexpected government attachment")
    return url, iter(ods_rows(fetch(meta["table"], url), meta["sheet"]))


def transport(meta, fetch):
    url, rows = published_ods(meta, fetch)
    header = next(r for r in rows if r[:1] == [meta["header"]])
    columns = {key: header.index(label) for key, label in meta["fields"].items()}
    years = set()
    for cells in rows:
        if meta["id"] == "gbvehicles":
            if cells[:1] != ["Great Britain"] or not (m := re.fullmatch(r"(\d{4}) Q4 \(end December\)", cells[1])):
                continue
            if cells[2] != "Thousands":
                raise ValueError("Vehicle units changed")
            year = int(m[1])
        else:
            if not cells or not re.fullmatch(r"\d{4}", cells[0]):
                continue
            year = int(cells[0])
        if year in years:
            raise ValueError("Duplicate DfT year")
        years.add(year)
        for key, col in columns.items():
            value = None if cells[col] == "[x]" else float(cells[col])
            if value is not None and value < 0:
                raise ValueError("Negative DfT count")
            yield str(year), datapoint(meta, key, value, meta["sheet"] + " · " + header[col], url)
    years_complete(years, meta["start_year"], max(years))


def duties(meta, fetch):
    url, rows = published_ods(meta, fetch)
    header = next(r for r in rows if r and r[0].startswith("Table 1a:") and "financial year" in r[0])
    fields = {k: header.index(v) for k, v in meta["fields"].items()}
    years = set()
    for cells in rows:
        if cells and cells[0].startswith("Table 1b:"):
            break
        if not cells or not cells[0].strip():
            continue
        match = re.fullmatch(r"(\d{4}) to (\d{4})", cells[0])
        if not match or int(match[2]) != int(match[1]) + 1 or int(match[2]) in years:
            raise ValueError("Unexpected HMRC financial year")
        year = int(match[2])
        years.add(year)
        for key, col in fields.items():
            value = None if cells[col] == "[No Data]" else int(cells[col])
            yield str(year), datapoint(meta, key, value, "Table 1a · " + cells[0] + " · " + header[col], url)
    years_complete(years, 1987, max(years))


def records(meta, fetch):
    reader = {"oecdhours": hours, "euaviation": passengers, "tednotices": annual_search,
              "audisclosures": annual_search, "gbroaddeaths": transport, "gbvehicles": transport, "ukgamingduty": duties}
    yield from reader[meta["id"]](meta, fetch)
