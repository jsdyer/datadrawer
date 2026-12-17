"""Annual Statistics Canada tables. Read both members of one public ZIP per check."""

from collections import defaultdict
import csv
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from io import BytesIO, TextIOWrapper
import re
from typing import NamedTuple
from zipfile import ZipFile

from drawers import dump, row, sha


DIMENSIONS = {
    "carents": ("Type of structure", "Type of unit"),
    "cahousing": ("Housing estimates", "Type of unit"),
    "cavacancy": (),
    "cawages": ("Wages", "Job permanency", "Union coverage", "Gender", "Age group"),
}
TAIL = "UOM UOM_ID SCALAR_FACTOR SCALAR_ID VECTOR COORDINATE VALUE STATUS SYMBOL TERMINATED DECIMALS".split()
UNITS = {
    "cahousing": ("Units", "300", "units", "0", "0"),
    "carents": ("Dollars", "81", "units", "0", "0"),
    "cavacancy": ("Rate", "257", "units", "0", "1"),
    "cawages": ("Current dollars", "75", "units", "0", "2"),
}
FLAGS = {"..": "unavailable", "F": "too unreliable to publish", "x": "suppressed"}
RELEASE = {"": "", "r": "revised", "p": "preliminary"}


class Cell(NamedTuple):
    vector: str
    value: Decimal | None
    flag: str = ""


def metadata(lines, meta):
    """Member IDs have meaning only within their own dimension in this table."""
    title, product, _, url, _, state, frequency, start, end, dimensions, *_ = lines[1]
    if (product != meta["product"] or title != meta["table_title"] or url != meta["url"]
            or not state.startswith("CURRENT -") or frequency != "Annual"
            or not re.fullmatch(r"\d{4}-01-01", start) or not re.fullmatch(r"\d{4}-01-01", end)
            or not int(start[:4]) <= int(end[:4]) <= date.today().year):
        raise ValueError("Unexpected Statistics Canada table, release or coverage")
    expected = ("Geography", *DIMENSIONS[meta["id"]])
    definitions = lines[4:4 + len(expected)]
    if int(dimensions) != len(expected) or [r[:2] for r in definitions] != [
            [str(i), name] for i, name in enumerate(expected, 1)]:
        raise ValueError("Check Statistics Canada dimension definitions")
    members = [{} for _ in expected]
    header = next(i for i, r in enumerate(lines) if r[:2] == ["Dimension ID", "Member Name"])
    for fields in lines[header + 1:]:
        if not fields:
            break
        dimension, label, _, code, _, terminated, *_ = fields
        if (not dimension.isdigit() or not 1 <= int(dimension) <= len(expected)
                or not code.isdigit() or not label or terminated not in ("", "t")):
            raise ValueError("Invalid Statistics Canada member")
        dimension = members[int(dimension) - 1]
        if code in dimension:
            raise ValueError("Duplicate member ID in Statistics Canada dimension")
        dimension[code] = (label, terminated)
    return range(int(start[:4]), int(end[:4]) + 1), members


def observation(product, key, fields):
    unit, code, scale, factor, vector, _, value, status, symbol, _, decimals = fields
    expected = UNITS[product]
    if product == "cawages" and key[1] == "1":
        expected = ("Persons in thousands", "428", "thousands", "3", "1")
    if (unit, code, scale, factor, decimals) != expected:
        raise ValueError(f"Check units or precision for {vector}")
    if symbol not in RELEASE or status and status not in FLAGS:
        raise ValueError(f"Unknown status for {vector}")
    if not value and status in FLAGS:
        return Cell(vector, None, FLAGS[status])
    if status or not re.fullmatch(r"\d+" + (rf"\.\d{{{decimals}}}" if decimals != "0" else ""), value):
        raise ValueError(f"Unexpected amount or unmarked blank for {vector}")
    return Cell(vector, Decimal(value), RELEASE[symbol])


def unpack(meta, payload):
    """Reconcile vector, coordinate, dimension labels and year independently of CSV order."""
    product, key = meta["product"], meta["id"]
    data, notes = product + ".csv", product + "_MetaData.csv"
    history = defaultdict(dict)
    identity, by_vector, geo_ids = {}, {}, {}
    with ZipFile(BytesIO(payload)) as z:
        if sorted(z.namelist()) != [data, notes] or sum(i.file_size for i in z.infolist()) > 95_000_000:
            raise ValueError("Expected one Statistics Canada table and its metadata")
        with TextIOWrapper(z.open(notes), encoding="utf-8-sig", newline="") as f:
            # Some footnotes embed raw HTML quotes. Only the three structured
            # sections before the symbol legend are needed for identities.
            sections = []
            for fields in csv.reader(f, strict=True):
                if fields == ["Symbol Legend"]:
                    break
                sections.append(fields)
            else:
                raise ValueError("Incomplete Statistics Canada metadata")
            years, members = metadata(sections, meta)
        with TextIOWrapper(z.open(data), encoding="utf-8-sig", newline="") as f:
            sheet = csv.reader(f, strict=True)
            header = ["REF_DATE", "GEO", "DGUID", *DIMENSIONS[key], *TAIL]
            if next(sheet) != header:
                raise ValueError("Check Statistics Canada CSV columns")
            for fields in sheet:
                if len(fields) != len(header) or not re.fullmatch(r"\d{4}", fields[0]):
                    raise ValueError(f"Invalid Statistics Canada CSV record at line {sheet.line_num}")
                year, geo, dguid, *labels = fields[:-len(TAIL)]
                year = int(year)
                vector, coordinate = fields[-7:-5]
                parts = tuple(coordinate.split("."))
                if (year not in years or len(parts) != len(members) or not re.fullmatch(r"v\d+", vector)
                        or parts in history[year]):
                    raise ValueError(f"Invalid or repeated observation {year} {coordinate}")
                # A place name or even a DGUID can cover more than one historical series.
                definition = (vector, dguid, geo, *labels, fields[-2])
                if parts not in identity:
                    if vector in by_vector or geo_ids.setdefault(parts[0], dguid) != dguid:
                        raise ValueError(f"Reused vector or inconsistent DGUID at {coordinate}")
                    decoded = [m.get(c) for m, c in zip(members, parts, strict=True)]
                    if (None in decoded or [v[0] for v in decoded] != [geo, *labels]
                            or fields[-2] != decoded[0][1]):
                        raise ValueError(f"Coordinate disagrees with metadata at {coordinate}")
                    by_vector[vector] = parts
                    identity[parts] = definition
                elif identity[parts] != definition:
                    raise ValueError(f"Changed series identity at {coordinate}")
                history[year][parts] = observation(key, parts, fields[-len(TAIL):])
    if set(years) != history.keys():
        raise ValueError("Missing year from Statistics Canada coverage")
    return history, members, identity


def inventory(history, identity, through):
    """Hash reviewed identities and their observation years, never mutable amounts."""
    periods = sorted(y for y in history if y <= through)
    keys = sorted(set().union(*(history[y].keys() for y in periods)))
    signature = [[k, identity[k]] for k in keys]
    presence = [[year, sorted(history[year])] for year in periods]
    return dict(through=through, rows=sum(len(history[y]) for y in periods),
                sha256=sha(dump([signature, presence])))


def verify_history(history, identity, reviewed):
    through = reviewed["through"]
    if through not in history or inventory(history, identity, through) != reviewed:
        raise ValueError("Historical coordinate, vector or year coverage changed. Review the source.")
    for year in sorted(y for y in history if y > through):
        if history[year - 1].keys() - history[year].keys():
            raise ValueError(f"Series dropped from the {year} release. Review new coverage.")


def area(members, geo):
    name, retired = members[0][geo]
    return name + (" · former series " + geo if retired else "")


def detail(label, *cells):
    return label + " · " + " / ".join(
        c.vector + (" (" + c.flag + ")" if c.flag else "") for c in cells)


def rents(year, current, members, previous):
    """Compare only apartments in buildings with six or more units."""
    places = {g for g, structure, _ in current if structure == "4"}
    for geo in sorted(places):
        if any((geo, "4", unit) not in current for unit in "1234"):
            raise ValueError(f"Incomplete apartment categories for {geo} in {year}")
        one, two = (current[geo, "4", u] for u in ("2", "3"))
        # A literal zero rent cannot support a useful difference. Preserve the
        # reason as distinct from a genuine zero difference or a suppressed price.
        gap = int(two.value - one.value) if one.value and two.value else None
        note = "Two bedrooms minus one"
        if 0 in (one.value, two.value):
            note = "Zero-dollar source rent excluded"
        yield row("r" + geo, area(members, geo), gap, detail(note, two, one))


def vacancies(year, current, members, previous):
    for (geo,), latest in sorted(current.items()):
        prior = previous.get((geo,))
        movement = None
        if prior is None:
            note = "No prior year for this series · " + latest.vector
        else:
            if prior.vector != latest.vector:
                raise ValueError("Incompatible vacancy series")
            if prior.value is not None and latest.value is not None:
                movement = float(latest.value - prior.value)
            note = f"{year} minus {year-1} · " + latest.vector
            for y, cell in ((year, latest), (year - 1, prior)):
                if cell.flag:
                    note += f" · {y} {cell.flag}"
        yield row("v" + geo, area(members, geo), movement, note)


TYPES = {"2": "Single-detached", "3": "Semi-detached", "5": "Row", "6": "Apartment and other unit types"}


def housing(year, current, members, previous):
    """Only starts have continuous, reconcilable coverage throughout this table."""
    starts = defaultdict(dict)
    for (geo, stage, unit), item in current.items():
        if stage == "1":
            starts[geo][unit] = item
    if starts.keys() != members[0].keys():
        raise ValueError("Missing geography in housing starts")
    for codes in starts.values():
        if codes.keys() != set("123456") or any(c.value is None for c in codes.values()):
            raise ValueError("Housing starts need all six categories")
        values = {k: c.value for k, c in codes.items()}
        if (not values["1"] or values["1"] != values["2"] + values["4"]
                or values["4"] != values["3"] + values["5"] + values["6"]):
            raise ValueError(f"Components do not reconcile to housing starts in {year}")
    for code, total in starts["1"].items():
        if sum(s[code].value for k, s in starts.items() if k != "1") != total.value:
            raise ValueError(f"Provincial housing starts do not reconcile in {year}")
    for geo, units in sorted(starts.items()):
        for code, name in TYPES.items():
            part, total = units[code], units["1"]
            share = (part.value * 100 / total.value).quantize(Decimal(".01"), rounding=ROUND_HALF_UP)
            yield row(f"h{geo}-{code}", area(members, geo) + " · " + name, float(share),
                      detail("Share of all starts", part, total))


GROUPS = {("1", "1"): "all employees", ("2", "1"): "permanent", ("3", "1"): "temporary",
          ("1", "2"): "union coverage", ("1", "3"): "no union coverage"}


def wages(year, current, members, previous):
    for (geo, measure, job, union, gender, age), wage in sorted(current.items()):
        group = GROUPS.get((job, union))
        if measure not in ("2", "4") or gender != "1" or not group:
            continue
        statistic = "Average" if measure == "2" else "Median"
        label = f"{area(members, geo)} · {statistic} · {members[5][age][0]} · {group}"
        yield row(wage.vector, label, None if wage.value is None else float(wage.value),
                  detail("Hourly pay before deductions", wage))


READERS = {"cahousing": housing, "carents": rents, "cavacancy": vacancies, "cawages": wages}


def records(meta, fetch):
    history, members, identity = unpack(meta, fetch(meta["id"], meta["feed"]))
    verify_history(history, identity, meta["inventory"])
    reader = READERS[meta["id"]]
    for year, cells in sorted(history.items()):
        if reader is vacancies and year == min(history):
            continue
        rows = list(reader(year, cells, members, history.get(year - 1, {})))
        if not any(r["value"] is not None for r in rows):
            raise ValueError(f"No usable readings for {year}")
        for r in rows:
            yield str(year), r
