"""Public time series with a small, reproducible breakdown for each observation."""

from datetime import date, datetime, timedelta, timezone
import json
import math
import time
from urllib.parse import urlencode

from drawers import row
from drawers.global_series import require

HIGH = "temperature_2m_max"
THRESHOLDS = (20, 25, 30, 35, 40)


def number(x):
    require(type(x) in (float, int) and math.isfinite(x), "Missing or invalid number")
    return x


def weather_url(base, lat, lon, start, end):
    return (
        base
        + "?"
        + urlencode(
            dict(
                latitude=lat,
                longitude=lon,
                start_date=f"{start}-01-01",
                end_date=f"{end}-12-31",
                daily=HIGH,
                models="era5",
                timezone="GMT",
                temperature_unit="celsius",
            )
        )
    )


def hot_years(base, key, city, d, start, end):
    name, lat, lon = city
    require(
        d["utc_offset_seconds"] == 0
        and d["daily_units"] == {"time": "iso8601", HIGH: "°C"},
        "Wrong clock or temperature units",
    )
    require(
        abs(number(d["latitude"]) - lat) < 0.6
        and abs(number(d["longitude"]) - lon) < 0.6,
        "Wrong grid location",
    )
    days = d["daily"]["time"]
    highs = d["daily"][HIGH]
    require(
        len(days) == len(highs) == (date(end + 1, 1, 1) - date(start, 1, 1)).days,
        "Incomplete daily weather",
    )
    offset = 0
    for year in range(start, end + 1):
        counts = [[0] * 12 for _ in THRESHOLDS]
        peak = -100
        for i in range((date(year + 1, 1, 1) - date(year, 1, 1)).days):
            day = date(year, 1, 1) + timedelta(days=i)
            require(days[offset] == day.isoformat(), "Skipped or duplicate weather day")
            value = number(highs[offset])
            require(-95 <= value <= 65, "Implausible daily high")
            if value > peak:
                peak, first = value, days[offset]
            for j, threshold in enumerate(THRESHOLDS):
                counts[j][day.month - 1] += int(value >= threshold)
            offset += 1
        detail = (
            f"ERA5 estimate near {name} · grid {d['latitude']}, {d['longitude']} · "
            f"highest daily value {peak} °C, first reached {first} UTC."
        )
        yield str(year), row(
            key,
            name,
            sum(counts[THRESHOLDS.index(30)]),
            detail,
            source=weather_url(base, lat, lon, year, year),
            profile=dict(
                peak=peak, first=first, months=dict(zip(map(str, THRESHOLDS), counts))
            ),
        )


def hotdays(meta, fetch, today, pause=time.sleep):
    # One variable across ~86 years costs ~225 weighted calls per location.
    # Space pairs to stay below the free minute limit. No requests from visitors.
    end = today.year - (2 if today.month < 4 else 1)
    for i, (key, city) in enumerate(meta["cities"].items()):
        if i and i % 2 == 0:
            pause(65)
        url = weather_url(meta["feed"], *city[1:], 1940, end)
        yield from hot_years(
            meta["feed"], key, city, json.loads(fetch(key, url)), 1940, end
        )


def records(meta, fetch, offline=False):
    today = datetime.now(timezone.utc).date()
    if meta["id"] == "hotdays":
        yield from hotdays(
            meta, fetch, today, (lambda _: None) if offline else time.sleep
        )
        return
    yield from {"usagencies": agencies, "leavinghome": leaving, "onlinesales": retail}[
        meta["id"]
    ](meta, fetch, today)


def agencies(meta, fetch, today):
    for code, name in meta["agencies"].items():
        url = meta["feed"] + code + "/budgetary_resources/"
        d = json.loads(fetch(code, url))
        require(d["toptier_code"] == code, "Wrong agency")
        seen = set()
        for entry in d["agency_data_by_year"]:
            year = entry["fiscal_year"]
            require(type(year) == int and year >= 2017, "Unexpected fiscal year")
            if date(year, 9, 30) >= today:
                continue
            periods = [p["period"] for p in entry["agency_obligation_by_period"]]
            require(
                len(set(periods)) == len(periods)
                and all(type(p) == int and 1 <= p <= 12 for p in periods),
                "Unexpected fiscal period",
            )
            if 12 not in periods:
                require(
                    year == today.year or (today.month <= 3 and year == today.year - 1),
                    "Missing September report",
                )
                continue
            require(year not in seen, "Duplicate agency year")
            seen.add(year)
            paid = number(entry["agency_total_outlayed"])
            promised = number(entry["agency_total_obligated"])
            profile = dict(agency=name, paid=paid, committed=promised)
            detail = (
                f"{name} · October {year-1} to September {year} · "
                f"US${paid:,.2f} paid and US${promised:,.2f} in net commitments."
            )
            for field, label in (("paid", "payments"), ("committed", "commitments")):
                yield str(year), row(
                    code + "-" + field,
                    name + " · " + label,
                    round(profile[field] / 1e6, 6),
                    detail,
                    source=url,
                    profile=profile,
                )
        require(
            len(seen) >= meta["minimum_periods"] and len(seen) == max(seen) - 2016,
            "Incomplete fiscal history",
        )


def dimension(d, key):
    ix = d["dimension"][key]["category"]["index"]
    n = d["size"][d["id"].index(key)]
    require(sorted(ix.values()) == list(range(n)), "Broken Eurostat axis")
    return ix


def leaving(meta, fetch, today):
    d = json.loads(fetch("leaving", meta["feed"]))
    require(
        d["source"] == "ESTAT"
        and d["extension"]["id"] == "YTH_DEMO_030"
        and d["id"] == ["freq", "unit", "sex", "geo", "time"]
        and dimension(d, "freq") == {"A": 0}
        and dimension(d, "unit") == {"AVG": 0},
        "Wrong Eurostat measure",
    )
    sexes = dimension(d, "sex")
    require(set(sexes) == {"T", "F", "M"}, "Unexpected sex categories")
    places = dimension(d, "geo")
    years = dimension(d, "time")
    labels = d["dimension"]["geo"]["category"]["label"]
    flags = d.get("extension", {}).get("status", {}).get("label", {})
    for code, g in places.items():
        if len(code) != 2 and code != "EU27_2020":
            continue
        name = "EU (27 countries)" if code == "EU27_2020" else labels[code]
        for year, t in years.items():
            require(2000 <= int(year) <= today.year, "Unexpected survey year")
            ages = {}
            notes = {}
            for sex, s in sexes.items():
                index = str((s * len(places) + g) * len(years) + t)
                value = d["value"].get(index)
                if value is None:
                    continue
                require(10 <= number(value) <= 60, "Unexpected leaving age")
                ages[sex] = value
                flag = d.get("status", {}).get(index, "")
                if flag:
                    require(flag in flags, "Review Eurostat flag " + flag)
                    notes[sex] = flags[flag]
            if "T" not in ages:
                continue
            url = meta["feed"] + "?" + urlencode(dict(geo=code, time=year))
            detail = f"{name} · estimated average age {ages['T']:g}"
            if "T" in notes:
                detail += " · " + notes["T"]
            yield year, row(
                code,
                name,
                ages["T"],
                detail,
                source=url,
                profile=dict(ages=ages, notes=notes),
            )


def retail(meta, fetch, today):
    edition = None
    for code, name in meta["sectors"].items():
        url = meta["feed"] + code.lower() + "/drsi"
        d = json.loads(fetch(code, url + "/data"))
        desc = d["description"]
        title = desc["title"].lower()
        require(
            desc["cdid"] == code
            and desc["datasetId"] == "DRSI"
            and "internet" in title
            and ": sa:" in title
            and "proportion of retail" in title
            and desc["unit"] in ("", "%"),
            "Unexpected ONS retail share",
        )
        seen = set()
        for record in d["months"]:
            month = datetime.strptime(record["date"], "%Y %b").date()
            require(
                record["sourceDataset"] == "DRSI"
                and month < today
                and month not in seen,
                "Unexpected retail month",
            )
            seen.add(month)
            value = float(record["value"])
            require(0 <= value <= 100, "Invalid retail share")
            detail = f"{name} · {code} · £{value:.2f} online per £100 of sales, seasonally adjusted."
            yield month.isoformat()[:7], row(
                code, name, value, detail, source=url, profile=dict(sector=name)
            )
        first, last = min(seen), max(seen)
        require(
            len(seen) == 12 * (last.year - first.year) + last.month - first.month + 1
            and first == date(2008, 1, 1)
            and last == datetime.strptime(desc["date"], "%Y %b").date(),
            "Incomplete retail series",
        )
        issue = (desc["releaseDate"], last)
        require(edition in (None, issue), "Mixed ONS releases")
        edition = issue
