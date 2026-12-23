"""Build pairable views from the same verified editions as the chart wall."""
from archive import read, save
import math
import re

TOPICS = {"fisheries": "islandstats", "oil": "oilpace", "sales": "estsales", "banknotes": "banknotes", "municipal": "municipalshare", "prices": "pricepace", "rates": "andesrates", "births": "nordicbirths",
          "cars": "mycars", "mines": "drcmines", "policy": "sarbrates", "morocco": "morocco", "cape": "capedams"}


def series(base, topic):
    meta = read(base / "about.json")
    index = read(base / "index.json")
    latest = index["latest"]
    places, groups, periods = {}, {}, set()
    for name in sorted({item["file"] for item in latest.values()}):
        for edition in read(base / name):
            month = edition["period"]
            if latest.get(month, {}).get("hash") != edition["hash"]:
                continue
            if not re.fullmatch(r"\d{4}-(0[1-9]|1[012])", month):
                raise ValueError("Expected year-month")
            periods.add(month)
            for r in edition["rows"]:
                code, value = r["id"], r["value"]
                if value is None:
                    continue
                values = places.setdefault(code, {})
                if month in values or not math.isfinite(value):
                    raise ValueError(f"Invalid {code} in {month}")
                point = [value]
                if topic == "banknotes":
                    amounts = (None, None) if code.startswith("JP-") else (r["amount"], r["total"])
                    point.extend([*amounts, r["currency"], r["series"]])
                if topic == "municipal":
                    groups[code] = r["scope"]
                    point.extend([r["numerator"], r["denominator"], r["currency"], r["fiscal_end"],
                                  r["provisional"], r["basis"], r["published"]])
                if topic == "prices" and "vector" in r:
                    groups[code] = ("Canada · categories" if meta["vectors"][r["vector"]]["product"] != "All-items"
                                    else "Canada · provinces" if len(code) == 5 else "Canada · urban areas")
                    point.extend([r["prior"], r["current"], r["vector"]])
                if topic == "cars":
                    point.extend([r["count"], r["total"]])
                if topic == "sales":
                    point.extend([r["count"], r["total"], r["provisional"]])
                if topic == "fisheries":
                    point.extend([r["quantity"], r["quantity_unit"], r["model_year"]])
                if topic == "oil":
                    point.extend([r["quantity"], r["quantity_unit"], r["provisional"], r["monthly_volume"], r["days"]])
                if topic == "mines":
                    point.extend([r["quantity"], r["quantity_unit"], r.get("provisional", False)])
                if topic == "births":
                    point.extend([r["births"], r["days"]])
                if topic in ("rates", "policy"):
                    point.append(r["as_of"])
                if topic == "cape":
                    point.append(re.search(r"\d{4}-\d{2}-\d{2}", r["detail"])[0])
                if topic == "morocco":
                    groups[code] = r["group"]
                values[month] = point
    if periods != latest.keys() or set(places) != set(meta["labels"]):
        raise ValueError(f"Missing current edition or series for {topic}")
    sources = meta.get("sources") or [dict(service=meta["publisher"], source=meta["url"],
                                          terms=meta["terms"], licence=meta["licence"])]
    return dict(reference=meta.get("reference"), places=places, checked=index["checked"], labels=meta["labels"], groups=groups,
                notes=meta["notes"], sources=sources, id=meta["id"], credit=index.get("attribution") or meta["attribution"])


def assemble(data, topic):
    doc = series(data / TOPICS[topic], topic)
    extras = [series(data / k, topic) for k in ("localcpi", "brazilprices", "argprices", "asiaprices")] if topic == "prices" else []
    if topic == "prices":
        # Keep the legacy Canada/Germany chart intact. The larger table carries the
        # same Canadian series with three decades of earlier monthly observations.
        if "CAN" not in extras[0]["labels"]:
            raise ValueError("Missing Canadian CPI anchor")
        del doc["labels"]["CAN"], doc["places"]["CAN"]
        doc["sources"] = [s for s in doc["sources"] if s["service"].startswith("Destatis")]
    doc["origins"], doc["drawerFor"] = {}, {}
    for part in [doc, *extras]:
        key = part["id"]
        doc["origins"][key] = {k:part[k] for k in ("credit","notes","sources","checked")}
        for code in part["labels"]:
            if code in doc["drawerFor"]:
                raise ValueError("Key already in comparison")
            doc["drawerFor"][code] = key
        if part is not doc:
            doc["labels"].update(part["labels"])
            doc["places"].update(part["places"])
            doc["groups"].update(part["groups"])
    return doc


def generate(stage):
    for topic in TOPICS:
        save(stage / "world" / (topic + ".json"), assemble(stage / "data", topic))
