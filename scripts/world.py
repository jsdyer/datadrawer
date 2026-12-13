"""Build pairable views from the same verified editions as the chart wall."""
from archive import read, save
import math
import re

TOPICS = {"prices": "pricepace", "rates": "andesrates", "births": "nordicbirths",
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
                if topic == "cars":
                    point.extend([r["count"], r["total"]])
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
                notes=meta["notes"], sources=sources, id=meta["id"], credit=meta["attribution"])


def assemble(data, topic):
    doc = series(data / TOPICS[topic], topic)
    extras = [series(data / k, topic) for k in ("brazilprices", "argprices", "asiaprices")] if topic == "prices" else []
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
    return doc


def generate(stage):
    for topic in TOPICS:
        save(stage / "world" / (topic + ".json"), assemble(stage / "data", topic))
