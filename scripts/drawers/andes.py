"""Canadian and Peruvian policy interest rates on shared observation dates."""

import json
import re
from datetime import date

from drawers import get, now, row


# BCRP's English response uses Set for September. The Spanish abbreviations
# can also occur, including in a reply to a request for English labels.
MONTHS = {m: i for i, m in enumerate("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(), 1)}
MONTHS.update(Ene=1, Abr=4, Ago=8, Set=9, Dic=12)


def daily(records):
    values = {}
    for day, value in records:
        if day in values:
            raise ValueError("Duplicate daily policy rate")
        values[day] = value
    return values


def peru(doc):
    series, = doc["config"]["series"]
    if "Tasa de Referencia de la Política Monetaria" not in series["name"]:
        raise ValueError("BCRP did not return the monetary policy reference rate")
    for item in doc["periods"]:
        # The daily API reports the year with two digits. This series
        # begins in September 2003.
        day, month, year = item["name"].split(".")
        if month not in MONTHS or not re.fullmatch(r"[0-9]{2}", year):
            raise ValueError("Unrecognized BCRP date")
        value, = item["values"]
        yield date(2000 + int(year), MONTHS[month], int(day)), value


def canada(doc):
    meta = doc["seriesDetail"]["V39079"]
    if "Target for the overnight rate" not in meta["label"] or meta["metadata"]["unit"] != "Percent":
        raise ValueError("Unexpected Bank of Canada series or units")
    for item in doc["observations"]:
        yield date.fromisoformat(item["d"]), item["V39079"]["v"]


def rate(value):
    # Reject malformed numbers rather than stripping punctuation or
    # accepting the first token of a corrupt multi-field observation.
    if not re.fullmatch(r"-?[0-9]+(?:\.[0-9]+)?", str(value)):
        raise ValueError("Invalid daily policy rate")
    return float(value)


def shared_months(ca, pe, today):
    if not ca or not pe:
        raise ValueError("Missing policy rate history")
    # Wait for both calendars to advance past a month before closing it.
    # Never carry forward a value across an unmatched holiday.
    before = min(max(ca), max(pe), today).replace(day=1)
    last = {}
    for day in sorted(ca.keys() & pe.keys()):
        if day >= before or any(v in (None, "", "n.d.") for v in (ca[day], pe[day])):
            continue
        last[day.isoformat()[:7]] = day
    for month, day in last.items():
        # Only parse the day being published. BCRP occasionally returns
        # malformed text for older, unused daily observations.
        yield month, day.isoformat(), rate(ca[day]), rate(pe[day])


def collect_source(meta, seed, index, errors):
    sources = {s["service"]: s for s in meta["sources"]}
    ca, pe = sources["Bank of Canada Valet"], sources["BCRPData"]
    captured = now()
    today = date.fromisoformat(captured[:10])
    start = ca["url"].split("?start_date=")[1]
    peru_url = f'{pe["url"]}/{start}/{today.isoformat()}/ing'
    peru_doc = json.loads((seed / "PD12301MD.json").read_bytes() if seed else get(peru_url))
    canada_doc = json.loads((seed / "V39079.json").read_bytes() if seed else get(ca["url"]))
    dates = shared_months(daily(canada(canada_doc)), daily(peru(peru_doc)), today)
    for month, stamp, target, reference in dates:
        ca_url = ca["url"].split("?")[0] + f"?start_date={stamp}&end_date={stamp}"
        pe_url = f'{pe["source"]}/{stamp}/{stamp}'
        yield month, pe_url, [
            row("CAN", "Canada", target, f"{stamp} · Bank of Canada overnight target (V39079)",
                as_of=stamp, source=ca_url),
            row("PER", "Peru", reference, f"{stamp} · BCRP monetary policy reference rate (PD12301MD)",
                as_of=stamp, source=pe_url),
        ], captured
