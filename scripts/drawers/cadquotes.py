"""Distinct Canadian dollar reference series. Never splice opposite quotation directions."""
import calendar
import csv
from datetime import date, datetime
import io
import re
from xml.etree import ElementTree

from drawers import get, now, row


def rate(value):
    if not re.fullmatch(r"\d+,\d{1,6}", value or ""):
        raise ValueError("Invalid quote")
    v = float(value.replace(",", "."))
    if v <= 0:
        raise ValueError("Nonpositive quote")
    return v


def euro(raw, before):
    records = csv.reader(io.StringIO(raw.decode("utf-8-sig")), delimiter=";")
    prefix = "BBEX3.M.CAD.EUR.BB.AC."
    if next(records) != ["", prefix+"A01", prefix+"A01_FLAGS", prefix+"A02", prefix+"A02_FLAGS"]:
        raise ValueError("Unexpected BBEX3 identity or order")
    groups = {}
    units = False
    for r in records:
        if r[0] == "Einheit":
            units = r[1::2] == ["CAD", "CAD"]
        if not re.fullmatch(r"\d{4}-\d{2}", r[0]):
            continue
        m, closing, f1, average, f2 = r
        if m >= before:
            continue
        if not units or f1 or f2 or m in groups:
            raise ValueError("Check BBEX3 units, flags and dates")
        groups[m] = {"end": (rate(closing), prefix+"A01"), "average": (rate(average), prefix+"A02")}
    return groups


def ruble(raw, before):
    source = ElementTree.fromstring(raw)
    if source.tag != "ValCurs" or source.get("ID") != "R01350":
        raise ValueError("Expected Bank of Russia Canadian dollar series")
    daily = {}
    for record in source:
        stamp = datetime.strptime(record.attrib["Date"], "%d.%m.%Y").date().isoformat()
        m = stamp[:7]
        if m >= before:
            continue
        block = daily.setdefault(m, {})
        if (record.get("Id") != "R01350" or record.findtext("Nominal") != "1" or stamp in block):
            raise ValueError("Check CAD identity, unit and date")
        block[stamp] = rate(record.findtext("Value"))
    groups = {}
    for m, values in daily.items():
        if len(values) < 14:
            raise ValueError("Too few effective dates in " + m)
        ordered = sorted(values)
        days = {"low": min(ordered, key=values.get), "high": max(ordered, key=values.get), "last": ordered[-1]}
        groups[m] = {key: (values[d], d) for key, d in days.items()}
    return groups


def collect_source(meta, seed, index, errors):
    eur = meta["id"] == "eurocad"
    before = now()[:7]
    start = "1999-01" if eur else "2000-01"
    url = meta["feed"]
    if not eur:
        url = url.split("&date_req2=")[0] + "&date_req2=" + datetime.fromisoformat(before+"-01").strftime("%d/%m/%Y") + "&VAL_NM_RQ=R01350"
    b = (seed / meta["id"]).read_bytes() if seed else get(url)
    groups = (euro if eur else ruble)(b, before)
    stamp = now()
    expected = (int(before[:4])-int(start[:4])) * 12 + int(before[-2:])-1
    if len(groups) != expected or min(groups) != start:
        raise ValueError("Incomplete currency history")
    for m, data in sorted(groups.items()):
        date.fromisoformat(m + "-01")
        rows = []
        for k, (value, detail) in data.items():
            link = url if eur else url.split("?")[0] + "?date_req1=01/" + m[5:] + "/" + m[:4] + "&date_req2=" + datetime.fromisoformat(m+"-01").replace(day=calendar.monthrange(int(m[:4]), int(m[5:]))[1]).strftime("%d/%m/%Y") + "&VAL_NM_RQ=R01350"
            rows.append(row(k, meta["labels"][k], value, detail + " · " + meta["unit"], source=link))
        yield m, meta["url"], rows, stamp
