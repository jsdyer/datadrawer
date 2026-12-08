"""Readers for official agriculture, vital statistics, transport and power files."""

import csv
import io
import re
import zipfile
from decimal import Decimal
from drawers import row


def table(data):
    return csv.DictReader(io.StringIO(data.decode("utf-8-sig")))


def number(s):
    return float(s) if s.strip() else None


def agriculture(data, maple):
    filename = "32100354.csv" if maple else "32100353.csv"
    measures = {
        "Maple products expressed as syrup, total": (
            "All maple products in syrup equivalent",
            "gallons equivalent",
        ),
        "Gross value of maple products": ("All maple products by value", "CAD"),
        "Production of natural honey, total": ("Honey production", "lb"),
        "Value of natural honey, total": ("Honey value", "CAD"),
        "Value of natural honey and wax": ("Honey and wax value", "CAD"),
        "Average yield per colony": ("Honey yield per colony", "lb per colony"),
        "Beekeepers": ("Beekeepers", "beekeepers"),
        "Colonies": ("Bee colonies", "colonies"),
    }
    for product in ("syrup", "taffy", "sugar", "butter"):
        measures["Production of maple " + product] = (
            "Maple " + product + " production",
            "gallons" if product == "syrup" else "lb",
        )
        measures["Value of maple " + product] = ("Maple " + product + " value", "CAD")
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        for x in table(archive.read(filename)):
            original = x["Maple products" if maple else "Estimates"].split(" [")[0]
            label, unit = measures[original]
            expected = {
                "CAD": "Dollars",
                "lb": "Pounds",
                "lb per colony": "Pounds",
                "gallons": "Gallons",
                "gallons equivalent": "Gallons",
            }.get(unit, "Number")
            if x["UOM"] != expected:
                raise ValueError("Unexpected agricultural unit")
            multiplier = {"thousands": 1000, "units": 1}[x["SCALAR_FACTOR"]]
            flag = x["STATUS"]
            note = {
                "x": "Suppressed",
                "F": "Too unreliable for publication",
                "..": "Unavailable",
                "E": "Use with caution",
            }.get(flag, flag)
            v = (
                float(Decimal(x["VALUE"]) * multiplier)
                if x["VALUE"] and flag not in ("x", "F", "..")
                else None
            )
            yield x["REF_DATE"], row(
                x["VECTOR"],
                x["GEO"] + " · " + label,
                v,
                x["VECTOR"] + (" · " + note if note else ""),
                unit=unit,
            )


def vital(data, marriages):
    for x in table(data):
        county = x["COUNTY" if marriages else "COUNTIES"].strip()
        place = "Nova Scotia" if county == "TOTAL" else county.title() + " County"
        values = (
            [
                ("MARRIAGES", "marriages", "marriages"),
                ("MARRIAGE RATE", "marriage rate", "per 1,000 residents"),
            ]
            if marriages
            else [
                ("LIVE BIRTHS", "live births", "people"),
                ("DEATHS", "deaths", "people"),
                ("EXCESS OF BIRTHS OVER DEATHS", "natural increase", "people"),
                ("BIRTH RATE", "birth rate", "per 1,000 residents"),
                ("DEATH RATE", "death rate", "per 1,000 residents"),
                (
                    "NATURAL INCREASE RATE",
                    "natural increase rate",
                    "per 1,000 residents",
                ),
            ]
        )
        conflict = False
        if not marriages:
            a, b, c = [number(x[f]) for f, _, _ in values[:3]]
            conflict = None not in (a, b, c) and a - b != c
        for field, label, unit in values:
            v = number(x[field])
            note = place
            if marriages and x["YEAR"] == "2023":
                note += " · Registration backlog may depress the reported count."
            if conflict:
                note += f" · Source reports {a:g} births, {b:g} deaths and {c:g} natural increase. These disagree. The increase is omitted."
                if field == "EXCESS OF BIRTHS OVER DEATHS":
                    v = None
                # Withhold a conflicting birth count if it also substantially disagrees
                # with the published rate, allowing for rounding. Never invent a correction.
                pop = number(x["POPULATION"])
                rate = number(x["BIRTH RATE"])
                if (
                    field == "LIVE BIRTHS"
                    and pop
                    and rate is not None
                    and abs(a * 1000 / pop - rate) > 1
                ):
                    v = None
                    note += " Birth count also disagrees with the rate and is omitted."
            yield x["YEAR"], row(
                county + "-" + label, place + " · " + label, v, note, unit=unit
            )


def calgary(data, stations):
    for x in table(data):
        if stations:
            yield x["Year"], row(
                x["Station"],
                x["Station"],
                number(x["Boardings"]),
                "CTrain station boardings",
            )
            continue
        for field, raw in x.items():
            if field in ("Year", "Month", "Date") or not raw.strip():
                continue
            if "Ridership" not in field and "Boarding Passengers" not in field:
                raise ValueError("Check new transit field")
            unit = "boardings" if "Boarding Passengers" in field else "trips"
            yield x["Date"].replace("/", "-"), row(
                field, field, number(raw), "Calgary Transit · " + field, unit=unit
            )


def roads(data, local):
    cols = {
        "all_motor_vehicles": "All motor vehicles",
        "cars_and_taxis": "Cars and taxis",
    }
    if not local:
        cols.update(
            pedal_cycles="Pedal cycles",
            two_wheeled_motor_vehicles="Motorcycles",
            buses_and_coaches="Buses and coaches",
            LGVs="Light goods vehicles",
            all_HGVs="Heavy goods vehicles",
        )
    prefix = "local_authority" if local else "region"
    for x in table(data):
        for key, label in cols.items():
            place = x[prefix + "_name"]
            code = x[prefix + "_id"]
            yield x["year"], row(
                code + "-" + key,
                place + " · " + label,
                number(x[key]),
                "Estimated distance travelled · " + place,
            )


def power(data):
    for x in table(data):
        if not re.fullmatch(r"\d{4}13", x["YYYYMM"]):
            continue
        if x["Unit"] != "Million Kilowatthours":
            raise ValueError("EIA generation unit changed")
        name = (
            x["Description"]
            .split(", All Sectors")[0]
            .removeprefix("Electricity Net Generation From ")
        )
        if x["MSN"] == "ELETPUS":
            name = "All sources"
        v = None if x["Value"] == "Not Available" else number(x["Value"])
        yield x["YYYYMM"][:4], row(
            x["MSN"], name, v, "EIA · " + x["MSN"] + " · all sectors"
        )


def read_series(k, data):
    if k in ("maple", "honey"):
        return agriculture(data, k == "maple")
    if k in ("ns", "nsbirth"):
        return vital(data, k == "ns")
    if k in ("cal", "cstation"):
        return calgary(data, k == "cstation")
    if k in ("gb", "gblocal"):
        return roads(data, k == "gblocal")
    if k == "eia":
        return power(data)
    raise ValueError("Unknown public series")
