"""Keyless, aggregate public series. Validate coverage before archiving any year."""

from collections import Counter
from datetime import datetime, timezone
from urllib.parse import urlencode
import csv
import io
import json
import re

from drawers import row


def failures(meta, payload):
    data = json.loads(payload)
    info = data["meta"]
    total = info["total"]
    if (info["parameters"]["filters"] or not total or total != len(data["data"])
            or total != data["totals"]["count"]):
        raise ValueError("Incomplete FDIC failure and assistance file")
    # Only fill zeroes after checking the entire unfiltered file. Use the
    # publisher's index date so a stale response cannot invent another year.
    edition = datetime.fromisoformat(info["index"]["createTimestamp"].replace("Z", "+00:00"))
    counts, seen = Counter(), set()
    for item in data["data"]:
        r = item["data"]
        date = datetime.strptime(r["FAILDATE"], "%m/%d/%Y").date()
        if (not r["ID"] or r["ID"] in seen or date.year != int(r["FAILYR"])
                or date.year < 1934 or date > edition.date()
                or r["RESTYPE"] not in ("FAILURE", "ASSISTANCE")
                or r["PSTALP"] not in meta["states"]):
            raise ValueError("Review FDIC dates, IDs, jurisdictions or event types")
        seen.add(r["ID"])
        if r["RESTYPE"] == "FAILURE":
            counts[date.year, "US"] += 1
            counts[date.year, r["PSTALP"]] += 1
    if not counts[1934, "US"]:
        raise ValueError("Missing first year of FDIC history")
    for year in range(1934, edition.year):
        for key, name in {"US": "United States", **meta["states"]}.items():
            yield str(year), row(key, name, counts[year, key], "FDIC failure records only")


def complaints(meta, fetch, stop):
    for year in range(meta["first_year"], stop):
        url = meta["feed"] + "?" + urlencode(dict(
            size=0, no_aggs="true", date_received_min=f"{year}-01-01",
            date_received_max=f"{year}-12-31",
        ))
        data = json.loads(fetch(f"complaints-{year}", url))
        status = data["_meta"]
        shards = data["_shards"]
        count = data["hits"]["total"]
        if (data["timed_out"] is not False or shards["failed"] or
                shards["successful"] != shards["total"] or status["license"] != "CC0"
                or status["is_data_stale"] is not False or status["has_data_issue"] is not False
                or count["relation"] != "eq" or type(count["value"]) is not int
                or not 0 < count["value"] <= status["total_record_count"]
                or data["hits"]["hits"]):
            raise ValueError(f"Incomplete or unverified CFPB count for {year}")
        yield str(year), row("total", "Published US financial complaints", count["value"],
                             "Year received by CFPB", source=url)


def food(meta, payload):
    prices = csv.reader(io.StringIO(payload.decode("utf-8-sig")), delimiter="\t")
    if [v.strip() for v in next(prices)] != ["series_id", "year", "period", "value", "footnote_codes"]:
        raise ValueError("BLS columns changed")
    found = set()
    for record in prices:
        key, year, month, value, flag = map(str.strip, record)
        if key not in meta["foods"]:
            continue
        if not re.fullmatch(r"M(0[1-9]|1[0-2])", month):
            raise ValueError("Unexpected BLS period")
        if value == "-" and flag in ("", "X"):
            continue
        if flag or not float(value) > 0:
            raise ValueError("Review BLS price or footnote for " + key)
        found.add(key)
        yield year + "-" + month[1:], row(
            key, meta["foods"][key], float(value), "US city average · " + key,
            source="https://data.bls.gov/timeseries/" + key,
        )
    if found != set(meta["foods"]):
        raise ValueError("Missing BLS food series")


def renewables(meta, payload):
    # JSON-stat flattens cells in dimension order, with time changing fastest.
    data = json.loads(payload)
    dims = ["freq", "nrg_bal", "unit", "geo", "time"]
    if data["source"] != "ESTAT" or data["id"] != dims:
        raise ValueError("Eurostat dimensions changed")
    cat = {k: data["dimension"][k]["category"] for k in dims}
    for k, size in zip(dims, data["size"], strict=True):
        if sorted(cat[k]["index"].values()) != list(range(size)):
            raise ValueError("Invalid Eurostat dimension index")
    for k, code in zip(dims, ("A", "REN_ELC", "PC")):
        if cat[k]["index"] != {code: 0}:
            raise ValueError("Expected annual renewable electricity percentages")
    places, years = cat["geo"], cat["time"]["index"]
    for geo in meta["areas"]:
        offset = places["index"][geo] * len(years)
        found = False
        for year, i in years.items():
            cell = str(offset + i)
            value = data["value"].get(cell)
            if value is None:
                continue
            flag = data.get("status", {}).get(cell, "")
            # Generation can exceed consumption. Do not clamp to 100%.
            if type(value) not in (int, float) or flag not in ("", "p"):
                raise ValueError(f"Review Eurostat value or flag for {geo} {year}")
            found = True
            label = "EU (27 countries)" if geo == "EU27_2020" else places["label"][geo]
            yield year, row(geo, label, value, "Provisional" if flag else "")
        if not found:
            raise ValueError("Missing Eurostat area " + geo)


def records(meta, fetch):
    key = meta["id"]
    if key == "uscomplaints":
        yield from complaints(meta, fetch, datetime.now(timezone.utc).year)
    else:
        parse = {"usfailures": failures, "usfood": food, "euenergy": renewables}[key]
        yield from parse(meta, fetch(key, meta["feed"]))
