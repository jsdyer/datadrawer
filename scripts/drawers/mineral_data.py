"""Canadian metal production and merchandise trade, distinct monthly measurements.

StatCan vectors are persistent identities. Check the title, dimensions, coordinate,
product, units, scaling, frequency, flags and dates before trusting a vector.
"""
import csv
from datetime import date
from decimal import Decimal
from io import BytesIO, TextIOWrapper
import re
from zipfile import ZipFile

from drawers import get, now, row

VOLUME = "cametals"
TRADE = "camineraltrade"
DIMENSIONS = {
    VOLUME: ["Products", "Variables"],
    TRADE: ["Trade", "Basis", "Seasonal adjustment",
            "North American Product Classification System (NAPCS)"],
}
BASE = ["REF_DATE", "GEO", "DGUID"]
TAIL = "UOM UOM_ID SCALAR_FACTOR SCALAR_ID VECTOR COORDINATE VALUE STATUS SYMBOL TERMINATED DECIMALS".split()
# Local series, product member, official vector, product. A concentrate can
# include material other than the named metal. Do not add production stages.
METALS = (
    ("AL", 1, "v1146004294", "Aluminum (metric tonnes)"),
    ("CO", 4, "v1146005045", "Cobalt recoverable (kilograms)"),
    ("COR", 6, "v1146005576", "Cobalt, refined (kilograms)"),
    ("CUC", 7, "v1146005809", "Copper, concentrates (kilograms)"),
    ("CU", 9, "v1146006298", "Copper, recoverable (kilograms)"),
    ("CUR", 11, "v1146004311", "Copper, refined (kilograms)"),
    ("AU", 16, "v1146004442", "Gold, recoverable (kilograms)"),
    ("FE", 27, "v1146004718", "Iron, concentrates (metric tonnes)"),
    ("LI", 37, "v1146004949", "Lithium, recoverable (kilograms)"),
    ("NIC", 43, "v1146005141", "Nickel, concentrates (kilograms)"),
    ("NI", 45, "v1146005205", "Nickel, recoverable (kilograms)"),
    ("NIR", 47, "v1146005253", "Nickel, refined (kilograms)"),
    ("AG", 66, "v1146005710", "Silver, recoverable (kilograms)"),
    ("ZN", 85, "v1146006247", "Zinc, recoverable (kilograms)"),
)
# Product member, NAPCS group, official label. The vector numbers below use the
# reviewed assignments in this table only. They are never inferred at refresh.
GOODS = (
    (28, "C13", "Metal ores and non-metallic minerals", "v1566910306", "v1566910912"),
    (29, "C131", "Metal ores and concentrates", "v1566910307", "v1566910913"),
    (30, "151", "Iron ores and concentrates", "v1566910308", "v1566910914"),
    (31, "152", "Copper ores and concentrates", "v1566910309", "v1566910915"),
    (32, "153", "Nickel ores and concentrates", "v1566910310", "v1566910916"),
    (33, "154", "Radioactive ores and concentrates", "v1566910311", "v1566910917"),
    (34, "155", "Other metal ores and concentrates", "v1566910312", "v1566910918"),
    (35, "C132", "Non-metallic minerals", "v1566910313", "v1566910919"),
    (36, "161", "Potash", "v1566910314", "v1566910920"),
    (37, "162", "Stone, sand, gravel, clay, and refractory minerals", "v1566910315", "v1566910921"),
    (38, "163", "Diamonds and other non-metallic minerals (except cut gemstones)", "v1566910316", "v1566910922"),
    (40, "C141", "Intermediate metal products", "v1566910318", "v1566910924"),
    (41, "311", "Unwrought iron, steel and ferro-alloys", "v1566910319", "v1566910925"),
    (42, "312", "Basic and semi-finished iron or steel products", "v1566910320", "v1566910926"),
    (43, "321", "Unwrought aluminum and aluminum alloys", "v1566910321", "v1566910927"),
    (44, "322", "Unwrought copper and copper alloys", "v1566910322", "v1566910928"),
    (45, "323", "Unwrought nickel and nickel alloys", "v1566910323", "v1566910929"),
    (46, "324", "Unwrought gold, silver, and platinum group metals, and their alloys", "v1566910324", "v1566910930"),
    (47, "325", "Other unwrought non-ferrous metals and non-ferrous metal alloys", "v1566910325", "v1566910931"),
    (48, "326", "Basic and semi-finished products of non-ferrous metals and non-ferrous metal alloys (except aluminum)", "v1566910326", "v1566910932"),
    (49, "327", "Basic and semi-finished products of aluminum and aluminum alloys", "v1566910327", "v1566910933"),
    (55, "156", "Waste and scrap of metal", "v1566910333", "v1566910939"),
)
SUMS = {
    "C13": ("C131", "C132"),
    "C131": ("151", "152", "153", "154", "155"),
    "C132": ("161", "162", "163"),
    "C141": ("311", "312", "321", "322", "323", "324", "325", "326", "327"),
}
MISSING = {"x": "Suppressed for confidentiality", "..": "Unavailable", "F": "Too unreliable to publish"}
FLAGS = {"": "", "p": "Preliminary", "r": "Revised"}


def definitions(key):
    """Map source coordinates to the expected series ID, label and dimensions."""
    if key == VOLUME:
        for series, member, vector, label in METALS:
            kg = label.endswith("(kilograms)")
            unit = ("Kilograms", "192") if kg else ("Metric tonnes", "214")
            fields = [label, "Quantity produced", *unit, "units", "0"]
            name = label.split(" (")[0].replace("Cobalt recoverable", "Cobalt, recoverable")
            yield f"1.{member}.1", (series, vector, name, fields, "0")
    else:
        for member, code, label, imports, exports in GOODS:
            for number, direction, flow, vector in ((1, "M", "Import", imports), (2, "X", "Export", exports)):
                fields = [flow, "Customs", "Unadjusted", f"{label} [{code}]", "Dollars", "81", "millions", "6"]
                yield f"1.{number}.1.1.{member}", (direction + code, vector, f"{label} · {flow.lower()}s", fields, "1")


def reference_months(meta, record):
    if (len(record) < 10 or record[:2] != [meta["table_title"], meta["product"]]
            or record[3] != meta["url"] or not record[5].startswith("CURRENT -")
            or record[6] != "Monthly" or record[7] != meta["start"] + "-01"
            or record[9] != str(1 + len(DIMENSIONS[meta["id"]]))):
        raise ValueError("Review mineral table identity, dimensions or start date")
    end = date.fromisoformat(record[8])
    if end.day != 1 or end > date.today():
        raise ValueError("Invalid last mineral observation month")
    first = date.fromisoformat(record[7])
    expected = [
        f"{year}-{month:02}" for year in range(first.year, end.year + 1)
        for month in range(1, 13) if first <= date(year, month, 1) <= end
    ]
    if len(expected) < meta["minimum_periods"]:
        raise ValueError("Truncated monthly coverage")
    return expected


def observation(spec, fields):
    series, vector, label, expected, decimals = spec
    prefix = fields[:-7]
    raw_vector, _, raw, flag, symbol, terminated, digits = fields[-7:]
    if (vector != raw_vector or prefix != expected or symbol or terminated or digits != decimals):
        raise ValueError(f"Changed mineral product, vector or units for {vector}")
    if flag in MISSING and raw == "":
        return row(series, label, None, MISSING[flag], vector=vector, status=flag)
    pattern = r"[0-9]+" if digits == "0" else r"[0-9]+\.[0-9]"
    if flag not in FLAGS or not re.fullmatch(pattern, raw):
        raise ValueError(f"Review value or flag on mineral vector {vector}")
    value = Decimal(raw)
    if expected[-4] == "Kilograms":
        value /= 1000
    return row(series, label, int(value) if value == int(value) else float(value),
               FLAGS[flag], vector=vector, status=flag)


def check_sums(items):
    """Each published trade series rounds independently to C$0.1 million."""
    for direction in ("X", "M"):
        for total, parts in SUMS.items():
            values = [items[direction + k]["value"] for k in (total, *parts)]
            if None in values:
                continue
            subtotal, *components = [round(x * 10) for x in values]
            if abs(subtotal - sum(components)) * 2 > len(values):
                raise ValueError(f"Trade subtotal does not reconcile for {direction + total}")


def select_rows(meta, months, reader):
    key = meta["id"]
    columns = BASE + DIMENSIONS[key] + TAIL
    if next(reader, None) != columns:
        raise ValueError("Check mineral column names and order")
    specs = dict(definitions(key))
    vectors = {fields[1] for fields in specs.values()}
    periods = {month: {} for month in months}
    size = len(columns)
    for r in reader:
        if len(r) != size or r[0] not in periods:
            raise ValueError("Check mineral export width and dates")
        spec = specs.get(r[-6])
        if spec is None:
            if r[-7] in vectors:
                raise ValueError("Known mineral vector moved to a different coordinate")
            continue
        if r[1:3] != ["Canada", "2021A000011124"]:
            raise ValueError("Incorrect national geography in mineral file")
        month, series = periods[r[0]], spec[0]
        if series in month:
            raise ValueError("Duplicate monthly mineral observation")
        month[series] = observation(spec, r[3:])
    for period, items in periods.items():
        if len(items) != len(specs) or not any(r["value"] is not None for r in items.values()):
            raise ValueError(f"Incomplete mineral coverage for {period}")
        if key == TRADE:
            check_sums(items)
    return periods


def load(meta, payload):
    product = meta["product"]
    with ZipFile(BytesIO(payload)) as archive:
        names = sorted(archive.namelist())
        if names != [product + ".csv", product + "_MetaData.csv"] or any(
                info.file_size > 180_000_000 for info in archive.infolist()):
            raise ValueError("Unexpected monthly mineral ZIP")
        # The explanatory section contains quotes inside text. Only its first
        # two records define the table identity and coverage.
        with archive.open(names[1]) as doc:
            head = csv.reader(TextIOWrapper(doc, encoding="utf-8-sig", newline=""))
            next(head)
            months = reference_months(meta, next(head))
            for _ in head:
                pass
        with archive.open(names[0]) as doc:
            table = csv.reader(TextIOWrapper(doc, encoding="utf-8-sig", newline=""), strict=True)
            return select_rows(meta, months, table)


def collect_source(meta, seed, index, errors):
    path = meta["product"] + "-eng.zip"
    data = (seed / path).read_bytes() if seed else get(meta["feed"], limit=18_000_000)
    periods = load(meta, data)
    stamp = now()
    for month, items in periods.items():
        yield month, meta["feed"], list(items.values()), stamp
