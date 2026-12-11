"""Series published by banking, environmental and geological authorities."""
import csv
import io
import json
import re
from collections import defaultdict
from datetime import timedelta
from email.utils import parsedate_to_datetime
from math import isfinite
from urllib.parse import urlsplit
from xml.etree import ElementTree

from bs4 import BeautifulSoup
from openpyxl import load_workbook

from drawers import row


def csv_rows(data):
    return csv.DictReader(io.StringIO(data.decode("utf-8-sig")))


def observation(meta, key, value, detail, source=None):
    return row(key, meta["labels"][key], value, detail, unit=meta.get("units", {}).get(key, meta["unit"]),
               source=source or meta["feed"])


def bank_balance(meta, get):
    data = json.loads(get("fdic-balance", meta["feed"]))
    records = data["data"]
    if len(records) != data["meta"]["total"]:
        raise ValueError("Incomplete FDIC national summaries")
    years = set()
    for item in records:
        bank = item["data"]
        year = int(bank["YEAR"])
        if bank["ID"] == f"SI_{year}_USA":
            continue
        if bank["ID"] != f"CB_{year}_USA" or bank["STALP"] != "USA" or year in years:
            raise ValueError("Unexpected FDIC institution class, geography or duplicate year")
        years.add(year)
        for col in ("ASSET", "DEP", "LNLSNET"):
            if not isinstance(bank[col], int) or bank[col] <= 0:
                raise ValueError("Missing or invalid " + col)
        if max(bank["DEP"], bank["LNLSNET"]) > bank["ASSET"]:
            raise ValueError("FDIC balance sheet fields exceed total assets")
        for key, field in meta["fields"].items():
            if key == "ratio":
                value = round(100 * bank["LNLSNET"] / bank["DEP"], 2)
            else:
                value = bank[field] / 1_000_000
            yield str(year), observation(meta, key, value, bank["ID"] + " · " + field)
    if not years or years != set(range(1934, max(years) + 1)):
        raise ValueError("Missing national commercial-bank year")


def inflation(meta, get):
    records = csv_rows(get("ecb-hicp", meta["feed"]))
    output = {}
    for rec in records:
        item = rec["ICP_ITEM"]
        if item not in meta["series"] or rec["KEY"] != f"HICP.M.U2.N.{item}.4D0.ANR":
            raise ValueError("Unexpected ECB HICP series")
        if rec["OBS_VALUE"] == "":
            continue
        if rec["UNIT"] != "PCCH" or rec["UNIT_MULT"] not in ("", "0"):
            raise ValueError("ECB annual change unit changed")
        period, key = rec["TIME_PERIOD"], meta["series"][item]
        value = float(rec["OBS_VALUE"])
        if not re.fullmatch(r"\d{4}-(?:0[1-9]|1[0-2])", period) or not isfinite(value) or (period, key) in output:
            raise ValueError("Invalid or duplicate ECB observation")
        status = rec["OBS_STATUS"]
        flag = {"A": "normal value", "E": "estimate", "P": "provisional"}.get(status, status)
        reading = observation(meta, key, value, rec["KEY"] + " · " + flag)
        if status != "A" and flag:
            reading["observation_flag"] = flag
        output[period, key] = reading
    if {key for _, key in output} != set(meta["series"].values()):
        raise ValueError("Missing ECB component")
    for (period, _), value in sorted(output.items()):
        yield period, value


def industrial_air(meta, get):
    rows = csv_rows(get("eea-industry", meta["feed"]))
    if not {"Year", *meta["fields"].values()} <= set(rows.fieldnames or []):
        raise ValueError("EEA indicator columns changed")
    years = set()
    for rec in rows:
        year = int(rec["Year"])
        if year in years:
            raise ValueError("Repeated EEA indicator year")
        years.add(year)
        for key, field in meta["fields"].items():
            value = float(rec[field])
            if not isfinite(value) or value < 0 or (year == 2010 and value != 100):
                raise ValueError("EEA indicator value or index base changed")
            yield str(year), observation(meta, key, value, "Figure 1 · " + field + " · 2010 = 100")
    if not years or years != set(range(2010, max(years) + 1)):
        raise ValueError("Missing EEA indicator year")


def recent_quakes(meta, get):
    channel = ElementTree.fromstring(get("bgs-recent", meta["feed"])).find("channel")
    if channel is None or channel.findtext("title") != meta["channel"]:
        raise ValueError("Unexpected British Geological Survey feed")
    identifiers = set()
    events = defaultdict(list)
    for item in channel.findall("item"):
        url = urlsplit(item.findtext("link", ""))
        if url.hostname not in {"quakes.bgs.ac.uk", "earthquakes.bgs.ac.uk", "www.earthquakes.bgs.ac.uk"} or item.findtext("category") != "EQUK":
            raise ValueError("Unexpected BGS event scope or link")
        timestamp = parsedate_to_datetime(item.findtext("pubDate")).date()
        mag = re.search(r"\bMagnitude:\s*([-+]?\d+(?:\.\d+)?)\s*$", item.findtext("description", ""))
        match = re.fullmatch(r"/earthquakes/recent_events/([0-9]{14}[a-z]?)\.html", url.path)
        if not mag or not match or match[1] in identifiers:
            raise ValueError("Missing magnitude, unrecognised event ID or duplicate BGS event")
        identifiers.add(match[1])
        events[timestamp].append((match[1], float(mag[1])))
    if not events:
        raise ValueError("Empty BGS feed")
    # A feed may truncate its first day. Its newest day can still receive events.
    day = min(events) + timedelta(days=1)
    last_event = max(events)
    while day < last_event:
        listed = sorted(events.get(day, []))
        for key, subset in (("events", listed), ("m2", [e for e in listed if e[1] >= 2])):
            detail = "Recent UK GeoRSS · event date in UTC · " + meta["labels"][key]
            if subset:
                detail += " · " + ", ".join(f"{event} (M{mag:g})" for event, mag in subset)
            yield day.isoformat(), observation(meta, key, len(subset), detail)
        day += timedelta(days=1)


def cn_codes(data):
    workbook = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    try:
        rows = iter(workbook.worksheets[0].values)
        headers = next(rows)
        columns = [i for i, name in enumerate(headers) if name in {"CODE", "OFFICIAL CODE", "CN", "CN_CODE"}]
        if len(columns) != 1:
            raise ValueError("Missing or ambiguous official commodity-code column")
        codes = set()
        for rec in rows:
            raw = rec[columns[0]]
            # The official text column preserves leading zeroes and distinguishes
            # eight-digit codes from the padded sorting keys and shorter headings.
            if raw is None:
                continue
            if not isinstance(raw, str):
                raise ValueError("Commodity code lost its text formatting")
            code = "".join(raw.split())
            if re.fullmatch(r"[0-9]{8}", code):
                if code in codes:
                    raise ValueError("Duplicate eight-digit commodity code")
                codes.add(code)
        return codes
    finally:
        workbook.close()


def customs_nomenclature(meta, get):
    for year, url in sorted(meta["editions"].items()):
        codes = cn_codes(get("cn-" + year, url))
        if len(codes) < 8000 or not any(code.startswith("01") for code in codes):
            raise ValueError("Incomplete Combined Nomenclature structure for " + year)
        for key, prefix in meta["prefixes"].items():
            value = sum(code.startswith(prefix) for code in codes)
            if not value:
                raise ValueError("Missing commodity chapter " + prefix)
            yield year, observation(meta, key, value, year + " CN structure · " + (f"Chapter {prefix}" if prefix else "all chapters"), url)


def request_milestones(meta, get):
    articles = json.loads(get("wd-articles", meta["feed"]))
    seen = set()
    for article in articles:
        slug = article["slug"]
        milestone = meta["milestones"].get(slug)
        day = article["date"][:10]
        url = article["link"]
        if not milestone or slug in seen or url != f"https://www.mysociety.org/{day.replace('-', '/')}/{slug}/":
            raise ValueError("Unexpected milestone article or publication date")
        body = BeautifulSoup(article["content"]["rendered"], "html.parser").get_text(" ", strip=True).casefold()
        if milestone["match"].casefold() not in body:
            raise ValueError("Milestone no longer confirmed by article " + slug)
        yield day[:7], observation(meta, "requests", milestone["count"], "Milestone announced " + day, url)
        seen.add(slug)
    if seen != set(meta["milestones"]):
        raise ValueError("Missing WhatDoTheyKnow milestone article")


def records(meta, get):
    readers = {
        "fdicbalance": bank_balance, "eurohicp": inflation, "eeaindustry": industrial_air,
        "bgsquakes": recent_quakes, "eucncodes": customs_nomenclature, "wdtkmilestones": request_milestones,
    }
    yield from readers[meta["id"]](meta, get)
