"""Chartable observations. Keep upstream identifiers, units and missing values."""

from drawers import row
from datetime import datetime, timezone
import calendar, csv, io, json, zipfile


def read(meta, fetch):
    k = meta["id"]
    data = fetch(k, meta["feed"])
    if k == "ozone":
        yield from ozone_years(data)
    elif k == "planets":
        yield from planet_counts(data, datetime.now(timezone.utc).year, meta.get("minimum_rows", 5000))
    elif k == "islands":
        from collections import defaultdict

        totals = defaultdict(lambda: defaultdict(lambda: [0, 0, 0]))
        seen = set()
        for r in csv.DictReader(io.StringIO(data.decode("utf-8-sig"))):
            t = datetime.fromisoformat(r["Timestamp"])
            if t in seen or t.minute % 15 or t.second:
                raise ValueError("Unexpected ferry interval")
            seen.add(t)
            counts = [int(r[f + " Count"]) for f in ("Redemption", "Sales")]
            if min(counts) < 0:
                raise ValueError("Negative ticket count")
            for h in ("", f"{t.hour:02d}"):
                a = totals[t.strftime("%Y-%m")][h]
                a[0] += counts[0]
                a[1] += counts[1]
                a[2] += 1
        for month in sorted(totals)[:-1]:
            for h, (redeemed, sold, n) in totals[month].items():
                for key, v in [("redeemed", redeemed), ("sold", sold)]:
                    yield month, row(
                        key + ("-" + h if h else ""),
                        "Toronto Island tickets "
                        + key
                        + (" · " + h + ":00 hour" if h else ""),
                        v,
                        str(n) + " reported quarter-hour rows",
                    )
    elif k == "christmassnow":
        d = json.loads(data)
        if d["fields"] != [
            "SNOW_ON_GROUND",
            "TOTAL_SNOW",
            "MIN_TEMPERATURE",
            "MAX_TEMPERATURE",
        ]:
            raise ValueError("Weather fields changed")
        names = {
            r[0]: r[1].title()
            for r in json.loads(
                fetch(
                    k + "-names",
                    meta["feed"].split("/christmas/")[0] + "/data/stations.json",
                )
            )["stations"]
        }
        for station, years in d["stations"].items():
            for year, values in years.items():
                for i, label in enumerate(
                    ["Ground depth", "New snowfall", "Daily low", "Daily high"]
                ):
                    v, f = values[i]
                    yield year, row(
                        station + ":" + str(i),
                        names[station] + " · " + label + " · Dec 25 · " + station,
                        v if f in (None, "", "E") else None,
                        "Weather Archive edition "
                        + d["checked"]
                        + " · "
                        + (f or "no flag"),
                        unit="cm" if i < 2 else "°C",
                    )
    elif k == "pantry":
        with zipfile.ZipFile(io.BytesIO(data)) as z, z.open("32100054.csv") as f:
            for r in csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig")):
                if r["GEO"] != "Canada" or r["Food categories"] != "Food available":
                    continue
                unit = {
                    "Kilograms per person, per year": "kg per person per year",
                    "Litres per person, per year": "litres per person per year",
                }[r["UOM"]]
                if r["SCALAR_FACTOR"] != "units":
                    raise ValueError("Unexpected scale")
                v = (
                    float(r["VALUE"])
                    if r["VALUE"] and r["STATUS"] not in ("F", "x", "..", "...")
                    else None
                )
                yield r["REF_DATE"], row(
                    r["VECTOR"],
                    r["Commodity"] + " · Canada",
                    v,
                    "Food available before losses · " + r["VECTOR"] + " " + r["STATUS"],
                    unit=unit,
                )
    elif k == "hadcet":
        lines = data.decode("latin1").splitlines()
        cols = [calendar.month_abbr[m] for m in range(1, 13)] + ["Annual"]
        header = next(i for i, s in enumerate(lines) if s.split() == ["Year", *cols])
        for line in lines[header + 1 :]:
            if not line.strip():
                continue
            year, *values = line.split()
            if len(values) != 13:
                raise ValueError("Incomplete temperature row")
            for label, value in zip(cols, values):
                v = float(value)
                yield year, row(
                    label.lower(),
                    "Central England · " + label + " mean",
                    None if v == -99.9 else v,
                    "HadCET · " + label,
                )
    elif k == "glow":
        names = json.loads(data)["names"]
        for iso in meta["countries"]:
            for code, years in json.loads(
                fetch(
                    k + "-" + iso, meta["feed"].rsplit("/", 1)[0] + "/" + iso + ".json"
                )
            ).items():
                district, region, country, cc = names[code]
                if cc != iso:
                    raise ValueError("Area mismatch")
                for year, values in years.items():
                    yield year, row(
                        code,
                        district + " · " + region.split(" / ")[0],
                        values[0],
                        country + " · " + code + " · mean across reporting area",
                    )
    elif k == "clocks":
        z = json.loads(data)
        for zone in meta["zones"]:
            changes = z["zones"][z["aliases"].get(zone, zone)]
            for year in range(1900, 2051):
                for m in (1, 7):
                    at = int(datetime(year, m, 1, 12, tzinfo=timezone.utc).timestamp())
                    if not z["start"] <= at < z["end"]:
                        raise ValueError("Outside clock edition")
                    _, offset, abbr = next(c for c in reversed(changes) if c[0] <= at)
                    yield str(year), row(
                        zone + "|" + str(m),
                        zone.split("/")[-1].replace("_", " ")
                        + " · "
                        + calendar.month_name[m]
                        + " 1",
                        round(offset / 3600, 6),
                        f'{zone} · {abbr} · {offset} seconds · IANA {z["version"]}',
                    )
    else:
        raise ValueError(k)

def planet_counts(data, current_year, minimum_rows):
    from collections import Counter
    import re

    methods = set()
    years = {}
    total = 0
    for item in csv.DictReader(io.StringIO(data.decode("utf-8-sig"))):
        year = int(item["disc_year"])
        method = item["discoverymethod"].strip()
        if not method or not 1900 <= year <= current_year + 1:
            raise ValueError("Unexpected discovery year or method")
        if year >= current_year:
            continue
        methods.add(method)
        years.setdefault(year, Counter())[method] += 1
        total += 1
    if total < minimum_rows or not years or max(years) != current_year - 1:
        raise ValueError("Incomplete Planetary Systems export")
    for year in range(min(years), current_year):
        counts = years.get(year, Counter())
        note = "NASA Exoplanet Archive · assigned discovery year"
        yield str(year), row("all", "All discovery methods", sum(counts.values()), note)
        for method in sorted(methods):
            key = re.sub(r"[^a-z0-9]+", "-", method.lower()).strip("-")
            yield str(year), row(key, method, counts[method], note)

def ozone_years(data):
    import math
    text = data.decode("ascii")
    if not all(label in text for label in ("Southern Hemisphere", "07 September -- 13 October", "21 September -- 16 October", "(mil km2)", "(DU)")):
        raise ValueError("Review ozone units or seasonal windows")
    obs = {}
    for line in text.splitlines():
        parts = line.split()
        if not parts or not parts[0].isdigit():
            continue
        year, area, minimum = parts
        year = int(year)
        values = float(area), float(minimum)
        if year in obs or not 1979 <= year <= datetime.now(timezone.utc).year or not all(math.isfinite(x) for x in values) or not (0 <= values[0] < 100 and 0 < values[1] < 1000):
            raise ValueError("Unexpected ozone annual record")
        obs[year] = values
    if not obs or min(obs) != 1979:
        raise ValueError("Incomplete ozone series")
    for y in range(min(obs),max(obs)+1):
        area, minimum = obs.get(y,(None,None))
        missing = "No annual entry in this table" if y not in obs else ""
        yield str(y), row("area","Antarctic ozone hole · mean area",area,missing or "September 7 to October 13",unit="million km²")
        yield str(y), row("minimum","Mean daily minimum ozone column",minimum,missing or "September 21 to October 16",unit="DU")
