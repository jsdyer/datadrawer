"""Table 11-10-0065-01. Check both sections of the release and publish adjusted ratios."""

from collections import defaultdict
import csv
from datetime import date
from decimal import Decimal
from io import BytesIO, TextIOWrapper
import re
from zipfile import ZipFile

from drawers import get, now, row


ADJUSTMENTS = {1: "Seasonally adjusted at annual rates", 2: "Unadjusted"}
HEADER = ["REF_DATE", "GEO", "DGUID", "Seasonal adjustment", "Estimates",
          *"UOM UOM_ID SCALAR_FACTOR SCALAR_ID VECTOR COORDINATE VALUE STATUS SYMBOL TERMINATED DECIMALS".split()]
LABELS = (
    "", "Household income", "Compensation of employees", "Net mixed income", "Property income received",
    "Current transfers received", "Household outlays", "Property income paid", "Current transfers paid",
    "Household final consumption expenditure", "Disposable income", "Plus: Interest paid",
    "Equals: disposable income before payment of interest", "Total debt payments",
    "Mortgage debt payments", "Non-mortgage debt payments", "Total obligated payments of principal",
    "Obligated mortgage principal payments", "Obligated non-mortgage principal payments",
    "Total interest paid", "Mortgage interest paid", "Non-mortgage interest paid",
    "Debt service ratio", "Mortgage debt service ratio", "Non-mortgage debt service ratio",
    "Debt service ratio, interest only", "Mortgage debt service ratio, interest only",
    "Non-mortgage debt service ratio, interest only", "Of which: consumer debt service ratio, interest only",
    "Of which: consumer debt",
)
# Match by estimate ID, not by the order in which estimates happen to occur.
# Consumer debt interest (29) is a subset of non-mortgage interest (21).
PAYMENT = {22: 13, 23: 14, 24: 15, 25: 19, 26: 20, 27: 21, 28: 29}


def vector(adjustment, estimate):
    if estimate == 29:
        return f"v{1001757402 + adjustment}"
    return f"v{1001696791 + (adjustment - 1) * 28 + estimate}"


def coverage(meta, stream):
    reader = csv.reader(stream, strict=True)
    next(reader)
    title, product, _, url, _, state, frequency, start, end, dimensions, *_ = next(reader)
    if (title != "Debt service indicators of households, national balance sheet accounts"
            or product != "11100065" or url != meta["url"] or not state.startswith("CURRENT -")
            or frequency != "Quarterly" or start != "1990-01-01" or dimensions != "3"
            or not re.fullmatch(r"\d{4}-(01|04|07|10)-01", end) or date.fromisoformat(end) > date.today()):
        raise ValueError("Check debt service table identity and coverage")
    periods = [f"{y}-{m:02d}" for y in range(1990, int(end[:4]) + 1)
               for m in (1, 4, 7, 10) if f"{y}-{m:02d}" <= end[:7]]
    if len(periods) < meta["minimum_periods"]:
        raise ValueError("Incomplete debt service release")
    # Check the independent metadata dictionary, including the consumer interest hierarchy.
    for fields in reader:
        if fields[:2] == ["Dimension ID", "Member Name"]:
            break
    expected = {("1", "1"): "Canada", **{("2", str(i)): name for i, name in ADJUSTMENTS.items()},
                **{("3", str(i)): LABELS[i] for i in range(1, 30)}}
    for fields in reader:
        if not fields:
            break
        dim, name, _, code, parent, terminated, *_ = fields
        if (expected.pop((dim, code), None) != name.strip() or terminated
                or dim == "3" and code in ("28", "29") and parent != {"28": "27", "29": "21"}[code]):
            raise ValueError("Check debt service member labels or hierarchy")
    if expected:
        raise ValueError("Missing debt service metadata")
    return periods


def amount(fields):
    period, geo, dguid, adjustment, name, unit, unit_id, scale, scale_id, key, coordinate, value, status, symbol, terminated, digits = fields
    if not re.fullmatch(r"1\.[12]\.([1-9]|[12]\d)", coordinate):
        raise ValueError(f"Invalid coordinate {coordinate}")
    _, block, i = map(int, coordinate.split("."))
    if (geo != "Canada" or dguid != "2016A000011124" or adjustment != ADJUSTMENTS[block]
            or name.strip() != LABELS[i] or key != vector(block, i)):
        raise ValueError(f"Debt series identity mismatch at {period} {coordinate}")
    units = ("Ratio", "270", "units", "0", "2") if i in PAYMENT else ("Dollars", "81", "millions", "6", "0")
    if (unit, unit_id, scale, scale_id, digits) != units:
        raise ValueError(f"Changed debt service units in {key}")
    if (status or terminated or symbol not in ("", "r", "p")
            or not re.fullmatch(r"[0-9]+\.[0-9]{2}" if i in PAYMENT else r"[0-9]+", value)):
        raise ValueError(f"Missing or invalid debt service observation {period} {key}")
    return block, i, Decimal(value), symbol


def reconcile(values, period, block):
    v = values
    if v.keys() != set(range(1, 30)):
        raise ValueError(f"Missing estimate in {period}")
    # Components are expressed in whole millions, times four for annualized amounts.
    # In a few quarters the principal and interest splits have offsetting differences.
    tolerance = 4 if block == 1 else 1
    if (v[12] <= 0 or v[12] != v[10] + v[11] or v[11] != v[19] or v[29] > v[21]
            or v[13] != v[14] + v[15] or v[13] != v[16] + v[19] or v[14] != v[17] + v[20]
            or v[15] != v[18] + v[21] or abs(v[19] - v[20] - v[21]) > tolerance):
        raise ValueError(f"Debt service amounts do not reconcile in {period}")
    for i, j in PAYMENT.items():
        if abs(100 * v[j] - v[i] * v[12]) > Decimal("0.005") * v[12]:
            raise ValueError(f"Debt ratio differs from payments divided by income in {period} {vector(block, i)}")


def unpack(meta, payload):
    rows, flags = defaultdict(dict), {}
    with ZipFile(BytesIO(payload)) as archive:
        if (sorted(archive.namelist()) != ["11100065.csv", "11100065_MetaData.csv"]
                or sum(f.file_size for f in archive.infolist()) > 8_000_000):
            raise ValueError("Expected a debt service CSV and metadata")
        with TextIOWrapper(archive.open("11100065_MetaData.csv"), encoding="utf-8-sig", newline="") as stream:
            periods = coverage(meta, stream)
        with TextIOWrapper(archive.open("11100065.csv"), encoding="utf-8-sig", newline="") as stream:
            reader = csv.reader(stream, strict=True)
            if next(reader) != HEADER:
                raise ValueError("Changed debt service columns")
            for fields in reader:
                if len(fields) != len(HEADER):
                    raise ValueError(f"Malformed debt service CSV row {reader.line_num}")
                period = fields[0]
                block, i, value, symbol = amount(fields)
                group = rows[period, block]
                if i in group:
                    raise ValueError(f"Duplicate debt observation {period} {fields[9]}")
                group[i] = value
                if symbol:
                    flags[period, block, i] = {"p": "preliminary", "r": "revised"}[symbol]
    if rows.keys() != {(p, b) for p in periods for b in ADJUSTMENTS}:
        raise ValueError("Missing or unexpected debt service quarter")
    for (period, block), values in rows.items():
        reconcile(values, period, block)
    result = {}
    for p in periods:
        group = rows[p, 1]
        result[p] = [
            row(vector(1, i), LABELS[i].removeprefix("Of which: ").capitalize(), float(group[i]),
                "Seasonally adjusted · " + vector(1, i) + (" · " + flags[p, 1, i] if (p, 1, i) in flags else ""),
                payment_millions=int(group[j]), income_millions=int(group[12]), payment_vector=vector(1, j))
            for i, j in PAYMENT.items()
        ]
    return result


def collect_source(meta, seed, index, errors):
    data = (seed / "11100065.zip").read_bytes() if seed else get(meta["feed"], 4_000_000)
    history = unpack(meta, data)
    if index["latest"].keys() - history.keys():
        raise ValueError("Previously published debt service quarter missing")
    observed = now()
    for period, rows in history.items():
        yield period, meta["feed"], rows, observed
