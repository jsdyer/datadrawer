"""Canadian federal reporting files. Keep reporting years and snapshot dates explicit."""
import calendar
import csv
import io
import json
import re
from collections import Counter, defaultdict
from datetime import date, datetime
from decimal import Decimal
from urllib.parse import unquote, urlsplit
from zipfile import ZipFile

from bs4 import BeautifulSoup

from drawers.civic_files import csv_records, package_file, published_url
from drawers.overseas import datapoint


def dataset(meta, fetch):
    url = package_file(meta, fetch)
    return url, fetch(meta["id"] + "-data", url)


def annual_counts(meta, counts, years, detail, url):
    for year in sorted(years):
        for key in meta["labels"]:
            yield str(year), datapoint(meta, key, counts[year, key], detail, url)


def vehicle_recall_file(meta, fetch):
    url, raw = dataset(meta, fetch)
    dates, categories = {}, defaultdict(set)
    earliest, latest = date.max, date.min
    for record in csv_records(raw):
        key = record["RECALL_NUMBER_NUM"].strip()
        category = record["CATEGORY_ETXT"].strip() or "Unspecified"
        issued = date.fromisoformat(record["RECALL_DATE_DTE"])
        updated = date.fromisoformat(record["LAST_UPDATE_DATE"])
        if not key or dates.setdefault(key, issued) != issued or updated < issued:
            raise ValueError("Inconsistent Transport Canada recall number or dates")
        categories[category].add(key)
        earliest, latest = min(earliest, updated), max(latest, updated)
    if not dates:
        raise ValueError("Empty Transport Canada recall file")
    years = Counter(str(issued.year) for issued in dates.values())
    summary = dict(total=len(dates), source=url, first_update=earliest.isoformat(), last_update=latest.isoformat())
    return {
        "Product category": dict(summary, counts={c: len(ids) for c, ids in categories.items()}),
        "Recall issue year": dict(summary, counts=dict(years)),
    }, len(dates)


def recall_updates(meta, fetch):
    url, raw = dataset(meta, fetch)
    years, ids, counts = set(), set(), Counter()
    latest = date.min
    for record in csv_records(raw):
        ident = record["NID"]
        if not ident or ident in ids:
            raise ValueError("Missing or repeated Health Canada notice ID")
        ids.add(ident)
        if not record["Last updated"]:
            continue
        updated = date.fromisoformat(record["Last updated"])
        latest = max(latest, updated)
        year = updated.year
        years.add(year)
        counts[year, "all"] += 1
        for key, branch in meta["organizations"].items():
            counts[year, key] += record["Organization"] == branch
    last = min(date.today().year - 1, latest.year if (latest.month, latest.day) == (12, 31) else latest.year - 1)
    included = range(meta["start_year"], last + 1)
    if set(included) - years or not all(any(counts[y, k] for y in included) for k in meta["labels"]):
        raise ValueError("Incomplete notice dates or changed organization labels")
    yield from annual_counts(meta, counts, included, "Distinct NID by last update year. Undated records excluded.", url)


def medicine_market(meta, fetch):
    records = json.loads(fetch("dpd-status", meta["feed"]))
    counts, ids = Counter(), set()
    for item in records:
        code = item["drug_code"]
        if not code or code in ids:
            raise ValueError("Missing or repeated DPD drug code")
        ids.add(code)
        if not item["original_market_date"]:
            continue
        year = date.fromisoformat(item["original_market_date"]).year
        counts[year, "all"] += 1
        counts[year, "marketed"] += item["status"] == "Marketed"
    years = range(meta["start_year"], date.today().year)
    if not all(counts[y, "all"] for y in years) or not any(counts[y, "marketed"] for y in years):
        raise ValueError("Incomplete original market dates or changed status")
    yield from annual_counts(meta, counts, years, "Distinct drug codes by original market date. Status is from this edition.", meta["feed"])


def workforce(meta, fetch):
    url, raw = dataset(meta, fetch)
    cells, years = {}, set()
    areas = {name: key for key, name in meta["places"].items()}
    for record in csv_records(raw):
        key = areas.get(record["Province or territory of work"])
        if not key:
            continue
        year = int(record["Year"])
        universe = record["Universe"]
        cell = (year, key, universe)
        value = int(record["Number of employees"])
        if universe not in meta["universes"] or cell in cells or value < 0:
            raise ValueError("Unexpected Treasury Board workforce cell")
        cells[cell] = value
        years.add(year)
    for year in range(meta["start_year"], max(years) + 1):
        for key in meta["places"]:
            count = sum(cells[year, key, universe] for universe in meta["universes"])
            yield str(year), datapoint(meta, key, count, f"March 31, {year} · core public administration and separate agencies", url)


def fraud_reports(meta, fetch):
    url, raw = dataset(meta, fetch)
    coverage = re.search(r'(\d{4}-\d{2}-\d{2})-to-(\d{4}-\d{2}-\d{2})-', unquote(urlsplit(url).path))
    if not coverage:
        raise ValueError("Review the dates of the new CAFC extract")
    first, last = map(date.fromisoformat, coverage.groups())
    counts, ids, periods = Counter(), set(), set()
    regions = {v: k for k, v in meta["provinces"].items()}
    for r in csv_records(raw):
        ident = r["Numéro d'identification / Number ID"]
        received = date.fromisoformat(r["Date Received / Date reçue"])
        if not ident or ident in ids or not first <= received <= last:
            raise ValueError("Unexpected CAFC ID or report outside the edition dates")
        ids.add(ident)
        if r["Country"] == "Canada":
            period = received.isoformat()[:7]
            counts[period, "canada"] += 1
            key = regions.get(r["Province/State"])
            if key:
                counts[period, key] += 1
            periods.add(period)
    for year in range(first.year, last.year + 1):
        for month in range(1, 13):
            if date(year, month, 1) < first or date(year, month, calendar.monthrange(year, month)[1]) > last:
                continue
            period = f"{year}-{month:02}"
            if period not in periods:
                raise ValueError("Missing month of Canadian fraud reports")
            for key in meta["labels"]:
                yield period, datapoint(meta, key, counts[period, key], "Country = Canada · month received · distinct published Number ID", url)


def contract_history(meta, fetch):
    response = json.loads(fetch("pspc-catalogue", meta["feed"]))
    if not response["success"] or response["result"]["id"] != meta["package"]:
        raise ValueError("Unexpected CanadaBuys catalogue record")
    files = {}
    for resource in response["result"]["resources"]:
        url = resource["url"]
        match = re.search(r'/(\d{4})-(\d{4})-contractHistory-contratsOctroyes\.csv$', url)
        if match:
            first, last = map(int, match.groups())
            if last != first + 1 or first in files:
                raise ValueError("Duplicate or invalid PSPC fiscal edition")
            files[first] = published_url(url, meta["download_host"])
    today = date.today()
    last_completed = today.year - (1 if today.month >= 4 else 2)
    for year in range(meta["start_year"], min(last_completed, max(files)) + 1):
        url = files[year]
        contracts, records, originals = set(), set(), set()
        for r in csv_records(fetch("pspc-" + str(year), url)):
            contract, amendment = r["referenceNumber-numeroReference"], r["amendmentNumber-numeroModification"]
            if not contract or not amendment or (contract, amendment) in records:
                raise ValueError("Missing or repeated CanadaBuys contract and amendment")
            records.add((contract, amendment))
            contracts.add(contract)
            if amendment == "000":
                originals.add(contract)
        if not originals or not records:
            raise ValueError("Incomplete PSPC fiscal file")
        vals = {"contracts": len(contracts), "originals": len(originals), "amendments": len(records) - len(originals)}
        for key, n in vals.items():
            yield str(year), datapoint(meta, key, n, f"PSPC contract history file for April {year} to March {year+1} · {key}", url)


def radio(meta, fetch):
    url, raw = dataset(meta, fetch)
    with ZipFile(io.BytesIO(raw)) as archive:
        rows = list(csv.reader(io.StringIO(archive.read(meta["member"]).decode("cp1252"))))
    years, labels = rows[2], rows[3]
    values, = [r for r in rows if r and r[0].strip() == "Number of reporting stations"]
    types = {label: key for key, label in meta["types"].items()}
    groups = defaultdict(dict)
    year = None
    for y, label, value in zip(years[1:], labels[1:], values[1:]):
        if y.strip():
            year = int(y)
        key = types.get(label.strip())
        if not key:
            continue
        if not year or key in groups[year] or not value.strip().isdigit():
            raise ValueError("Invalid CRTC station count")
        groups[year][key] = int(value)
    for year, group in sorted(groups.items()):
        if group.keys() != meta["types"].keys() or sum(n for key, n in group.items() if key != "total") != group["total"]:
            raise ValueError("CRTC reporting station categories do not reconcile")
        for key, value in group.items():
            yield str(year), datapoint(meta, key, value, f"Table 4 · reporting stations · broadcast year ending August {year}", url)


def pollutant(meta, fetch):
    response = json.loads(fetch("npri-catalogue", meta["feed"]))
    if not response["success"] or response["result"]["id"] != meta["package"]:
        raise ValueError("Unexpected NPRI catalogue")
    candidates = []
    for r in response["result"]["resources"]:
        match = re.fullmatch(r'NPRI-INRP_Province_Air_(\d{4})-(\d{4})\.csv', r["name"])
        if match:
            candidates.append((int(match[2]), int(match[1]), r["url"]))
    if not candidates:
        raise ValueError("NPRI province air table missing")
    end, start, url = max(candidates)
    if start > end or sum(t[0] == end for t in candidates) != 1:
        raise ValueError("Ambiguous NPRI edition")
    url = published_url(url, meta["download_host"])
    cells = {}
    for r in csv_records(fetch("npri-air", url), encoding="cp1252"):
        if r["CAS Number / Numéro CAS"] != meta["substance"]:
            continue
        place = r["Province / Province"]
        if place not in meta["places"]:
            continue
        year = int(r["Year / Année"])
        amount = Decimal(r["Total - Releases to Air (tonnes) / Total - Rejets dans l'air (tonnes)"])
        if (year, place) in cells or not start <= year <= end or not amount.is_finite() or amount < 0:
            raise ValueError("Invalid NPRI province, year or quantity")
        cells[year, place] = float(amount)
    for year in range(start, end + 1):
        for place, key in meta["places"].items():
            yield str(year), datapoint(meta, key, cells[year, place], f"NPRI · CAS {meta['substance']} · releases to air in tonnes · {place}", url)


def federal_elections(meta, fetch):
    soup = BeautifulSoup(fetch("election-turnout", meta["feed"]), "html.parser")
    table, = [t for t in soup.select("table") if "Voter turnout" in t.get_text(" ", strip=True)]
    seen = set()
    for tr in table.select("tr"):
        for note in tr.select("sup"):
            note.decompose()
        cells = [c.get_text(" ", strip=True) for c in tr.select("td")]
        if not cells or len(cells) != 5:
            continue
        ending = re.search(r'\b(\d{4})\b', cells[0])
        if not ending or int(ending[1]) < meta["start_year"]:
            continue
        day = datetime.strptime(cells[0], "%d %B %Y").date()
        electors, ballots = (int(n.replace(",", "")) for n in cells[2:4])
        turnout = float(cells[4])
        if day in seen or not 0 < ballots <= electors or abs(100 * ballots/electors - turnout) > 0.051:
            raise ValueError("Review Elections Canada dates or turnout denominator")
        seen.add(day)
        yield day.isoformat()[:7], datapoint(meta, "turnout", turnout, f"{day} · {ballots:,} ballots · {electors:,} listed electors", meta["feed"])


def records(meta, fetch):
    readers = {"canrecallupdates": recall_updates, "dinmarketdates": medicine_market, "federalworkforce": workforce,
               "cafcreports": fraud_reports, "pspchistory": contract_history, "crtcradio": radio,
               "npriprovince": pollutant, "canmethanol": pollutant, "federalturnout": federal_elections}
    yield from readers[meta["id"]](meta, fetch)
