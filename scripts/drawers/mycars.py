"""Reconcile JPJ monthly car registrations with the published all-fuel total."""

from datetime import date
import json
from urllib.parse import parse_qs, urlsplit

from drawers import get, now, row


def read_months(payload, meta, today):
    records = json.loads(payload)
    limit = int(parse_qs(urlsplit(meta["feed"]).query)["limit"][0])
    if not isinstance(records, list) or not records or len(records) >= limit:
        raise ValueError("Missing or possibly truncated JPJ response")
    months = {}
    for item in records:
        if item["type"] != "car":
            raise ValueError("Unexpected JPJ vehicle type")
        day = date.fromisoformat(item["date"])
        if item["date"] != day.isoformat() or day.day != 1:
            raise ValueError("Expected the first day of a JPJ month")
        month = item["date"][:7]
        if month >= today.isoformat()[:7]:
            continue  # never chart a month still in progress
        counts = months.setdefault(month, {})
        fuel, count = item["fuel"], item["registrations"]
        if fuel != "all_fuels" and fuel not in meta["labels"]:
            raise ValueError("Unexpected JPJ fuel code")
        if fuel in counts or type(count) is not int or count < 0:
            raise ValueError("Duplicate or invalid JPJ count")
        counts[fuel] = count

    result = {}
    for offset, (month, counts) in enumerate(sorted(months.items())):
        if month != f"{2000 + offset // 12}-{offset % 12 + 1:02d}":
            raise ValueError("Missing month in JPJ car history")
        total = counts.pop("all_fuels", 0)
        if not total or sum(counts.values()) != total:
            raise ValueError(f"Unreconciled JPJ car registrations in {month}")
        rows = []
        for code, label in meta["labels"].items():
            # JPJ omits some zero cells. The equality above rules out
            # missing registrations in the disjoint fuel categories.
            count = counts.get(code, 0)
            rows.append(row(code, label, round(count * 100 / total, 6),
                            f"{count:,} of {total:,} car registrations in Malaysia",
                            count=count, total=total, source=meta["url"]))
        result[month] = rows
    return result


def collect_source(meta, seed, index, errors):
    payload = ((seed / "registrations_type_fuel.json").read_bytes()
               if seed else get(meta["feed"]))
    captured = now()
    months = read_months(payload, meta, date.fromisoformat(captured[:10]))
    for month, rows in months.items():
        yield month, meta["url"], rows, captured
