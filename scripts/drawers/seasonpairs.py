"""Build paired timelines from the dated, public summaries of three other tools."""
from collections import defaultdict
from datetime import date, timedelta
import gzip
import json
import math
import re
from archive import DATA, get, now, read, save, sha
from drawers import row

EVENTS = {"bloom": "first bloom", "mid": "mid bloom", "leaf": "leafing out",
          "frog": "calls reported", "ice": "ice off"}


def check(value, lower, upper):
    if type(value) not in (float, int) or not math.isfinite(value) or not lower <= value <= upper:
        raise ValueError("Out-of-range measurement")
    return value


def daylabel(day):
    """Half-days are midpoints on a shared leap-year calendar."""
    dt = date(2000, 1, 1) + timedelta(days=int(day)-1)
    return dt.strftime("%b %d") + ("–" + (dt+timedelta(days=1)).strftime("%b %d") if day % 1 else "")


def spring(doc):
    if doc['minimum'] != 5 or doc["edition"] != "2026-08-31":
        raise ValueError("Review NatureWatch edition")
    for signal in doc["series"]:
        kind, name = signal["kind"], signal["name"]
        label = name if kind == "ice" else name + " · " + EVENTS[kind]
        for region, values in signal["regions"].items():
            where = doc["regions"][region]
            key = region + "-" + kind + "-" + re.sub("[^a-z0-9]+", "-", name.casefold()).strip("-")
            for year, n, median, lower, upper in values:
                if type(n) is not int or n < 5 or not (1 <= lower <= median <= upper <= 244) or median*2 % 1:
                    raise ValueError("Invalid or sparse seasonal observation")
                # May 1 = day 122 in the common leap year. All archive cards use
                # a fixed origin so they remain comparable across years.
                yield year, row(key, where + " · " + label, median-122,
                    f"Median {daylabel(median)} · {n:,} site-days · negative before May 1",
                    pair=[region, where, label, median, n])


# Camp Calendar's 2026-12-18 review moved multi-tent bookings out of the RV
# group. These specific comparisons lost a qualifying weekend. Verify against
# the new edition on every collection, without relaxing the archive checks.
REVIEWED_RV_GAPS = {
    ("2011-09-05", "Battery"): "previous",
    ("2012-09-03", "Amherst Shore"): "following",
    ("2012-08-06", "Valleyview"): "following",
    ("2014-09-01", "Salsman"): "following",
    ("2014-08-04", "Valleyview"): "previous",
    ("2015-08-03", "Boylston"): "holiday",
    ("2016-09-05", "Salsman"): "following",
    ("2017-09-04", "Boylston"): "holiday",
    ("2017-09-04", "Valleyview"): "following",
    ("2021-09-06", "Boylston"): "previous",
    ("2022-08-01", "Boylston"): "previous",
    ("2023-09-04", "Salsman"): "previous",
}


def reviewed_gaps(rows):
    records = {}
    for r in rows:
        key = r["monday"], r["park"], r["equipment"]
        if key in records:
            raise ValueError("Duplicate camping summary")
        records[key] = r
    for (monday, park), slot in REVIEWED_RV_GAPS.items():
        rv = records.get((monday, park, "RV"))
        # A suppressed holiday removes the entire source row. A suppressed
        # neighbour leaves a row with a null adjacent-weekends comparison.
        if slot == "holiday":
            if rv is not None:
                continue
        elif not rv or rv["adjacent"] is not None or rv[slot] is not None:
            continue
        combined = records.get((monday, park, "all"))
        tents = records.get((monday, park, "Tent"))
        if not combined or not tents or not combined[slot]:
            continue
        total = combined[slot]["n"]
        if type(total) is not int or total < 5:
            raise ValueError("Invalid total booking count")
        if tents[slot] is None:
            # Both equipment groups for this neighbour fall below five.
            if (monday, park, total) != ("2023-09-04", "Salsman", 8):
                continue
        else:
            count = tents[slot]["n"]
            if type(count) is not int or not 5 <= count <= total:
                raise ValueError("Invalid tent booking count")
            if total - count >= 5:
                continue
        dt = date.fromisoformat(monday)
        name = {8: "Natal Day", 9: "Labour Day"}[dt.month]
        key = re.sub("[^a-z0-9]+", "-", f"{park}-rv-{name}".lower())
        yield dt.year, row(key, f"{park} · RVs · {name}", None,
                           "Fewer than five RV bookings on at least one weekend after the equipment review.")


def bookings(doc):
    for r in doc["rows"]:
        a, b = r["holiday"], r["adjacent"]
        if not a or not b:
            continue
        dt = date.fromisoformat(r['monday'])
        if (dt.weekday() or dt.day > 7 or dt.month != {"Labour Day":9, "Natal Day":8}[r["name"]]
            or b["n"] != r["previous"]["n"] + r["following"]["n"]):
            raise ValueError("Check long weekend definition")
        for q in (a,b,r["previous"],r["following"]):
            if type(q["n"]) is not int or q["n"] < 5:
                raise ValueError("Incomplete booking comparison")
            check(q["days"], 0, 3660)
        park, equipment, name = r["park"], r["equipment"], r["name"]
        equip = {"all":"Tents and RVs", "Tent":"Tents", "RV":"RVs"}[equipment]
        key = re.sub("[^a-z0-9]+","-",f"{park}-{equipment}-{name}".lower())
        yield dt.year, row(key, f"{park} · {equip} · {name}", a["days"]-b["days"],
            f'{name} {r["monday"]} · booked {a["days"]} days ahead ({a["n"]:,} bookings) vs {b["days"]} days ({b["n"]:,} on adjacent weekends)',
            pair=[park, equip, name, a["days"], b["days"], a["n"], b["n"]])
    yield from reviewed_gaps(doc["rows"])


def daily(records):
    years = defaultdict(dict)
    for stamp, value in records:
        dt = date.fromisoformat(stamp)
        if 3 <= dt.month <= 7 and value is not None:
            if dt in years[dt.year]:
                raise ValueError("Duplicate daily observation")
            years[dt.year][dt] = check(value, 0, 1000000)
    return {year: days for year, days in years.items() if len(days)==153}


def peak(days):
    # Do not depend on the order of the incoming records in case of ties.
    maximum = max(days.values())
    return min(d for d,v in days.items() if v == maximum), maximum


def melt(snow, flow):
    if flow["station"] != "08MF005":
        raise ValueError("Expected Fraser River at Hope")
    river = daily(flow["readings"])
    for k, station in snow.items():
        if station["mode"] != "Automated station":
            continue
        water = daily((d,sw) for d,_,_,sw,flag in station['readings'] if not flag)
        for year in sorted(water.keys() & river.keys()):
            d1, v1 = peak(water[year])
            d2, v2 = peak(river[year])
            if v1 == 0:
                continue
            flag = flow["flags"].get(d2.isoformat(), "")
            detail = f"{d1} · {v1:g} mm snow water equivalent. {d2} · {v2:g} m³/s at Hope"
            if flag:
                detail += " · discharge qualifier " + str(flag)
            yield year, row(k, station["name"] + " to Fraser at Hope", (d2-d1).days, detail,
                            pair=[station["name"], d1.isoformat(), d2.isoformat(), v1, v2, flag])


def collect_source(meta, seed, index, errors):
    k = meta["id"]
    def fetch(path, suffix=""):
        return (seed / (k+suffix)).read_bytes() if seed else get(path)
    body = fetch(meta["feed"])
    if k == "fraserpeaks":
        secondary = fetch(meta["flow"], "-flow")
        # Some hosts decompress the .gz file automatically.
        snow = gzip.decompress(body) if body.startswith(b"\x1f\x8b") else body
        records = melt(json.loads(snow), json.loads(secondary))
        body = snow + secondary
    else:
        records = {"springdates":spring, "campdays":bookings}[k](json.loads(body))
    years = defaultdict(list)
    for year, item in records:
        if type(year) is not int or not 1800 <= year <= date.today().year:
            raise ValueError("Unexpected year")
        years[f"{year}-01"].append(item)
    ids = {t:{item["id"] for item in rows} for t,rows in years.items()}
    if not set(meta["labels"]) <= set().union(*ids.values()):
        raise ValueError("Missing featured series")
    # Validate against every archived observation before accepting revisions.
    files = {}
    for t, ref in index["latest"].items():
        if ref["file"] not in files:
            files[ref["file"]] = {e["hash"]:e for e in read(DATA / k / ref["file"])}
        previous = files[ref["file"]][ref["hash"]]["rows"]
        if not {r["id"] for r in previous} <= ids.get(t,set()):
            raise ValueError("Missing archived series in " + t)
    observed, version = now(), sha(body)
    for period, rows in sorted(years.items()):
        yield period, meta["feed"], rows, observed, version


def publish(root, key, versions):
    """Keep gaps in the archive. Only measured pairs can be plotted or compared."""
    save(root/"paired"/(key+".json"), [
        [int(t[:4]), r["id"], *r["pair"]] for t,edition in sorted(versions.items())
        for r in edition["rows"] if r["value"] is not None
    ])
