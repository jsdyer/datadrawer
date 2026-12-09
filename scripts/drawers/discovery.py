"""Chartable observations. Keep upstream identifiers, units and missing values."""

from drawers import row
from datetime import datetime, timezone
import calendar, csv, io, json, zipfile


def read(meta, fetch):
    k = meta["id"]
    data = fetch(k, meta["feed"])
    if k == "pantry":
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
