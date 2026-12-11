"""Public files and small anonymous queries. All charts run on retained data."""

import calendar, csv, gzip, io, json, math, re, zipfile
import os
from collections import defaultdict
from datetime import date, datetime, timedelta
from statistics import mean
from urllib.parse import urlencode, quote
from drawers import DATA, read, get, row, now
from drawers.profiles import unique
from drawers.marine_safety import route_layers
from drawers.heritage_catalogues import museum_survey, museum_vocabulary
from drawers.federal_series import vehicle_recall_file
from drawers.aviation_reports import report_sets


def table(raw, number):
    with zipfile.ZipFile(io.BytesIO(raw)) as z, z.open(number + ".csv") as f:
        for line in csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig")):
            yield line


def clock(d, fetch):
    metrics = [
        "Participation rate",
        "Lower 95% confidence interval",
        "Upper 95% confidence interval",
    ]
    days = ["Weekdays", "Weekends"]
    data = {}
    seen = set()
    for r in table(fetch("survey", d["feed"]), "45100105"):
        if r["REF_DATE"] != "2022" or r["GEO"] != "Canada":
            raise ValueError("Review new time use survey coverage")
        if r["Type of day"] not in days:
            continue
        h, m = map(int, r["Time of day"].split(":"))
        if h >= 24 or m >= 60 or m % 5:
            raise ValueError("Invalid time slot")
        group = r["Sociodemographic characteristics"]
        activity = r["Activity group"]
        i = h * 12 + m // 5
        j = days.index(r["Type of day"])
        n = metrics.index(r["Statistics"])
        k = (group, activity, i, j, n)
        if k in seen:
            raise ValueError("Repeated survey cell")
        seen.add(k)
        series = data.setdefault(group, {}).setdefault(
            activity, [[[None] * 3 for _ in range(288)] for _ in days]
        )
        if r["STATUS"] in ("..", "0s") and not r["VALUE"]:
            if r["STATUS"] == "0s":
                series[j][i][n] = "0s"
            continue
        if r["STATUS"] not in ("", "0s") or r["UOM"] != "Percent":
            raise ValueError("Review survey flag or unit")
        value = float(r["VALUE"])
        if not math.isfinite(value) or (n == 0 and not 0 <= value <= 100):
            raise ValueError("Invalid participation rate")
        series[j][i][n] = value
    if (
        len(data) != 7
        or len(seen) != 7 * 14 * 288 * 2 * 3
        or "Total, 15 years and over, all persons" not in data
    ):
        raise ValueError("Incomplete time diary")
    for group in data.values():
        for days in group.values():
            for slots in days:
                for v, lo, hi in slots:
                    if (v in (None, "0s") and (lo != v or hi != v)) or (
                        v not in (None, "0s")
                        and any(x in (None, "0s") for x in (lo, hi))
                    ):
                        raise ValueError("Incomplete survey interval")
    return data, len(data)


def municipal(d, fetch):
    raw = fetch("municipal", d["feed"])
    rows = csv.reader(io.StringIO(raw.decode("latin1")))
    if "kWh/kWp" not in next(rows)[3]:
        raise ValueError("Check solar units")
    next(rows)
    headings = next(rows)
    if not all(
        word in col
        for word, col in zip(
            ["vertical", "latitude tilt", "+15", "-15", "tracking", "Horizontal"],
            headings[3:9],
        )
    ):
        raise ValueError("Check solar tilt definitions")
    next(rows)
    data = defaultdict(dict)
    for province, town, month, *values in rows:
        name = town.strip() + " · " + province.split("/")[0].strip()
        i = (list(calendar.month_name)[1:] + ["Annual"]).index(month.split("/")[0])
        nums = list(map(int, values[:6]))
        if len(nums) != 6 or not all(0 <= v < 4000 for v in nums):
            raise ValueError("Bad solar value")
        unique(data[name], i, nums)
    if len(data) < 3506 or any(len(x) != 13 for x in data.values()):
        raise ValueError("Incomplete municipality profiles")
    return {
        name: [months[i] for i in range(13)] for name, months in sorted(data.items())
    }, len(data)


def velocity(d, fetch):
    out = {}
    for name, (lat, lon) in d["places"].items():
        url = (
            d["feed"]
            + "?"
            + urlencode(
                dict(
                    frame="NAD83(CSRS)",
                    epoch="2010-01-01",
                    x=lat,
                    y=-lon,
                    z=0,
                    westpos="true",
                )
            )
        )
        v = fetch(name, url).decode().strip().split(",")
        if (
            len(v) != 11
            or v[:4] != ["NAD83(CSRS)", "2010.0", "geo", "geo"]
            or v[-1] != "ok"
            or abs(float(v[4]) - lat) > 1e-5
            or abs(float(v[5]) + lon) > 1e-5
        ):
            raise ValueError("Review TRX response for " + name)
        north, east, up = map(float, v[7:10])
        if not all(abs(x) < 100 for x in (north, east, up)):
            raise ValueError("Check velocity units")
        out[name] = dict(
            lat=lat,
            lon=lon,
            north=north,
            horizontal=math.hypot(north, east),
            up=up,
            longitude_component=east,
            url=url,
        )
    return out, len(out)


def terrain(d, fetch):
    out = {}
    for name, (x, y, a, b) in d["lines"].items():
        coords = [
            (round(x + (a - x) * i / 60, 5), round(y + (b - y) * i / 60, 5))
            for i in range(61)
        ]
        url = (
            d["feed"]
            + "?path="
            + quote(
                "LINESTRING(" + ",".join(f"{lon} {lat}" for lon, lat in coords) + ")"
            )
        )
        points = json.loads(fetch(name, url))
        if len(points) != len(coords):
            raise ValueError("Incomplete elevation profile")
        heights = []
        for p, (lon, lat) in zip(points, coords):
            x1, y1 = p["geometry"]["coordinates"][:2]
            z = p["altitude"]
            if (
                abs(x1 - lon) + abs(y1 - lat) > 1e-4
                or z is not None
                and not -100 <= z <= 6200
            ):
                raise ValueError("Check elevation or position")
            heights.append(z)
        if sum(z is not None for z in heights) < 40:
            raise ValueError("Sparse elevation profile")
        out[name] = dict(coords=coords, heights=heights, url=url)
    return out, len(out)


def anchors(d, fetch):
    profile = {}
    for name, m in d["maps"].items():
        annotation = json.loads(fetch(m["id"], m["data"]))
        sheet = annotation["target"]["source"]
        if (annotation["id"] != "https://annotations.allmaps.org/maps/" + m["id"]
                or sheet["id"] != m["image"]):
            raise ValueError("Review map identity")
        points = []
        for f in annotation["body"]["features"]:
            x, y = f["properties"]["resourceCoords"]
            lon, lat = f["geometry"]["coordinates"]
            if (f["geometry"]["type"] != "Point" or
                    not (0 <= x <= sheet["width"] and 0 <= y <= sheet["height"]
                         and -180 <= lon <= 180 and -90 <= lat <= 90)):
                raise ValueError("Invalid map reference point")
            points.append([x, y, lon, lat])
        if (len(points) < 3 or len({tuple(p[:2]) for p in points}) != len(points)
                or len({tuple(p[2:]) for p in points}) != len(points)):
            raise ValueError("Missing or repeated map points")
        profile[name] = dict(points=points, page=m["page"], library=m["library"], data=m["data"])
    return profile, len(profile)


# A model, a geographic section and a survey day have no calendar time axis.
# Date these by capture, reusing the unchanged edition without inventing a trend.
SNAP = {
    "asrssamples": report_sets,
    "tcvehiclefile": vehicle_recall_file,
    "chinmuseums": museum_survey,
    "chinclasses": museum_vocabulary,
    "ukrouteing": route_layers,
    "mapanchors": anchors,
    "dayclock": clock,
    "solarplaces": municipal,
    "landmotion": velocity,
    "terrainlines": terrain,
}


def collect_source(meta, seed, index, errors):
    k = meta["id"]

    def fetch(key, url):
        if seed:
            return (seed / key).read_bytes()
        if k == "papertitles" and os.getenv("OPENALEX_API_KEY"):
            from provider_access import fetch as provider_fetch
            return provider_fetch("openalex", url)
        return get(url)

    if k in SNAP:
        profile, count = SNAP[k](meta, fetch)
        rows = [
            row(
                "coverage",
                meta["measure"],
                count,
                "Capture date. Open the interactive chart for the underlying reference period.",
                profile=profile,
            )
        ]
        captured = now()
        period = captured[:10]
        if index["latest"]:
            t = max(index["latest"])
            old = edition(k, index, t)
            if set(old["rows"][0]["profile"]) - set(profile):
                raise ValueError("Missing previous coverage")
            if old["rows"] == rows and old["source"] == meta["url"]:
                period = t
        yield period, meta["url"], rows, captured
        return
    incoming = list(READERS[k](meta, fetch))
    current = {t: {r["id"]: r for r in rows} for t, _, rows in incoming}
    keys = {t: set(rows) for t, rows in current.items()}
    if len(keys) != len(incoming) or len(keys) < meta["minimum_periods"]:
        raise ValueError("Short or repeated history")
    files = {}
    for t, ref in index["latest"].items():
        if ref["file"] not in files:
            files[ref["file"]] = {e["hash"]: e for e in read(DATA / k / ref["file"])}
        previous = files[ref["file"]][ref["hash"]]["rows"]
        if {r["id"] for r in previous} - keys.get(t, set()):
            raise ValueError("Missing previous reading " + t)
        if k == "freezing":
            for old in previous:
                new_days = current[t][old["id"]]["profile"]
                if any(
                    straddles(a) is not None and straddles(b) is None
                    for a, b in zip(old["profile"], new_days, strict=True)
                ):
                    raise ValueError("Daily temperature pair disappeared " + t)
        if k == "gdprevisions":
            releases = {p[0] for p in previous[0]["profile"]}
            new = next(rows for date, _, rows in incoming if date == t)
            if releases - {p[0] for p in new[0]["profile"]}:
                raise ValueError("Missing GDP edition " + t)
    captured = now()
    for t, url, rows in incoming:
        yield t, url, rows, captured


def edition(k, index, t):
    ref = index["latest"][t]
    return next(x for x in read(DATA / k / ref["file"]) if x["hash"] == ref["hash"])


def gdp(d, fetch):
    series = defaultdict(dict)
    # Filter lines before CSV decoding the half-gigabyte table. The retained
    # rows still have to match every dimension exactly.
    with zipfile.ZipFile(io.BytesIO(fetch("gdp", d["feed"]))) as z, z.open(
        "36100431.csv"
    ) as f:
        head = next(f).decode("utf-8-sig")
        lines = (
            line.decode()
            for line in f
            if b'"Gross domestic product at market prices"' in line
            and b'"Chained (2017) dollars percentage change"' in line
        )
        for r in csv.DictReader(lines, fieldnames=next(csv.reader([head]))):
            t = r["REF_DATE"]
            if (
                t < "2024-04"
                or r["Prices"] != "Chained (2017) dollars percentage change"
                or r["Estimates"] != "Gross domestic product at market prices"
            ):
                continue
            if (
                r["GEO"] != "Canada"
                or r["UOM"] != "Percent"
                or r["Seasonal adjustment"] != "Seasonally adjusted at annual rates"
                or t[-2:] not in ["01", "04", "07", "10"]
            ):
                raise ValueError("Review GDP dimensions")
            if not r["VALUE"]:
                continue
            release = datetime.strptime(r["Release"], "%B %d, %Y").date()
            unique(series[t], release.isoformat(), float(r["VALUE"]))
    for i, (t, values) in enumerate(sorted(series.items())):
        if int(t[:4]) * 12 + int(t[-2:]) != 2024 * 12 + 4 + 3 * i:
            raise ValueError("Missing quarter")
        path = sorted(values.items())
        lag = (date.fromisoformat(path[0][0]) - date.fromisoformat(t + "-01")).days
        if not 115 <= lag <= 190:
            raise ValueError("Check earliest release " + t)
        yield t, d["feed"], [
            row(
                k,
                label,
                path[n][1],
                label + " · " + path[n][0] + ". Quarter starts " + t + ".",
                profile=path,
            )
            for k, label, n in [
                ("first", "First published growth", 0),
                ("latest", "Most recent published growth", -1),
            ]
        ]


def words(d, fetch):
    lines = json.loads(fetch("words", d["feed"]))
    lookup = {}
    for item in lines:
        if item["type"] != "NGRAM" or len(item["timeseries"]) != 223:
            raise ValueError("Review Google corpus")
        unique(lookup, item["ngram"], item["timeseries"])
    if sorted(lookup) != sorted(d["words"]):
        raise ValueError("Missing English term")
    for i, y in enumerate(range(1800, 2023)):
        yield f"{y}-01", d["feed"], [
            row(
                term.lower(),
                term + " in English books",
                round(1e6 * values[i], 7),
                "Exact spelling and case. Unsmoothed frequency per million one-word tokens.",
            )
            for term, values in lookup.items()
        ]


def radio(d, fetch):
    # Use the 20 UTC measurement. Report coverage and reject sparse months.
    lines = fetch("flux", d["feed"]).decode().splitlines()
    if lines[0].split()[4:6] != ["fluxobsflux", "fluxadjflux"]:
        raise ValueError("Review solar columns")
    months = defaultdict(dict)
    for line in lines[2:]:
        day, h, _, _, _, v, *_ = line.split()
        t = datetime.strptime(day, "%Y%m%d").date()
        if h != "200000" or t.year < 2005 or t.strftime("%Y-%m") >= now()[:7]:
            continue
        v = float(v)
        if not 0 < v < 1000:
            raise ValueError("Check radio flux")
        months[t.strftime("%Y-%m")].setdefault(t.day, []).append(v)
    for t, days in sorted(months.items()):
        if len(days) < 20:
            continue
        yield t, d["feed"], [
            row(
                "flux",
                "Solar radio signal at 10.7 cm",
                round(mean(mean(v) for v in days.values()), 2),
                f"Mean of {len(days)} daily values in the 20:00 UTC slot.",
            )
        ]


def snow(d, fetch):
    record = json.loads(fetch("bc", d["feed"]))["result"]
    if (
        record["id"] != d["dataset"]
        or record["license_title"] != "Open Government Licence - British Columbia"
    ):
        raise ValueError("Review BC terms")
    (url,) = [r["url"] for r in record["resources"] if r["format"].lower() == "csv"]
    if not url.startswith("https://www.env.gov.bc.ca/"):
        raise ValueError("Review BC download")
    lines = csv.reader(io.StringIO(fetch("snow", url).decode("latin1")))
    if [h.strip() for h in next(lines)][4:6] != ["Snow Depth cm", "Water Equiv. mm"]:
        raise ValueError("Review snow units")
    years = defaultdict(dict)
    for cells in lines:
        name, code, elevation, t, depth, water, *_ = map(str.strip, cells)
        if code not in d["stations"] or cells[-1].strip() != "01-Apr" or not water:
            continue
        day = datetime.strptime(t, "%Y/%m/%d").date()
        v = float(water)
        if not 0 <= v < 8000:
            raise ValueError("Check snow water sentinel")
        unique(
            years[day.year],
            code,
            row(
                code,
                d["stations"][code] + " · water held in snow",
                v,
                f"{name} · {day} · {elevation} m elevation. April survey. "
                + (depth + " cm of snow." if depth else ""),
            ),
        )
    for y, rows in years.items():
        yield f"{y}-01", url, list(rows.values())


READERS = {
    "gdprevisions": gdp,
    "wordhistory": words,
    "solarradio": radio,
    "bcsnow": snow,
}


def webweight(d, fetch):
    data = defaultdict(lambda: defaultdict(dict))
    for metric in ["bytesTotal", "reqTotal", "bytesJs", "bytesImg"]:
        raw = fetch(metric, d["feed"] + metric + ".json")
        if raw.startswith(b"\x1f\x8b"):
            raw = gzip.decompress(raw)
        for r in json.loads(raw):
            t = date.fromisoformat(r["date"].replace("_", "-")).isoformat()
            if r["client"] not in ("desktop", "mobile"):
                continue
            v = [r["p10"], r["p50"], r["p90"]]
            if not all(math.isfinite(n) and n >= 0 for n in v) or v != sorted(v):
                raise ValueError("Check HTTP Archive percentiles")
            unique(data[t][r["client"]], metric, v)
    for t, clients in sorted(data.items()):
        rows = []
        for client, metrics in clients.items():
            if len(metrics) != 4:
                continue
            for k, label, unit in [
                ("bytesTotal", "Total transfer", "KB"),
                ("reqTotal", "Requests", "requests"),
                ("bytesJs", "JavaScript transfer", "KB"),
                ("bytesImg", "Image transfer", "KB"),
            ]:
                key = k.lower() + "-" + client
                rows.append(
                    row(
                        key,
                        label + " · " + client,
                        metrics[k][1],
                        "Median across tested pages on " + t + ".",
                        unit=unit,
                        profile=metrics,
                        source=d["feed"] + k + ".json",
                    )
                )
        if rows:
            yield t, d["url"], rows


def papers(d, fetch):
    years = defaultdict(list)
    for key, term in d["queries"].items():
        url = (
            d["feed"]
            + "?"
            + urlencode(
                dict(
                    filter="authorships.institutions.country_code:CA,title.search:"
                    + term
                    + ",from_publication_date:1990-01-01",
                    group_by="publication_year",
                    per_page=100,
                )
            )
        )
        data = json.loads(fetch(key, url))
        if data["meta"]["groups_count"] > len(data["group_by"]):
            raise ValueError("Incomplete OpenAlex groups")
        for x in data["group_by"]:
            y = int(x["key"])
            if y >= int(now()[:4]) or y < 1990:
                continue
            years[y].append(
                row(
                    key,
                    "Canadian research titles matching “" + term + "”",
                    int(x["count"]),
                    "OpenAlex title search · "
                    + term
                    + " · at least one Canadian institution.",
                    source=url,
                )
            )
    for y, rows in sorted(years.items()):
        yield f"{y}-01", d["url"], rows


def telescope(d, fetch):
    base = date(1858, 11, 17)
    out = {}
    for first in d["weeks"]:
        start = (date.fromisoformat(first) - base).days
        query = (
            "SELECT TOP 25000 o.instrument_name,o.observationID,p.time_bounds_lower FROM caom2.Observation AS o JOIN caom2.Plane AS p ON o.obsID=p.obsID WHERE o.collection='CFHT' AND o.intent='science' AND p.calibrationLevel=1 AND p.time_bounds_lower >= "
            + str(start)
            + " AND p.time_bounds_lower < "
            + str(start + 7)
        )
        url = d["feed"] + quote(query)
        records = list(csv.DictReader(io.StringIO(fetch(first, url).decode())))
        if not 0 < len(records) < 25000:
            raise ValueError("Empty or capped telescope week " + first)
        obs = {}
        for r in records:
            t = float(r["time_bounds_lower"])
            if not start <= t < start + 7 or not r["observationID"]:
                raise ValueError("Check observation time")
            key = r["observationID"]
            if key not in obs or t < obs[key][0]:
                obs[key] = (t, r["instrument_name"] or "Unknown")
        bins = [{} for _ in range(168)]
        for key, (t, name) in sorted(obs.items()):
            bins[int((t - start) * 24)].setdefault(name, []).append(key)
        out[first] = dict(bins=bins, url=url, count=len(obs))
    return out, len(out)


def sample_raster(raw, bbox):
    from PIL import Image

    with Image.open(io.BytesIO(raw)) as im:
        if im.format != "TIFF" or im.size != (96, 96) or im.mode not in ("L", "P"):
            raise ValueError("Expected 96 by 96 class raster")
        x, y, a, b = bbox
        tx, ty = im.tag_v2[33922][3:5]
        sx, sy = im.tag_v2[33550][:2]
        if (
            max(abs(tx - x), abs(ty - b), abs(tx + 96 * sx - a), abs(ty - 96 * sy - y))
            > 0.000001
        ):
            raise ValueError("Map bounds changed")
        return list(im.tobytes())


def crops(d, fetch):
    import base64

    package = json.loads(fetch("catalogue", d["feed"]))["result"]
    if package["license_title"] != "Open Government Licence - Canada":
        raise ValueError("Check map licence")
    resources = package["resources"]
    (legend,) = [
        x["url"]
        for x in resources
        if x["url"].endswith(
            "aci_crop_classifications_iac_classifications_des_cultures.csv"
        )
    ]
    if not legend.startswith("https://agriculture.canada.ca/"):
        raise ValueError("Check legend URL")
    colours = {0: ["No class", "#aaaaaa"], 255: ["No class", "#aaaaaa"]}
    for r in csv.DictReader(io.StringIO(fetch("classes", legend).decode("latin1"))):
        if not re.fullmatch("[A-Fa-f0-9]{6}", r["RGB HEX"]):
            raise ValueError("Check crop palette")
        colours[int(r["Code"])] = [r["Label"], "#" + r["RGB HEX"]]
    # The catalogue's English 2024 link currently repeats 2023. Use the
    # year in the official service directory and check each returned extent.
    root = "https://agriculture.canada.ca/imagery-images/rest/services/"
    services = json.loads(fetch("services", root + "annual_crop_inventory?f=json"))[
        "services"
    ]
    urls = {
        int(r["name"].split("/")[-1]): root + r["name"] + "/ImageServer"
        for r in services
        if r["type"] == "ImageServer"
        and re.fullmatch("annual_crop_inventory/[0-9]{4}", r["name"])
    }
    if set(range(d["first_year"], max(urls) + 1)) - urls.keys():
        raise ValueError("Missing map year")
    for year, base in sorted(urls.items()):
        if year < d["first_year"]:
            continue
        rows = []
        for k, (name, bbox, code) in d["areas"].items():
            url = (
                base
                + "/exportImage?"
                + urlencode(
                    dict(
                        bbox=",".join(map(str, bbox)),
                        bboxSR=4326,
                        size="96,96",
                        imageSR=4326,
                        format="tiff",
                        interpolation="RSP_NearestNeighbor",
                        renderingRule='{"rasterFunction":"None"}',
                        f="image",
                    )
                )
            )
            grid = sample_raster(fetch(k + str(year), url), bbox)
            if len(set(grid)) < 3 or set(grid) - colours.keys():
                raise ValueError(
                    "Check crop classes " + str(set(grid) - colours.keys())
                )
            n = grid.count(code)
            rows.append(
                row(
                    k,
                    name + " · " + colours[code][0],
                    round(n * 100 / len(grid), 2),
                    f"{n:,} of {len(grid):,} sample points were mapped as {colours[code][0]}.",
                    source=url,
                    profile=dict(
                        name=name,
                        bounds=bbox,
                        code=code,
                        classes={
                            str(i): colours[i] for i in sorted(set(grid) | {code})
                        },
                        grid=base64.b64encode(bytes(grid)).decode(),
                        legend=legend,
                    ),
                )
            )
        yield f"{year}-01", base + "?f=json", rows


SNAP["telescopeweek"] = telescope
READERS.update(webweight=webweight, papertitles=papers, cropmaps=crops)


def straddles(pair):
    low, high = pair[:2]
    return None if low is None or high is None else low < 0 < high


def freezing(d, fetch):
    years = defaultdict(list)
    for station, (name, start, end) in d["stations"].items():
        last = end or int(now()[:4]) - 1

        def url(a, b):
            return (
                d["feed"]
                + "?"
                + urlencode(
                    dict(
                        f="json",
                        limit=4000,
                        CLIMATE_IDENTIFIER=station,
                        datetime=f"{a}-01-01/{b}-12-31",
                        properties="CLIMATE_IDENTIFIER,STATION_NAME,LOCAL_DATE,MIN_TEMPERATURE,MAX_TEMPERATURE,MIN_TEMPERATURE_FLAG,MAX_TEMPERATURE_FLAG",
                    )
                )
            )

        for a in range(start, last + 1, 10):
            b = min(last, a + 9)
            block = json.loads(fetch(station + "-" + str(a), url(a, b)))
            if block["numberMatched"] != len(block["features"]):
                raise ValueError("Incomplete daily response")
            days = {}
            for f in block["features"]:
                r = f["properties"]
                day = date.fromisoformat(r["LOCAL_DATE"][:10])
                if r["CLIMATE_IDENTIFIER"] != station or not a <= day.year <= b:
                    raise ValueError("Wrong station or date")
                lo, hi = r["MIN_TEMPERATURE"], r["MAX_TEMPERATURE"]
                if any(x is not None and not -80 <= x <= 60 for x in [lo, hi]) or (
                    lo is not None and hi is not None and lo > hi
                ):
                    raise ValueError("Check daily temperatures")
                unique(
                    days,
                    day,
                    [lo, hi, r["MIN_TEMPERATURE_FLAG"], r["MAX_TEMPERATURE_FLAG"]],
                )
            for y in range(a, b + 1):
                values = [
                    days.get(date(y, 1, 1) + timedelta(days=i), [None] * 4)
                    for i in range(365 + calendar.isleap(y))
                ]
                results = [straddles(v) for v in values]
                n = len(results) - results.count(None)
                if n < 350:
                    continue
                years[y].append(
                    row(
                        station,
                        name + " · " + station,
                        results.count(True),
                        f"{n} of {len(values)} station days have both readings.",
                        source=url(y, y),
                        profile=values,
                    )
                )
    for y, rows in sorted(years.items()):
        yield f"{y}-01", d["url"], rows


READERS["freezing"] = freezing
