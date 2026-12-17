"""Coordinate-checked Statistics Canada time-use cubes, with distinct concepts."""

from collections import defaultdict
import csv
from io import BytesIO, TextIOWrapper
from math import prod
import re
from zipfile import ZipFile

from drawers import dump, get, now, row, sha

FIELDS = {
    "dayminutes": ("Activity group", "Age group", "Gender"),
    "socialtime": (
        "Age group",
        "Gender",
        "Household and sociodemographic characteristics",
        "Type of day",
        "Contact",
    ),
}
GEOS = {
    "Canada": "2021A000011124",
    "Atlantic": "2021A00011",
    "Quebec": "2021A000224",
    "Ontario": "2021A000235",
    "Prairies": "2021A00014",
    "British Columbia": "2021A000259",
}
TAIL = "Statistics UOM UOM_ID SCALAR_FACTOR SCALAR_ID VECTOR COORDINATE VALUE STATUS SYMBOL TERMINATED DECIMALS".split()
FLAGS = {
    "E": "Use with caution",
    "0s": "Rounded to zero",
    "F": "Too unreliable to publish",
    "..": "Unavailable",
    "x": "Suppressed",
    "": "",
}


def check(ok, msg):
    if not ok:
        raise ValueError("Time use · " + msg)


def definition(meta, lines):
    key = meta["id"]
    dimensions = ("Geography", *FIELDS[key], "Statistics")
    product = lines[1]
    years = meta["years"]
    check(
        product[:2] == [meta["table_title"], meta["product"]]
        and product[3] == meta["url"]
        and product[5].startswith("CURRENT -")
        and product[6:10]
        == [
            "Occasional",
            f"{years[0]}-01-01",
            f"{years[-1]}-01-01",
            str(len(dimensions)),
        ],
        "Review survey edition",
    )
    check(
        [x[1] for x in lines[4 : 4 + len(dimensions)]] == list(dimensions),
        "Dimensions changed",
    )
    start = next(
        i for i, r in enumerate(lines) if r[:2] == ["Dimension ID", "Member Name"]
    )
    members = [{} for _ in dimensions]
    for r in lines[start + 1 :]:
        if not r:
            break
        dim = members[int(r[0]) - 1]
        check(
            r[3] not in dim and r[1] not in dim.values(), "Repeated member ID or label"
        )
        dim[r[3]] = r[1]
    return members


def observation(r, hours):
    value, flag, symbol, ended, decimals = r[-5:]
    check(
        flag in FLAGS and not symbol and not ended and decimals == "1",
        "Inspect status or scale",
    )
    check(
        r[-11:-7]
        == (["Hours", "152"] if hours else ["Percent", "239"]) + ["units", "0"],
        "Unexpected measure or multiplier",
    )
    if flag in ("F", "x", "..", "0s"):
        check(not value, "Conflicting value and missing or rounding flag")
        return (0 if flag == "0s" else None), flag
    check(bool(re.fullmatch(r"[0-9]{1,3}\.\d", value)), "Invalid numeric estimate")
    amount = int(value.replace(".", ""))
    check(amount <= (240 if hours else 1000), "Value exceeds measurement range")
    return (amount * 6 if hours else amount / 10), flag


def cells(meta, members, source):
    key = meta["id"]
    years = [str(y) for y in meta["years"]]
    slots = prod(map(len, members))
    head = ["REF_DATE", "GEO", "DGUID", *FIELDS[key], *TAIL]
    check(next(source) == head, "Source columns changed")
    mapping = {}
    seen = {year: set() for year in years}
    selected = {year: defaultdict(dict) for year in years}
    for r in source:
        check(len(r) == len(head), "Malformed source row")
        year, geo, code = r[:3]
        coord, vector = r[-6], r[-7]
        check(
            year in seen and coord not in seen[year],
            "Wrong year or repeated coordinate",
        )
        seen[year].add(coord)
        if coord not in mapping:
            ids = tuple(coord.split("."))
            check(
                len(ids) == len(members) and re.fullmatch("v[0-9]+", vector),
                "Invalid vector or coordinate",
            )
            labels = tuple(dim[id_] for dim, id_ in zip(members, ids))
            mapping[coord] = (labels, vector, ids)
        labels, expected, ids = mapping[coord]
        check(
            (geo, *r[3:-11]) == labels and code == GEOS[geo] and expected == vector,
            "Changed vector, label or regional identity",
        )
        hours = (
            key == "dayminutes"
            and int(ids[-1]) <= 6
            or key == "socialtime"
            and int(ids[-1]) > 3
        )
        value, flag = observation(r, hours)
        if key == "socialtime":
            # All genders and household types. Contact category 1 is Alone.
            if (
                ids[2:4] != ("1", "1")
                or ids[5] != "1"
                or ids[-1] not in ("4", "5", "6")
            ):
                continue
        elif key == "dayminutes" and ids[-1] not in ("1", "2", "3"):
            continue
        selected[year][ids[:-1]][ids[-1]] = (value, flag, vector)
    check(
        all(len(s) == slots for s in seen.values())
        and len(mapping) == slots
        and len({x[1] for x in mapping.values()}) == slots,
        "Missing cell or repeated vector",
    )
    # Bind identifiers to labels and coordinates independently of row order and measured values.
    identity = sha(
        dump([sorted(m.items()) for m in members])
        + dump(sorted((k, v[1]) for k, v in mapping.items()))
    )
    check(identity == meta["identity"], "Review new dimensions or vectors " + identity)
    return selected


def minute_rows(key, members, data):
    for ids, measures in data.items():
        labels = [dim[i] for dim, i in zip(members, ids)]
        if key == "dayminutes":
            geo, activity, age, gender = labels
            label = " · ".join([activity, geo, age, gender])
            ident = "r%sa%sy%sg%s" % ids
            names = dict(activity=activity, gender=gender)
            stats = "123"
        else:
            geo, age, _, _, day, contact = labels
            check(contact == "Alone", "Wrong social contact category")
            label = " · ".join([geo, age, day])
            ident = f"r{ids[0]}y{ids[1]}d{ids[4]}"
            names = dict(day=day)
            stats = "456"
        value, flag, vector = measures[stats[0]]
        low, high = (measures[s][0] for s in stats[1:])
        check((value is None) == (low is None) == (high is None), "Partial interval")
        if value is not None:
            check(low <= value <= high, "Estimate outside its interval")
        detail = " · ".join(filter(None, [FLAGS[flag], "Population average", vector]))
        yield row(
            ident,
            label,
            value,
            detail,
            geo=geo,
            age=age,
            flag=flag,
            lo=low,
            hi=high,
            vector=vector,
            **names,
        )


def parse(meta, raw):
    p = meta["product"]
    with ZipFile(BytesIO(raw)) as z:
        names = [p + ".csv", p + "_MetaData.csv"]
        check(
            sorted(z.namelist()) == names
            and sum(f.file_size for f in z.infolist()) < 550_000_000,
            "Unexpected ZIP members or expansion size",
        )
        with TextIOWrapper(z.open(names[1]), encoding="utf-8-sig", newline="") as f:
            members = definition(meta, list(csv.reader(f)))
        with TextIOWrapper(z.open(names[0]), encoding="utf-8-sig", newline="") as f:
            years = cells(meta, members, csv.reader(f, strict=True))
    for year, data in years.items():
        rows = list(minute_rows(meta["id"], members, data))
        check(
            any(r["id"] == meta["default"] and r["value"] is not None for r in rows),
            "Missing featured reading",
        )
        yield year + "-01", rows


def collect_source(meta, seed, index, errors):
    file = meta["product"] + ".zip"
    raw = (seed / file).read_bytes() if seed else get(meta["feed"])
    stamp = now()
    for period, rows in parse(meta, raw):
        yield period, meta["feed"], rows, stamp, sha(raw)
