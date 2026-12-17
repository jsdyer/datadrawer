"""Country histories from a reviewed, fixed Penn World Table workbook.

The three collections share one bounded public download per collection run.
The byte check precedes workbook parsing. A changed file needs a new review.
"""
from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP
from functools import lru_cache
from io import BytesIO
from math import isfinite
import re

from openpyxl import load_workbook

from drawers import get, now, row, sha


SOURCE = "https://dataverse.nl/api/access/datafile/554105"
DIGEST = "7b337e94f39dfe304bc459e433f8ce0624496c812707ae0c924888f5142b3ab3"
YEARS = range(1950, 2024)
ECONOMIES = 185
FIELDS = {
    "pwtoutput": ("rgdpo", "emp", "avh"),
    "pwtliving": ("rgdpe", "pop"),
    "pwtlabour": ("labsh",),
}
MEASURES = tuple(key for fields in FIELDS.values() for key in fields)
REQUIRED = ("countrycode", "country", "year", *MEASURES, "i_outlier")


def panel(header, rows, *, years=YEARS, economies=ECONOMIES):
    """Require the entire rectangular source, even the all-blank early years."""
    if not set(REQUIRED) <= set(header) or len(set(header)) != len(header):
        raise ValueError("Missing or duplicate PWT columns")
    columns = [header.index(key) for key in REQUIRED]
    data, names = {}, {}
    for values in rows:
        if all(value is None for value in values):
            continue
        if len(values) != len(header):
            raise ValueError("Truncated PWT row")
        code, name, year, *numbers, flag = [values[i] for i in columns]
        if (not isinstance(code, str) or not re.fullmatch("[A-Z]{3}", code)
                or not isinstance(name, str) or not name.strip()
                or names.setdefault(code, name) != name):
            raise ValueError("Missing or inconsistent PWT identity")
        if type(year) is not int or year not in years or (code, year) in data:
            raise ValueError(f"Invalid or repeated PWT year for {code}")
        inputs = dict(zip(MEASURES, numbers))
        for key, number in inputs.items():
            if number is None:
                continue
            if (type(number) not in (int, float) or not isfinite(number)
                    or number <= 0 or (key == "labsh" and number > 1)):
                raise ValueError(f"Invalid PWT {key} for {code} in {year}")
        # The reviewed file pairs both GDP variables with population and a
        # price-level status. Employment and hours have narrower coverage.
        gdp = inputs["rgdpo"] is not None
        if (gdp != (inputs["rgdpe"] is not None) or gdp != (inputs["pop"] is not None)
                or flag not in (("Regular", "Outlier") if gdp else (None,))
                or not gdp and any(value is not None for value in numbers)
                or inputs["avh"] is not None and inputs["emp"] is None):
            raise ValueError(f"Misaligned PWT inputs for {code} in {year}")
        data[code, year] = (name, inputs, flag)
    # Keys are unique and bounded to the edition, so this also checks every
    # country's first and last rows, even when measurements are absent.
    if len(names) != economies or len(data) != len(names) * len(years):
        raise ValueError("Incomplete PWT country and year grid")
    return data


def workbook(raw):
    if sha(raw) != DIGEST:
        raise ValueError("Penn World Table file changed. Review its release, units and coverage.")
    book = load_workbook(BytesIO(raw), read_only=True, data_only=False, keep_links=False)
    try:
        if book["Info"]["A1"].value != "Penn World Table, version 11.0":
            raise ValueError("Review PWT edition")
        # Excel marks the final worksheet row as used, even after the actual
        # observations. Ignore its inflated dimensions, never index by position.
        sheet = book["Data"]
        sheet.reset_dimensions()
        cells = sheet.iter_rows(values_only=True, max_col=51)
        return panel(next(cells), cells)
    finally:
        book.close()


@lru_cache(maxsize=1)
def download():
    return workbook(get(SOURCE, limit=8 * 1024 * 1024))


def observation(metric, code, name, inputs, flag):
    """Keep the exact inputs and round once, after cancelling the millions."""
    fields = {k: inputs[k] for k in FIELDS[metric]}
    if None in fields.values():
        return None
    d = {k: Decimal(str(v)) for k, v in fields.items()}
    if metric == "pwtoutput":
        value = d["rgdpo"] / (d["emp"] * d["avh"])
        detail = f'{d["emp"]:,.3f} million people at work × {d["avh"]:,.2f} hours on average'
    elif metric == "pwtliving":
        value = d["rgdpe"] / d["pop"]
        detail = f'Expenditure-side GDP divided by {d["pop"]:,.4f} million people'
    else:
        value = d["labsh"] * 100
        detail = "Labour compensation as a share of GDP at national prices"
    if flag == "Outlier" and metric != "pwtlabour":
        detail += " · PWT flags a GDP price level as an outlier"
    return row(code, name, float(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)),
               detail, inputs=fields)


def reading_digest(grouped):
    """Canonical ISO3/year/rounded reading checked separately in the workbook XML."""
    points = sorted((r["id"], year, r["value"]) for year, rows in grouped.items() for r in rows)
    return sha("".join(f"{code},{year},{value:.2f}\n" for code, year, value in points))


def histories(meta, data, *, years=YEARS):
    """A missing ingredient yields a gap, never a zero or a carried value."""
    metric = meta["id"]
    grouped, names = defaultdict(list), {}
    for (code, year), (name, inputs, flag) in data.items():
        record = observation(metric, code, name, inputs, flag)
        if record is not None:
            grouped[year].append(record)
            names[code] = name
    if set(grouped) != set(years) or names != meta["labels"]:
        raise ValueError("Review PWT country labels and year coverage")
    count = sum(len(batch) for batch in grouped.values())
    audit = {"source_rows": len(data), "observations": count, "missing_inputs": len(data) - count}
    if audit != meta["coverage_counts"]:
        raise ValueError("Review PWT available and unavailable country-years")
    if reading_digest(grouped) != meta["reading_sha256"]:
        raise ValueError("Review PWT country, year and value assignments")
    return grouped


def collect_source(meta, seed, index, errors):
    if (meta["id"] not in FIELDS or meta["feed"] != SOURCE or meta["request"]["url"] != SOURCE
            or meta["sha256"] != DIGEST):
        raise ValueError("Unexpected Penn World Table source")
    data = workbook((seed / "pwt110.xlsx").read_bytes()) if seed else download()
    grouped = histories(meta, data)
    observed = now()
    for year in sorted(grouped):
        yield f"{year}-01", SOURCE, grouped[year], observed, "Penn World Table 11.0"
