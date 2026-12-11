"""Keyless, aggregate public series. Validate coverage before archiving any year."""

from collections import Counter, defaultdict
from decimal import Decimal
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


def response_counts(data, field, total):
    group = data["aggregations"][field]
    agg = group[field]
    counts = {r["key"]: r["doc_count"] for r in agg["buckets"]}
    if (len(counts) != len(agg["buckets"]) or agg["sum_other_doc_count"]
            or agg["doc_count_error_upper_bound"] or group["doc_count"] != total
            or any(type(n) is not int or n < 0 for n in counts.values())
            or not 0 < sum(counts.values()) <= total):
        raise ValueError("Incomplete CFPB " + field + " breakdown")
    if sum(counts.values()) < total:
        counts["No published label"] = total - sum(counts.values())
    return counts


def complaint_total(data, year, *, allow_zero=False):
    status = data["_meta"]
    shards = data["_shards"]
    count = data["hits"]["total"]
    if (data["timed_out"] is not False or shards["failed"] or
            shards["successful"] != shards["total"] or status["license"] != "CC0"
            or status["is_data_stale"] is not False or status["has_data_issue"] is not False
            or count["relation"] != "eq" or type(count["value"]) is not int
            or not (0 if allow_zero else 1) <= count["value"] <= status["total_record_count"]
            or data["hits"]["hits"]):
        raise ValueError(f"Incomplete or unverified CFPB count for {year}")
    return count["value"]


def complaints(meta, fetch, stop):
    for year in range(meta["first_year"], stop):
        params = {"size": 0}
        if not meta.get("responses"):
            params["no_aggs"] = "true"
        params.update(date_received_min=f"{year}-01-01", date_received_max=f"{year}-12-31")
        url = meta["feed"] + "?" + urlencode(params)
        data = json.loads(fetch(f"complaints-{year}", url))
        n = complaint_total(data, year)
        extra = {"source": url}
        if meta.get("responses"):
            responses = response_counts(data, "company_response", n)
            timely = response_counts(data, "timely", n)
            extra["profile"] = dict(responses=responses, timely=timely)
            money = responses["Closed with monetary relief"]
            yield str(year), row("money", "Closed with monetary relief", money,
                                 f"CFPB response label · {money:,} of {n:,}", **extra)
            yield str(year), row("share", "Share labelled closed with monetary relief",
                                 100 * money / n, f"{money:,} divided by {n:,} × 100",
                                 unit="% of published complaints", **extra)
            yield str(year), row("late", "Company response marked untimely",
                                 timely["No"], "Timely response field marked No", **extra)
        yield str(year), row("total", "Published US financial complaints", n,
                             "Year received by CFPB", **extra)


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


def treasury(meta, payload):
    response = json.loads(payload)
    info, records = response["meta"], response["data"]
    if info["total-pages"] != 1 or info["total-count"] != len(records) or not records:
        raise ValueError("Incomplete US Treasury download")
    if meta["id"] == "usdebt":
        years = defaultdict(dict)
        for r in records:
            date = datetime.strptime(r["record_date"], "%Y-%m-%d").date()
            amount = Decimal(r["debt_outstanding_amt"])
            if date in years[date.year] or amount <= 0:
                raise ValueError("Check Treasury dates and outstanding amounts")
            years[date.year][date] = amount
        if set(years) != set(range(1790, max(years) + 1)):
            raise ValueError("Missing Treasury year")
        for year, readings in years.items():
            last = max(readings)
            detail = " · ".join(f"{d} USD {readings[d]:,.2f}" for d in sorted(readings))
            yield str(year), row("debt", "US federal debt outstanding",
                                 float(readings[last]), detail,
                                 records={str(d): str(v) for d, v in readings.items()})
        return
    chosen = {v: key for key, v in meta["securities"].items()}
    months = defaultdict(set)
    for r in records:
        name = r["security_desc"]
        if name not in chosen:
            continue
        date = datetime.strptime(r["record_date"], "%Y-%m-%d").date()
        period = date.isoformat()[:7]
        months[period].add(name)
        yield period, row(chosen[name], name, float(r["avg_interest_rate_amt"]),
                          f"{date} · {r['security_type_desc']}")
    if not months or any(names != chosen.keys() for names in months.values()):
        raise ValueError("Missing Treasury interest rate")


def outlook(meta, fetch):
    indicator = meta["series"]
    info = json.loads(fetch("weo-indicators", meta["catalogue"]))["indicators"][indicator]
    edition = info["source"]
    match = re.fullmatch(r"World Economic Outlook \([A-Za-z]+ (\d{4})\)", edition)
    if (not match or info["dataset"] != "WEO" or info["unit"] != "Annual percent change"
            or info["label"] != meta["measure"]):
        raise ValueError("Review IMF edition, indicator or units")
    end = int(match[1]) - 1
    values = json.loads(fetch(meta["id"], meta["feed"]))["values"][indicator]
    for key, name in meta["countries"].items():
        if str(end) not in values[key]:
            raise ValueError("IMF history ends early for " + key)
        for year, value in values[key].items():
            if int(year) > end:
                continue
            if type(value) not in (float, int):
                raise ValueError("Review IMF value for " + key)
            yield year, row(key, name, value, f"IMF · {edition} · {indicator} · {key}")


def water(meta, fetch):
    # One country can have four activity series in the same year. Taking
    # only TOTAL prevents double counting sector withdrawals.
    series = meta["series"]
    catalogue = json.loads(fetch("sdg-series", meta["catalogue"]))
    edition = next(item["release"] for item in catalogue if item["code"] == series)
    if not re.fullmatch(r"\d{4}\.[A-Za-z0-9.]+", edition):
        raise ValueError("Review UN release")
    areas = meta["areas"]
    for offset in range(0, len(areas), 6):
        batch = areas[offset:offset + 6]
        url = meta["feed"] + "&" + urlencode({"areaCode": batch, "pageSize": 2000}, doseq=True)
        result = json.loads(fetch(f"water-{offset}", url))
        if (result["totalPages"] != 1 or result["pageNumber"] != 1
                or result["totalElements"] != len(result["data"])):
            raise ValueError("Incomplete UN water download")
        found = set()
        for r in result["data"]:
            if r["dimensions"].get("Activity") != "TOTAL":
                continue
            code, at, attrs = r["geoAreaCode"], r["timePeriodStart"], r["attributes"]
            if (code not in batch or int(at) != at or r["series"] != series
                    or r["indicator"] != ["6.4.2"] or attrs["Units"] != "PERCENT"
                    or r["dimensions"] != {"Reporting Type": "G", "Activity": "TOTAL"}
                    or "(FAO)" not in r["source"]):
                raise ValueError("Review UN water measure, units or supplier")
            found.add(code)
            detail = " · ".join([f"FAO · UN SDG release {edition}",
                                 "Nature " + attrs["Nature"],
                                 "Observation status " + attrs["Observation Status"],
                                 *(r.get("footnotes") or [])])
            yield str(int(at)), row(code, r["geoAreaName"], float(r["value"]),
                                    detail, source=url, release=edition)
        if found != set(batch):
            raise ValueError("Missing UN water areas " + str(sorted(set(batch) - found)))


def records(meta, fetch):
    key = meta["id"]
    if key == "uscomplaints":
        yield from complaints(meta, fetch, datetime.now(timezone.utc).year)
    elif key in ("inflation", "realgrowth"):
        yield from outlook(meta, fetch)
    elif key == "waterstress":
        yield from water(meta, fetch)
    else:
        parse = {"usfailures": failures, "usfood": food, "euenergy": renewables,
                 "usdebt": treasury, "treasuryrates": treasury}[key]
        yield from parse(meta, fetch(key, meta["feed"]))
