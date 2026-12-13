"""Measure change within each published marine series. Never pool tonnes between sources."""

import csv
from datetime import date
from io import StringIO
import json
import math
import re

from drawers import DATA, get, now, read, row
from drawers.profiles import natural, unique

BASE = 2015
PACKAGE = "6e16f703-9c57-46c9-9194-6573398c17e6"
PROVINCES = {
    "Canada": "ALL", "Atlantic": "ATL", "British Columbia": "BC", "Nova Scotia": "NS",
    "Newfoundland and Labrador": "NL", "New Brunswick": "NB", "Prince Edward Island": "PE",
    "Quebec": "QC",
}
FISH = {
    "Groundfish": {"Cod": "COD", "Greenland halibut/turbot": "HAL", "Redfish": "RED",
                   "Haddock": "HAD", "Pollock": "POL", "Total groundfish": "GRD"},
    "Shellfish": {"Snow crab": "CRAB", "Shrimp": "SHR", "Lobster": "LOB", "Total shellfish": "SHELL"},
    "Pelagics": {"Capelin": "CAP", "Herring": "HER", "Mackerel": "MAC", "Salmon": "SAL",
                 "Tuna": "TUNA", "Swordfish": "SWO", "Total pelagics": "PEL"},
}
GREENLAND = {
    "Torsk": ("COD", "Atlantic cod"), "Hellefisk": ("HAL", "Greenland halibut"),
    "Rejer": ("SHR", "Northern prawn"), "Krabber": ("CRAB", "Snow crab"),
    "Lodde": ("CAP", "Capelin"), "Rødfisk": ("RED", "Redfish"),
}
# A new subtotal or regrouping would change GL-ALL, so review the full set of keys.
GL_CODES = set(GREENLAND) | {
    "Andre rejearter", "Brosme", "Ising", "Kuller", "Laks", "Lange", "Rokke", "Sej",
    "Sild", "Søpindsvin", "Uuvaq", "Stenbider", "Havkat", "Fjeldørred", "Polar torsk",
    "Helleflynder", "Skolæst", "Andre arter",
}
FAROE = {
    "Fishery by measure and year": {"Weight": "ALL"},
    "Fishery, Weight, Faroe Islands by Species (ASFIS2022) and year":
        {"Haddock": "HAD", "Atlantic cod": "COD", "Saithe(=Pollock)": "POL"},
    "Fishery, Weight by Species (ASFIS2022) and year":
        {"Atlantic mackerel": "MAC", "Atlantic herring": "HER", "Blue whiting(=Poutassou)": "WHI"},
}
# Minimum end years of diagnostic models in the initial release.
PACIFIC = {"YFT": 2021, "BET": 2021, "ALB": 2022, "SKJ": 2024, "SWO": 2023}


def canada_file(doc):
    """Resolve the annual edition from the public catalogue rather than freezing its filename."""
    package = doc["result"]
    if not doc["success"] or package["id"] != PACKAGE:
        raise ValueError("Check Fisheries and Oceans Canada catalogue record")
    files = {}
    for r in package["resources"]:
        match = re.fullmatch(r"1990-([0-9]{4}) Commercial Seafisheries Landings EN", r["name"])
        if not match or r["format"] != "CSV":
            continue
        prefix = f"https://api-proxy.edh-cde.dfo-mpo.gc.ca/catalogue/records/{PACKAGE}/attachments/"
        if not r["url"].startswith(prefix):
            raise ValueError("Check landings attachment host")
        unique(files, int(match[1]), r["url"])
    return files[max(files)]


def canada(blob, before):
    years = {}
    for r in csv.DictReader(StringIO(blob.decode("cp1252"))):
        # DFO appends footnotes in the year column after the data rows.
        if not r["Province"] and not r["Year"].isdigit():
            continue
        year = natural(r["Year"])
        if not BASE <= year < before:
            continue
        key = None
        if r["Species Group"] == r["Species"] == "Grand total":
            key = PROVINCES.get(r["Province"])
        elif r["Province"] == "Canada":
            key = FISH.get(r["Species Group"], {}).get(r["Species"])
        if key:
            raw = r["Quantity (kgs)"]
            if not re.fullmatch(r"[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+", raw):
                raise ValueError(f"Invalid or suppressed DFO quantity in {year}")
            unique(years.setdefault(year, {}), key, int(raw.replace(",", "")))
    series = {}
    for year, vals in years.items():
        # Never add a coast to the provinces it already contains.
        east = sum(vals[k] for k in ("NL", "NB", "NS", "PE", "QC"))
        if abs(east - vals["ATL"]) > 5 or abs(vals["ATL"] + vals["BC"] - vals["ALL"]) > 2:
            raise ValueError("Check Canadian live-weight totals")
        for code, kilos in vals.items():
            series.setdefault("CA-" + code, {})[year] = kilos / 1000
    return series


def greenland(doc, before):
    dims = doc["dimension"]
    fish, years = (dims[k]["category"] for k in ("species", "time"))
    count, width = len(fish["index"]), len(years["index"])
    if (doc["source"] != "Statistics Greenland" or doc["id"] != ["species", "enhed", "time"]
            or doc["size"] != [count, 1, width] or len(doc["value"]) != width * count
            or sorted(fish["index"].values()) != list(range(count)) or fish["index"].keys() != GL_CODES
            or sorted(years["index"].values()) != list(range(width))
            or dims["enhed"]["category"]["label"] != {"TON": "Tonnes"}
            or dims["enhed"]["category"]["index"] != {"TON": 0}
            or "live weight" not in " ".join(doc["note"]).lower() or doc.get("status")
            or any(fish["label"].get(k) != name for k, (_, name) in GREENLAND.items())):
        raise ValueError("Check Statistics Greenland FIX012 units, species or disclosure flags")
    result = {}
    for y, col in years["index"].items():
        year = natural(y)
        if not BASE <= year < before:
            continue
        values = doc["value"][col::width]
        if any(type(v) not in (int, float) or not math.isfinite(v) or v < 0 for v in values):
            raise ValueError("Invalid Greenland species weight")
        # FIX012 has no total category. Sum all species, including other species.
        result.setdefault("GL-ALL", {})[year] = sum(values)
        for k, (code, _) in GREENLAND.items():
            result.setdefault("GL-" + code, {})[year] = values[fish["index"][k]]
    return result


def faroe(page, before):
    """Read the publisher's embedded annual Px tables, without executing page scripts."""
    text = page.decode("utf-8")
    result = {}
    for start in re.finditer(r"savedResultText:\s*(?=\{)", text):
        table = json.JSONDecoder().raw_decode(text, start.end())[0]
        meta = table["metadata"]
        title = meta["TITLE"]["TABLE"]
        if title not in FAROE:
            continue
        stub = meta["STUB"]["TABLE"]
        names, dates = meta["VALUES"][stub], meta["VALUES"]["year"]
        if stub == "measure" and names == ["Value"]:
            continue  # The annual DKK table shares its title with the total kg table.
        values = table["data"]
        # The saved query has one trailing delimiter after its final cell.
        if len(values) == len(names) * len(dates) + 1 and values[-1] == "":
            values = values[:-1]
        if (meta["MATRIX"]["TABLE"] != "AVR01020_FISKNV_AR" or meta["HEADING"]["TABLE"] != "year"
                or meta["UNITS"]["TABLE"] != "kg and DKK" or set(names) != set(FAROE[title])
                or len(values) != len(names) * len(dates)
                or (stub == "measure" and meta["CODES"]["measure"] != "MASS")):
            raise ValueError("Check Faroese landed-weight table")
        for i, name in enumerate(names):
            series = {}
            for j, y in enumerate(dates):
                year = natural(y)
                if BASE <= year < before:
                    kg = values[i * len(dates) + j]
                    if not re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", kg):
                        raise ValueError("Missing Faroese weight")
                    unique(series, year, round(float(kg) / 1000, 8))
            unique(result, "FO-" + FAROE[title][name], series)
    return result


def pacific(blob, before):
    """One whole-stock catch series per species. Do not splice different model vintages."""
    models = {}
    for r in csv.DictReader(StringIO(blob.decode("utf-8-sig"))):
        if r["SPECIES"] not in PACIFIC:
            continue
        if (r["DATAFLOW"] != "SPC:DF_SAM_CATCH(2.0)" or r["INDICATOR"] != "catch"
                or r["FREQ"] != "A" or r["UNIT_MEASURE"] != "T" or r["OBS_STATUS"]
                or any(r[k] != "_T" for k in ("AREA", "FISHERY", "AGE", "SEX", "STAGE"))):
            raise ValueError("Expected annual whole-stock catch in tonnes")
        version, year = natural(r["YEAR_MODEL"]), natural(r["TIME_PERIOD"])
        if not BASE <= year < before or not year <= version <= before:
            raise ValueError("Check Pacific stock assessment year")
        key = "SPC-" + r["SPECIES"]
        unique(models.setdefault(key, {}).setdefault(version, {}), year, float(r["OBS_VALUE"]))
    versions = {key: max(vintages) for key, vintages in models.items()}
    return {k: models[k][v] for k, v in versions.items()}, versions


def compare(meta, series, models, latest):
    if series.keys() != meta["labels"].keys() or models.keys() != {"SPC-" + k for k in PACIFIC}:
        raise ValueError("Check missing or unexpected fisheries series")
    sources = {s["key"]: s["source"] for s in meta["sources"]}
    editions = {}
    for code in meta["labels"]:
        region, name = code.split("-", 1)
        years = series[code]
        until = PACIFIC[name] if region == "SPC" else (2024 if region == "CA" else 2025)
        if (not years or max(years) < until or sorted(years) != list(range(BASE, max(years) + 1))
                or not years[BASE] or any(not math.isfinite(q) or q < 0 for q in years.values())):
            raise ValueError(f"Check annual fisheries observations for {code}")
        for year, weight in sorted(years.items()):
            value = round(100 * weight / years[BASE], 2)
            prev = years.get(year - 1)
            delta = round(100 * (weight / prev - 1), 2) if prev else None
            detail = f"{weight:,} tonnes in {year}."
            if code in models:
                detail += f" Catch estimate from the {models[code]} assessment."
            if year > BASE:
                detail += f" {value-100:+.2f}% since {BASE}."
            editions.setdefault(f"{year}-01", []).append(
                row(code, meta["labels"][code], value, detail, quantity=weight, quantity_unit="tonnes",
                    provisional=False, change_pct=delta, source=sources[region], model_year=models.get(code)))
    cache = {}
    for period, ref in latest.items():
        f = ref["file"]
        if f not in cache:
            cache[f] = {e["hash"]: {r["id"] for r in e["rows"]} for e in read(DATA / meta["id"] / f)}
        if cache[f][ref["hash"]] - {r["id"] for r in editions.get(period, [])}:
            raise ValueError(f"Missing archived fisheries observation in {period}")
    return editions


def collect_source(meta, seed, index, errors):
    def fetch(name, url, body=None):
        return (seed / name).read_bytes() if seed else get(url, limit=5_000_000, body=body)

    before = date.today().year
    urls = {s["key"]: s["url"] for s in meta["sources"]}
    attachment = canada_file(json.loads(fetch("dfo.json", urls["CA"])))
    series = canada(fetch("dfo.csv", attachment), before)
    series.update(greenland(json.loads(fetch("FIX012.json", urls["GL"], meta["request"]["body"])), before))
    series.update(faroe(fetch("AVR01020.html", urls["FO"]), before))
    stock, models = pacific(fetch("DF_SAM_CATCH.csv", urls["SPC"]), before)
    series.update(stock)
    checked = now()
    for period, rows in sorted(compare(meta, series, models, index["latest"]).items()):
        yield period, rows[0]["source"], rows, checked
