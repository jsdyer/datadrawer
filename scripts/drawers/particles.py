"""BC provisional hourly observations. Use completed fixed PST days only."""

from drawers import *
import collections, csv, io, math


def daily(raw):
    stations = collections.defaultdict(dict)
    last = ""
    for r in csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))):
        if r["UNITS"] != "ug/m3" or r["PARAMETER"] != "PM25":
            raise ValueError("Unexpected station units")
        t = datetime.strptime(r["DATE_PST"], "%Y-%m-%d %H:%M")
        day = t.date().isoformat()
        last = max(last, day)
        if not r["REPORTED_VALUE"].strip():
            continue
        v = float(r["REPORTED_VALUE"])
        if not math.isfinite(v):
            raise ValueError("Invalid reading")
        key = (day, r["EMS_ID"], r["STATION_NAME"])
        if t.hour in stations[key] and stations[key][t.hour] != v:
            raise ValueError("Ambiguous station hour")
        stations[key][t.hour] = v
    dates = collections.defaultdict(list)
    for (day, code, name), hours in stations.items():
        if day == last or len(hours) < 18:
            continue
        dates[day].append(
            row(
                code,
                name,
                round(sum(hours.values()) / len(hours), 2),
                f"{len(hours)} reported hours · {code} · provisional",
            )
        )
    if not dates:
        raise ValueError("No complete station days")
    return dates


def collect_source(meta, seed, index, errors):
    url = meta["feed"]
    raw = (seed / "pm").read_bytes() if seed else get(url)
    stamp = mtime(seed / "pm") if seed else now()
    dates = daily(raw)
    # The oldest day of a rolling file can be truncated. Never replace it.
    for day in sorted(dates)[1:]:
        yield day, url, dates[day], stamp, sha(
            dump(sorted(dates[day], key=lambda r: r["id"]))
        )
