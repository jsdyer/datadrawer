"""Assemble aligned views from the same verified editions as the chart wall."""
from archive import read, save
import math
import re

TOPICS = {"prices": "pricepace", "rates": "andesrates", "births": "nordicbirths"}


def series(base, topic):
    meta = read(base / "about.json")
    index = read(base / "index.json")
    latest = index["latest"]
    places = {}
    for name in sorted({item["file"] for item in latest.values()}):
        for edition in read(base / name):
            month = edition["period"]
            if latest.get(month, {}).get("hash") != edition["hash"]:
                continue
            if not re.fullmatch(r"\d{4}-(0[1-9]|1[012])", month):
                raise ValueError("Expected year-month")
            for r in edition["rows"]:
                code, value = r["id"], r["value"]
                if value is None:
                    continue
                values = places.setdefault(code, {})
                if month in values or not math.isfinite(value):
                    raise ValueError(f"Invalid {code} in {month}")
                point = [value]
                if topic == "births":
                    point.extend([r["births"], r["days"]])
                if topic == "rates":
                    point.append(r["as_of"])
                values[month] = point
    if {m for dates in places.values() for m in dates} != latest.keys():
        raise ValueError(f"Missing current edition for {topic}")
    return dict(places=places, checked=index["checked"], labels=meta["labels"],
                notes=meta["notes"], sources=meta["sources"], id=meta["id"], credit=meta["attribution"])


def generate(stage):
    for topic, key in TOPICS.items():
        save(stage / "world" / (topic + ".json"), series(stage / "data" / key, topic))
