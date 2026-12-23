"""Monthly records read directly from the agencies' published files."""

import datetime as dt
import io
import math
import re
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from collections import defaultdict
from functools import lru_cache
from statistics import mean

from drawers import row

# Each public chart documents its file, human-readable link and series in about.json.
# Refuse a change of input without review, including a switch back to an aggregator.
BLS = "https://download.bls.gov/pub/time.series/"
BOARD = "https://www.federalreserve.gov/releases/"
STARTS = "https://www.census.gov/construction/nrc/xls/starts_cust.xlsx"
LABOUR = BLS + "ln/ln.data.1.AllData"
HOUSEHOLD = ("LNS14000000", "LNS12300000", "LNS11300002")
BOARD_FILES = {
    "H10": ("H10", {"RXI_N.B.CA": "Number"}),
    "H15": ("H15", {"RIFLGFCY10_N.B": "Percent:_Per_Year", "RIFLGFCY02_N.B": "Percent:_Per_Year"}),
    "G17": ("IP_MAJOR_INDUSTRY_GROUPS", {"IP.B50001.S": "Index:_2022_100"}),
}


def put(series, date, value):
    dt.date.fromisoformat(date)
    number = float(value)
    if date in series or not math.isfinite(number):
        raise ValueError("Duplicate date or invalid agency observation")
    series[date] = number


def bls(lines, codes):
    """Exact series only. M13 is an annual average. A dash marks a gap."""
    result = {key: {} for key in codes}
    if next(lines, b"").split()[:4] != [b"series_id", b"year", b"period", b"value"]:
        raise ValueError("Unexpected BLS columns")
    prefixes = tuple(key.encode() for key in codes)
    for line in lines:
        if not line.startswith(prefixes):
            continue
        code, year, period, value, *_ = line.decode("ascii").split()
        if code in result and re.fullmatch(r"M(0[1-9]|1[0-2])", period) and value != "-":
            put(result[code], f"{year}-{period[1:]}-01", value)
    return result


@lru_cache(maxsize=1)
def household():
    # Share one large CPS file across the three charts in this collector process.
    # Stream the file and retain only the selected monthly rows.
    req = urllib.request.Request(LABOUR, headers={
        "User-Agent": "CoolCode.ca public archive (+https://coolcode.ca/about/)"
    })
    with urllib.request.urlopen(req, timeout=120) as response:
        if response.geturl() != LABOUR:
            raise ValueError("Review the new BLS download location")
        return bls(response, HOUSEHOLD)


def board(data, release):
    """Read a single dataset. G.17 repeats the total in several tables."""
    dataset, units = BOARD_FILES[release]
    result = {key: {} for key in units}
    active = False
    code = None
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        name = release + "_data.xml"
        if archive.getinfo(name).file_size > 180_000_000:
            raise ValueError("Unexpected Board file size")
        with archive.open(name) as stream:
            for event, node in ET.iterparse(stream, events=("start", "end")):
                tag = node.tag.split("}")[-1]
                if event == "end":
                    node.clear()
                    if tag == "Series":
                        code = None
                    if tag == "DataSet" and active:
                        break
                elif tag == "DataSet":
                    active = node.get("id") == dataset
                elif active and tag == "Series":
                    code = node.get("SERIES_NAME")
                    if code in units:
                        # H.10 changed Number to Currency for the same daily
                        # CAD quotation. Require both CAD identifiers on the new format.
                        cad = release == "H10" and code == "RXI_N.B.CA" and (
                            node.get("UNIT"), node.get("CURRENCY"), node.get("FX"), node.get("FREQ")
                        ) == ("Currency", "CAD", "CAD", "9")
                        if node.get("UNIT_MULT") != "1" or (node.get("UNIT") != units[code] and not cad):
                            raise ValueError("Review changed Board units or index base")
                elif active and tag == "Obs" and code in units:
                    if node.get("OBS_STATUS") == "ND":
                        continue
                    if node.get("OBS_STATUS") != "A" or node.get("OBS_VALUE") == "-9999":
                        raise ValueError("Review Board observation status")
                    put(result[code], node.attrib["TIME_PERIOD"], node.attrib["OBS_VALUE"])
    if not all(result.values()):
        raise ValueError("Missing Board series")
    return result


def housing(data):
    import openpyxl

    book = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    try:
        rows = list(book["Seasonally Adjusted"].iter_rows(max_col=2, values_only=True))
        if ("Housing Units Started" not in rows[0][0] or "Thousands" not in rows[1][0]
                or rows[3][0] != "Seasonally adjusted annual rate"
                or rows[4] != ("Month", "United States") or rows[5][1] != "Total"):
            raise ValueError("Review Census housing table headings")
        result = {}
        for date, value in rows[6:]:
            if isinstance(date, dt.date):
                put(result, date.strftime("%Y-%m-%d"), value)
        return result
    finally:
        book.close()


def months(series, daily):
    first, *others = series
    grouped = defaultdict(list)
    for date, value in sorted(first.items()):
        if others:
            if date not in others[0]:
                continue
            value -= others[0][date]
        grouped[date[:7]].append(value)
    if not grouped:
        raise ValueError("No matching dates")
    for month, values in sorted(grouped.items()):
        if not daily and len(values) != 1:
            raise ValueError("Expected a single monthly reading")
        yield month, round(mean(values), 5), len(values)


def records(meta, fetch, *, offline=False):
    k, url, codes = meta["id"], meta["feed"], meta["series"]
    release = meta.get("release")
    daily = release in ("H10", "H15")
    if release in BOARD_FILES and url == BOARD + release.lower() + "/data/FRB_" + release.lower() + "_xml.zip":
        if codes != list(BOARD_FILES[release][1]):
            raise ValueError("Check Board series and subtraction order")
        values = board(fetch(k, url), release)
    elif url == LABOUR and not offline:
        values = household()
    elif url.startswith(BLS):
        values = bls(io.BytesIO(fetch(k, url)), codes)
    elif url == STARTS:
        values = {codes[0]: housing(fetch(k, url))}
    else:
        raise ValueError("Unreviewed economic source")
    for month, value, count in months([values[c] for c in codes], daily):
        detail = " minus ".join(codes)
        if daily:
            detail += f" · mean of {count} reported days"
        yield month, row(k, meta["name"], value, detail, source=meta["url"])
