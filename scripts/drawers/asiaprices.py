"""Published twelve-month CPI changes. Each office has its own release date."""

import csv
import io
import json
import re

from drawers import DATA, get, now, row, read

JP = {"0703010601010030000": "JP", "0703010601010030010": "JP-CORE",
      "0703010601010030040": "JP-ENERGY"}
JP_DIMS = {"@unit": "001", "@stat": "00200573", "@regionCode": "00000",
           "@cycle": "1", "@regionRank": "2", "@isSeasonal": "1", "@isProvisional": "0"}
PH_GROUPS = {"0 - ALL ITEMS": "", "01 - FOOD AND NON-ALCOHOLIC BEVERAGES": "-FOOD",
             "01.1.1.12 - Rice": "-RICE"}
MONTHS = "January February March April May June July August September October November December".split()


def rate(raw):
    if not re.fullmatch(r"-?[0-9]+(?:\.[0-9]+)?", raw or "") or not (-100 < float(raw) < 10000):
        raise ValueError("Missing or invalid CPI rate")
    return float(raw)


def insert(series, code, month, raw):
    if not re.fullmatch(r"[0-9]{4}-(?:0[1-9]|1[0-2])", month):
        raise ValueError("Invalid CPI month")
    if month in series.setdefault(code, {}):
        raise ValueError(f"Duplicate CPI rate for {code} in {month}")
    series[code][month] = rate(raw)


def check(series, starts):
    if series.keys() != starts.keys() or len({max(values) for values in series.values()}) != 1:
        raise ValueError("Missing series or mismatched release dates")
    for code, first in starts.items():
        values = series[code]
        last = max(values)
        length = (int(last[:4]) - int(first[:4])) * 12 + int(last[5:]) - int(first[5:]) + 1
        if min(values) != first or len(values) != length:
            raise ValueError(f"Truncated or discontinuous series {code}")
    return series


def japan(doc):
    result = doc["GET_STATS"]
    data = result["STATISTICAL_DATA"]
    rows = data["DATA_INF"]["DATA_OBJ"]
    if result["RESULT"]["status"] != "0" or len(rows) != int(data["RESULT_INF"]["TOTAL_NUMBER"]):
        raise ValueError("Incomplete Statistics Dashboard response")
    series = {}
    for record in rows:
        v = record["VALUE"]
        if (not JP_DIMS.items() <= v.items() or v["@indicator"] not in JP
                or not re.fullmatch(r"[0-9]{6}00", v["@time"])):
            raise ValueError("Unexpected Japanese CPI dimension")
        insert(series, JP[v["@indicator"]], v["@time"][:4] + "-" + v["@time"][4:6], v["$"])
    return check(series, dict.fromkeys(JP.values(), "1971-01"))


def malaysia(data):
    records = csv.DictReader(io.StringIO(data.decode("utf-8-sig")), strict=True)
    if records.fieldnames != ["date", "division", "inflation_yoy", "inflation_mom"]:
        raise ValueError("Unexpected DOSM CPI columns")
    starts = {"MY": "1981-01"}
    for n in range(1, 14):
        first = 2011 if n == 12 else 2004 if n in (8, 10, 11, 13) else 1981
        starts[f"MY-{n:02}"] = f"{first}-01"
    series = {}
    for record in records:
        division = record["division"]
        code = "MY" if division == "overall" else "MY-" + division
        if code not in starts or not re.fullmatch(r"[0-9]{4}-(?:0[1-9]|1[0-2])-01", record["date"]):
            raise ValueError("Unexpected DOSM CPI series or date")
        month = record["date"][:7]
        if month < starts[code] and record["inflation_yoy"] == "":
            continue
        insert(series, code, month, record["inflation_yoy"])
    return check(series, starts)


def ph_request(info, key):
    """Read the current label/code pairs. The two PSA tables assign different IDs to rice."""
    prefix = "Year-on-Year Changes of the Consumer Price Index"
    if key == "phlow":
        prefix += " for Bottom 30% Income Households"
    prefix += " in Percent by Commodity Group (2018=100): January 2019 - "
    if not info["title"].startswith(prefix):
        raise ValueError("Unexpected OpenSTAT population, unit or measure")
    m, year = info["title"][len(prefix):].split()
    through = f"{int(year):04}-{MONTHS.index(m) + 1:02}"
    choices = {
        "Geolocation": {"PHILIPPINES": "national"},
        "Commodity Description": PH_GROUPS,
        "Year": {str(i): str(i) for i in range(2019, int(year) + 1)},
        "Period": {name[:3]: f"{i:02}" for i, name in enumerate(MONTHS, 1)},
    }
    if [v["code"] for v in info["variables"]] != list(choices):
        raise ValueError("OpenSTAT dimensions changed")
    query, codes = [], []
    for v in info["variables"]:
        wanted = choices[v["code"]]
        pairs = {a: wanted[b] for a, b in zip(v["values"], v["valueTexts"], strict=True) if b in wanted}
        if len(pairs) != len(wanted) or set(pairs.values()) != set(wanted.values()):
            raise ValueError("Missing or duplicate OpenSTAT labels")
        query.append(dict(code=v["code"], selection=dict(filter="item", values=list(pairs))))
        codes.append(pairs)
    return dict(query=query, response=dict(format="json")), codes, through


def philippines(info, data, key):
    query, codes, through = ph_request(info, key)
    if [v["code"] for v in data["columns"]] != [v["code"] for v in query["query"]] + [info["title"]]:
        raise ValueError("OpenSTAT columns changed")
    base = "PH" if key == "ph" else "PH-LOW"
    series = {}
    for record in data["data"]:
        _, suffix, year, month = [d[c] for d, c in zip(codes, record["key"], strict=True)]
        raw, = record["values"]
        period = year + "-" + month
        if period > through and raw == "..":
            continue  # Blank future months in the current calendar year.
        insert(series, base + suffix, period, raw)
    check(series, {base + suffix: "2019-01" for suffix in PH_GROUPS.values()})
    if max(series[base]) != through:
        raise ValueError("OpenSTAT data and publication month disagree")
    return series


def collect_source(meta, seed, index, errors):
    captured = now()
    series, sources = {}, {}
    for source in meta["sources"]:
        key, url = source["key"], source["url"]
        data = (seed / (key + (".csv" if key == "my" else ".json"))).read_bytes() if seed else get(url)
        if key == "jp":
            part = japan(json.loads(data))
        elif key == "hk":
            from drawers import hkstats
            part = hkstats.prices(data)
        elif key == "my":
            part = malaysia(data)
        else:
            info = json.loads(data)
            body, _, _ = ph_request(info, key)
            result = (seed / (key + "-data.json")).read_bytes() if seed else get(url, body=body)
            part = philippines(info, json.loads(result), key)
        for code in part:
            sources[code] = source
        series.update(part)
    if series.keys() != meta["labels"].keys():
        raise ValueError("CPI labels do not match the available series")
    # A complete month in one country need not be available in another yet.
    # Reject loss of a previously available national figure even if another
    # country still has data for that period.
    for bucket in {item["file"] for item in index["latest"].values()}:
        for edition in read(DATA / meta["id"] / bucket):
            period = edition["period"]
            if index["latest"][period]["hash"] != edition["hash"]:
                continue
            if any(period not in series[r["id"]] for r in edition["rows"]):
                raise ValueError(f"Missing previously collected CPI observations for {period}")
    indicators = {v: k for k, v in JP.items()}
    for period in sorted(set().union(*series.values())):
        rows = []
        for code, label in meta["labels"].items():
            if period not in series[code]:
                continue
            spec = sources[code]
            url = spec["source"]
            if code in indicators:
                url = re.sub(r"IndicatorCode=[^&]+", "IndicatorCode=" + indicators[code],
                             spec["url"]) + "&Time=" + period.replace("-", "") + "00"
            rows.append(row(code, label, series[code][period],
                            f"{period} · {spec['office']} · change over 12 months", source=url))
        yield period, sources[rows[0]["id"]]["source"], rows, captured
