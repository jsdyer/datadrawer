"""Separate production indices for three metals and two national reporting systems."""

import csv
from datetime import date
from io import BytesIO, StringIO
import json
import math
from zipfile import ZipFile

from drawers import DATA, get, now, read, row
from drawers.profiles import natural, unique


BASE = 2019
# API slug, French label, API unit, Canadian product, Canadian unit, display unit
METALS = {
    "CU": ("Cu", "Cuivre", "T", "Copper, recoverable (metric tonnes)", "Tonnes", "tonnes"),
    "CO": ("Co", "Cobalt", "T", "Cobalt, recoverable (metric tonnes)", "Tonnes", "tonnes"),
    "AU": ("Or", "Or", "Kg", "Gold, recoverable (kilograms)", "Kilograms", "kg"),
}


def congo(doc, year, url):
    meta = doc["meta"]
    if meta["annee"] != year or meta["source"] != "ITIE-RDC" or type(doc["data"]) is not list:
        raise ValueError("Unexpected ITIE-RDC source or production year")
    if not doc["data"]:
        return {}  # The API returns [] when it has no production figures yet.
    products = {slug: (k, label, unit) for k, (slug, label, unit, *_) in METALS.items()}
    results = {}
    for entry in doc["data"]:
        item, production = entry["produit"], entry["production"]
        if item["slug"] not in products:
            continue  # In particular, exclude diamonds with unspecified carat scale.
        key, label, unit = products[item["slug"]]
        quantity = production["qte"]
        if (item["label"] != label or production["unite"] != unit or unit not in meta["unites"]
                or type(quantity) not in (float, int) or not math.isfinite(quantity) or quantity <= 0):
            raise ValueError(f"Check ITIE-RDC production for {year} {key}")
        unique(results, key, (quantity, False, url))
    if results.keys() != METALS.keys():
        raise ValueError(f"Incomplete ITIE-RDC production in {year}")
    return results


def canada(blob, url):
    with ZipFile(BytesIO(blob)) as archive:
        if sum(r.file_size for r in archive.infolist()) > 25_000_000:
            raise ValueError("Unexpected mineral table size")
        table = csv.DictReader(StringIO(archive.read("16100022.csv").decode("utf-8-sig")))
    products = {m[3]: (k, m[4]) for k, m in METALS.items()}
    years = {}
    for r in table:
        if (r["GEO"] != "Canada" or r["Variables"] != "Quantity produced"
                or r["Products"] not in products):
            continue
        year = natural(r["REF_DATE"])
        if year < BASE:
            continue
        key, unit = products[r["Products"]]
        quantity = natural(r["VALUE"])
        if (r["UOM"] != unit or r["SCALAR_FACTOR"] != "units" or quantity <= 0
                or r["STATUS"] or r["SYMBOL"] not in ("", "p", "r")):
            raise ValueError(f"Check Statistics Canada production for {year} {key}")
        unique(years.setdefault(year, {}), key, (quantity, r["SYMBOL"] == "p", url))
    return years


def compare(meta, series, latest, today):
    for spec in meta["sources"]:
        region = spec["key"]
        years = series[region]
        if (len(years) < spec["minimum_years"] or sorted(years) != list(range(BASE, max(years)+1))
                or max(years) >= today.year or any(r.keys() != METALS.keys() for r in years.values())):
            raise ValueError(f"Incomplete production history for {region}")
    editions = {}
    for region, years in series.items():
        for year, values in years.items():
            rows = editions.setdefault(f"{year}-01", [])
            for key, (quantity, provisional, source) in values.items():
                code = f"{region}-{key}"
                unit = METALS[key][-1]
                base = years[BASE][key][0]
                index = round(100 * quantity / base, 2)
                delta = None
                detail = f"{quantity:,} {unit} in {year}"
                if provisional:
                    detail += " (preliminary)"
                detail += "."
                if year > BASE:
                    delta = round(100 * (quantity / years[year-1][key][0] - 1), 2)
                    detail += f" {delta:+.2f}% since {year-1}."
                    if year > BASE + 1:
                        detail += f" {index-100:+.2f}% since {BASE}."
                rows.append(row(code, meta["labels"][code], index, detail, quantity=quantity,
                                quantity_unit=unit, provisional=provisional, change_pct=delta, source=source))
    cache = {}
    for period, ref in latest.items():
        # The two publication schedules can differ. Retain earlier editions if
        # one country's archive shrinks while the other still has that year.
        name = ref["file"]
        if name not in cache:
            cache[name] = {e["hash"]: {r["id"] for r in e["rows"]}
                           for e in read(DATA / meta["id"] / name)}
        if cache[name][ref["hash"]] - {r["id"] for r in editions.get(period, [])}:
            raise ValueError("Missing previous mineral observations in " + period)
    return editions


def collect_source(meta, seed, index, errors):
    today = date.today()
    series = {}
    for spec in meta["sources"]:
        if spec["key"] == "CA":
            raw = (seed / "16100022-eng.zip").read_bytes() if seed else get(spec["url"], limit=3_000_000)
            series["CA"] = canada(raw, spec["source"])
        elif spec["key"] == "CD":
            series["CD"] = {}
            for year in range(BASE, today.year):
                url = spec["url"].rsplit("=", 1)[0] + "=" + str(year)
                raw = (seed / f"cd-{year}.json").read_bytes() if seed else get(url, limit=100_000)
                values = congo(json.loads(raw), year, url)
                if values:
                    series["CD"][year] = values
    checked = now()
    for period, rows in sorted(compare(meta, series, index["latest"], today).items()):
        yield period, rows[0]["source"], rows, checked
