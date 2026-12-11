"""US road recall campaigns, model-year lookups and national waterborne freight."""
import csv
import io
import json
import re
from collections import Counter
from datetime import date, datetime
from urllib.parse import urlencode, urljoin
from zipfile import ZipFile

from bs4 import BeautifulSoup
from openpyxl import load_workbook

from drawers.civic_files import published_url
from drawers.overseas import datapoint


def recall_campaigns(meta, fetch):
    raw = fetch("nhtsa-post", meta["feed"])
    campaigns = {}
    with ZipFile(io.BytesIO(raw)) as archive:
        member, = [n for n in archive.namelist() if n.upper() == "FLAT_RCL_POST_2010.TXT"]
        with archive.open(member) as f:
            for raw_line in f:
                cells = raw_line.rstrip(b"\r\n").split(b"\t")
                ident, kind, day = (cells[i].decode("ascii") for i in (1, 10, 15))
                if (not re.fullmatch(r"\d{2}[A-Z][0-9A-Z]{6}", ident) or kind not in meta["types"]
                        or campaigns.setdefault(ident, (day, kind)) != (day, kind)):
                    raise ValueError("Inconsistent NHTSA campaign, receipt date or type")
    counts = Counter()
    newest = date.min
    for day, kind in campaigns.values():
        received = datetime.strptime(day, "%Y%m%d").date()
        newest = max(newest, received)
        counts[received.year, "all"] += 1
        counts[received.year, meta["types"][kind]] += 1
    last = min(date.today().year - 1, newest.year if (newest.month, newest.day) == (12, 31) else newest.year - 1)
    for year in range(meta["start_year"], last + 1):
        if not counts[year, "all"]:
            raise ValueError("Missing NHTSA reporting year")
        for key in meta["labels"]:
            yield str(year), datapoint(meta, key, counts[year, key], f"Distinct CAMPNO · RCDATE in {year} · Part 573 report", meta["feed"])


def model_recalls(meta, fetch):
    for key, vehicle in meta["models"].items():
        make, model = vehicle
        for year in range(meta["start_year"], meta["end_year"] + 1):
            url = meta["feed"] + "?" + urlencode(dict(make=make, model=model, modelYear=year))
            response = json.loads(fetch(f"model-{key}-{year}", url))
            results = response["results"]
            if response["Count"] != len(results) or response["Message"].strip().casefold() != "results returned successfully":
                raise ValueError("Incomplete NHTSA model lookup")
            ids = set()
            for r in results:
                if (r["Make"].casefold() != make.casefold() or r["Model"].casefold() != model.casefold()
                        or str(r["ModelYear"]) != str(year) or not r["NHTSACampaignNumber"]):
                    raise ValueError("NHTSA response includes a different make, model or model year")
                ids.add(r["NHTSACampaignNumber"])
            yield str(year), datapoint(meta, key, len(ids), f"{make} {model} model year {year} · distinct NHTSA campaign numbers in this lookup", url)


def waterborne(meta, fetch):
    doc = BeautifulSoup(fetch("water-index", meta["feed"]), "html.parser")
    files = {a["href"] for a in doc.select("a[href]") if re.search(r"/table_01_56_[^/]+\.xlsx$", a["href"], re.I)}
    path, = files
    url = published_url(urljoin(meta["feed"], path), "www.bts.gov")
    raw = fetch("water-x", url)
    book = load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
    try:
        rows = list(book["1-56"].values)
    finally:
        book.close()
    if "million short tons" not in rows[0][0].lower() or not any("Army Corps of Engineers" in str(r[0]) for r in rows):
        raise ValueError("Unexpected waterborne freight source or unit")
    years = [(i, y) for i, y in enumerate(rows[1]) if type(y) is int]
    if not years or len({y for _, y in years}) != len(years) or years != sorted(years, key=lambda item: item[1]):
        raise ValueError("Invalid waterborne freight year headings")
    selected = {r[0]: r for r in rows if r[0] in set(meta["fields"].values())}
    for i, year in years:
        values = {key: selected[label][i] for key, label in meta["fields"].items()}
        if any(type(v) not in (float, int) or v < 0 for v in values.values()):
            raise ValueError("Invalid waterborne freight tonnage")
        if abs(values["total"] - values["domestic"] - values["foreign"]) > 0.15 or abs(values["foreign"] - values["imports"] - values["exports"]) > 0.15:
            raise ValueError("Waterborne domestic and foreign freight totals do not reconcile")
        for key, value in values.items():
            yield str(year), datapoint(meta, key, round(value, 6), f"NTS Table 1-56 · {meta['fields'][key]} · million US short tons", url)
