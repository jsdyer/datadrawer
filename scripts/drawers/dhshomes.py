"""Survey-level household percentages. Collect aggregate estimates only."""
import json
import math
import re
from collections import defaultdict
from drawers import get, now, row, read, save, DATA

RESIDENCE = {1000: (0, "Total"), 3001: (1, "Urban"), 3002: (2, "Rural")}


def pages(load):
    page, total, last, seen = 1, None, None, set()
    while True:
        doc = load(page)
        count = int(doc["RecordCount"])
        if (total is not None and total != count) or int(doc["Page"]) != page:
            raise ValueError("DHS page or observation count changed during capture")
        if len(doc["Data"]) != int(doc["RecordsReturned"]) or not doc["Data"]:
            raise ValueError("Incomplete DHS response")
        if last is not None and last != int(doc["TotalPages"]):
            raise ValueError("DHS total page count changed")
        total, last = count, int(doc["TotalPages"])
        for item in doc["Data"]:
            code = item["DataId"]
            if code in seen:
                raise ValueError("Repeated DHS observation")
            seen.add(code)
            if item["CharacteristicId"] in RESIDENCE:
                yield item
        if page == int(doc["TotalPages"]):
            break
        page += 1
        if page > total or len(seen) >= total:
            raise ValueError("DHS pagination changed")
    if len(seen) != total:
        raise ValueError("Incomplete DHS pages")


def records(items, meta):
    groups = {}
    mapping = {v:k for k,v in meta["indicators"].items()}
    for x in items:
        country, survey = x["DHS_CountryCode"], x["SurveyId"]
        key = (country, int(x["SurveyYear"]), mapping[x["IndicatorId"]])
        column, label = RESIDENCE[x["CharacteristicId"]]
        if (not re.fullmatch("[A-Z]{2}", country) or x["SurveyType"] != "DHS"
                or x["CharacteristicLabel"] != label or not x["CountryName"]):
            raise ValueError("DHS survey type, area or label changed")
        cell = groups.setdefault(key, (survey, x["CountryName"], x["SurveyYearLabel"], {}))
        if cell[:3] != (survey, x["CountryName"], x["SurveyYearLabel"]) or column in cell[3]:
            raise ValueError("Conflicting DHS estimate")
        v = x["Value"]
        if isinstance(v, bool) or not isinstance(v, (float, int)) or not math.isfinite(v) or not 0 <= v <= 100:
            raise ValueError("Invalid household percentage")
        cell[3][column] = v

    for (place, year, metric), (survey, name, label, vals) in sorted(groups.items()):
        if 0 not in vals:
            raise ValueError("DHS survey missing total")
        topic = meta["indicator_labels"][metric]
        source = (meta["url"] + "rest/dhs/data?surveyIds=" + survey + "&indicatorIds=" +
                  meta["indicators"][metric] + "&breakdown=all&f=json")
        detail = " · ".join([label, survey] + [f"{x} {vals[i]:g}%" for i,x in
                           [(1,"Urban"), (2,"Rural")] if i in vals])
        yield f"{year}-01", row(place + "-" + metric, name + " · " + topic, vals[0], detail,
                                 country=place, country_name=name, survey=survey, label=label,
                                 metric=metric, urban=vals.get(1), rural=vals.get(2), source=source)


def collect_source(meta, seed, index, errors):
    def load(page):
        if seed:
            return read(seed / f"dhsdata{page}")
        return json.loads(get(meta["feed"] + "&page=" + str(page)))
    stamp = now()
    values = defaultdict(list)
    for period, result in records(pages(load), meta):
        values[period].append(result)
    if len({r["country"] for group in values.values() for r in group}) < 65:
        raise ValueError("Incomplete set of countries")
    # A removed survey could be hidden by another country reporting the same year.
    seen = {}
    for period, ref in index.get("latest", {}).items():
        if ref["file"] not in seen:
            seen[ref["file"]] = {d["hash"]:d["rows"] for d in read(DATA / meta["id"] / ref["file"])}
        old = seen[ref["file"]][ref["hash"]]
        if {r["id"] for r in old} - {r["id"] for r in values[period]}:
            raise ValueError(f"DHS series lost coverage for {period}")
    meta["attribution"] = re.sub(r"Accessed [0-9-]+", "Accessed " + stamp[5:10] + "-" + stamp[:4], meta["attribution"])
    for period, rows in sorted(values.items()):
        yield period, meta["url"], rows, stamp


def publish(stage):
    base = stage / "data/dhshomes"
    meta = read(stage / "data/status.json")["drawers"]["dhshomes"]
    index = read(base / "index.json")
    surveys = {}
    for filename in {ref["file"] for ref in index["latest"].values()}:
        for ed in read(base / filename):
            if index["latest"][ed["period"]]["hash"] != ed["hash"]:
                continue
            for r in ed["rows"]:
                s = surveys.setdefault(r["survey"], dict(id=r["survey"], country=r["country"],
                    name=r["country_name"], year=int(ed["period"][:4]), label=r["label"], values={}))
                s["values"][r["metric"]] = [r["value"], r["urban"], r["rural"]]
    save(stage / "households/data.json", dict(checked=index["checked"], credit=meta["attribution"],
         source=meta["url"], indicators=meta["indicator_labels"],
         surveys=sorted(surveys.values(), key=lambda s:(s["name"],s["year"]))))
