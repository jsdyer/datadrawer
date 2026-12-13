"""Payroll shares for Canadian municipal accounts, local sectors and South African metros."""
import csv
from datetime import date
from io import BytesIO, TextIOWrapper
import json
import re
from zipfile import ZipFile

from drawers import DATA, get, now, read, row
from drawers.profiles import natural, unique


PROVINCES = dict(zip("10 11 12 13 24 35 46 47 48 59 60 61 62".split(),
                     "NL PE NS NB QC ON MB SK AB BC YT NT NU".split(), strict=True))
EXPENSE = "Expense [2]"
PAY = "Compensation of employees [21]"


def point(key, name, year, pay, total, scope, url, provisional=False, published=None, summed=False):
    if not 0 < pay < total:
        raise ValueError(f"Check employee costs and expenses in {key} {year}")
    metro = scope == "metro"
    currency = "ZAR" if metro else "CAD"
    fiscal_end = f"30 Jun {year}" if metro else f"nearest 31 Dec {year}"
    detail = f"{currency} {pay:,} of {total:,} in expenses. Fiscal year ending {fiscal_end}."
    if provisional:
        detail += " Preliminary."
    if summed:
        detail += " Total calculated from reported expense lines."
    if published:
        detail += f" National Treasury · published {published}."
    return row(key, name, round(100 * pay / total, 2), detail, numerator=pay, denominator=total,
               scope=scope, currency=currency, fiscal_end=fiscal_end, provisional=provisional,
               basis="sum of expense lines" if summed else "reported", published=published, source=url)


def canada(blob, spec, labels):
    """DGUID municipal rows exclude separate enterprises and regional allocations."""
    local = spec["key"] == "PT"
    file, unit, factor, scope = (("10100020.csv", "millions", 1_000_000, "local sector") if local
                                 else ("10100169.csv", "thousands", 1000, "municipality"))
    values = {}
    with ZipFile(BytesIO(blob)) as z:
        if z.getinfo(file).file_size > 45_000_000:
            raise ValueError("Unexpected Canadian table size")
        with TextIOWrapper(z.open(file), encoding="utf-8-sig", newline="") as stream:
            for r in csv.DictReader(stream):
                item = r["Statement of operations and balance sheet"]
                if item not in (PAY, EXPENSE) or r["Display value"] != "Stocks":
                    continue
                year = natural(r["REF_DATE"])
                if local:
                    if year < 2008:  # 2007 is suppressed.
                        continue
                    if r["Public sector components"] != "Municipalities and other local public administrations":
                        continue
                    if not re.fullmatch(r"\d{4}A0002\d{2}", r["DGUID"]):
                        continue
                    key = "CA-" + PROVINCES[r["DGUID"][-2:]]
                else:
                    if not re.fullmatch(r"\d{4}A0005\d{7}", r["DGUID"]):
                        continue
                    key = "CA-" + r["DGUID"][-7:]
                if key not in labels:
                    continue
                if (r["SCALAR_FACTOR"] != unit or r["UOM"] != "Dollars" or r["STATUS"]
                        or r["SYMBOL"] not in ("", "r", "p")):
                    raise ValueError(f"Unexpected amounts in {key} {year}")
                unique(values.setdefault((key, year), {}), item, (natural(r["VALUE"]) * factor, r["SYMBOL"]))
    for (key, year), parts in values.items():
        if parts.keys() != {PAY, EXPENSE}:
            raise ValueError(f"Missing expense or compensation in {key} {year}")
        yield year, point(key, labels[key], year, parts[PAY][0], parts[EXPENSE][0], scope,
                          spec["source"], provisional=any(s == "p" for _, s in parts.values()))


def metros(doc, model, spec, labels):
    """Use the full annual AUDA cube. Never aggregate budgets or month and annual rows."""
    if model["name"] != "incexp_v2" or model["status"] != "ok":
        raise ValueError("Check National Treasury model")
    published = date.fromisoformat(model["model"]["last_updated"][:10])
    filters = {c["ref"]: c["value"] for c in doc["cell"] if c["operator"] == ":"}
    expected = {k[3:] for k in labels if k.startswith("ZA-")}
    if (doc["status"] != "ok" or len(doc["cells"]) != doc["total_cell_count"]
            or filters.get("amount_type.code") != ["AUDA"]
            or filters.get("period_length.length") != ["year"]
            or set(filters["demarcation.code"]) != expected):
        raise ValueError("Expected complete audited annual National Treasury results")
    values = {}
    for r in doc["cells"]:
        key = "ZA-" + r["demarcation.code"]
        year, code = r["financial_year_end.year"], r["item.code"]
        if (key not in labels or type(year) is not int or year != r["financial_period.period"]
                or r["period_length.length"] != "year" or year < 2018 or date(year, 6, 30) > published):
            raise ValueError("Unexpected South African metro or financial period")
        if not "3000" <= code <= "4400":
            continue
        amount = r["amount.sum"]
        if (not re.fullmatch(r"(?:3\d|4[0-4])00", code)
                or (code == "3100" and r["item.label"] != "Employee related costs")
                or (code == "4400" and r["item.label"] != "Total Expenditure")
                or type(amount) not in (int, float) or amount != int(amount)):
            raise ValueError(f"Check National Treasury expense line {code}")
        unique(values.setdefault((key, year), {}), code, int(amount))
    for (key, year), parts in values.items():
        total = parts.pop("4400", None)
        # The v2 archive carries AUDA component lines back to 2018 but adds
        # 4400 only from 2023. Retain signed adjustments in the denominator.
        components = sum(parts.values())
        if total is None:
            if year >= 2023:
                raise ValueError(f"Missing total expenditure in {key} {year}")
            core = {"3100", "3200", "3300", "3400", "3600", "3700", "3800", "3900", "4100"}
            if not core.issubset(parts) or not ("3500" in parts or "4000" in parts):
                continue  # eThekwini 2018–19 lacks several major expense lines.
        elif total != components:
            raise ValueError(f"National Treasury expense total does not reconcile in {key} {year}")
        yield year, point(key, labels[key], year, parts["3100"], components, "metro",
                          spec["source"], published=published.isoformat(), summed=total is None)


def collect_source(meta, seed, index, errors):
    def fetch(file, url):
        return (seed / file).read_bytes() if seed else get(url, limit=4_000_000)

    labels, years = meta["labels"], {}
    for spec in meta["sources"]:
        if spec["key"] == "ZA":
            model = json.loads(fetch("model", spec["model"]))
            readings = metros(json.loads(fetch("za", spec["url"])), model, spec, labels)
        else:
            url = spec["url"]
            readings = canada(fetch(url.rsplit("/", 1)[1], url), spec, labels)
        for year, record in readings:
            unique(years.setdefault(year, {}), record["id"], record)
    floors = {"municipality": 3, "local sector": 18, "metro": 5}
    for k in labels:
        rows = [records[k] for records in years.values() if k in records]
        if not rows or len(rows) < floors[rows[0]["scope"]]:
            raise ValueError(f"Incomplete municipal coverage for {k}")
    # Preserve sparse earlier records on partial refresh even if the year remains.
    cached = {}
    for period, ref in index.get("latest", {}).items():
        name = ref["file"]
        if name not in cached:
            cached[name] = {e["hash"]: {r["id"] for r in e["rows"]}
                            for e in read(DATA / meta["id"] / name)}
        if cached[name][ref["hash"]] - years.get(int(period[:4]), {}).keys():
            raise ValueError(f"Missing previous accounts for {period}")
    # The terms require the date of publication, separate from the retrieval date.
    published = {r["published"] for records in years.values() for r in records.values() if r["published"]}
    if len(published) != 1:
        raise ValueError("Expected a single National Treasury publication date")
    marker = " National Treasury published this edition on "
    credit = meta["attribution"].partition(marker)[0]
    meta["attribution"] = index["attribution"] = credit + marker + published.pop() + "."
    checked = now()
    for year, records in sorted(years.items()):
        rows = [records[k] for k in labels if k in records]
        yield f"{year}-01", rows[0]["source"], rows, checked
