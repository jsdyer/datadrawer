"""Rebuild the five Monday profiles from the two reviewed IESO editions."""
import argparse
import csv
from datetime import datetime, timedelta, timezone
import hashlib
import io
from pathlib import Path
import xml.etree.ElementTree as ET
from zoneinfo import ZoneInfo

DEST = Path(__file__).resolve().parents[1] / "web/new-charts/eclipse/april.csv"
DEMAND = "aae5bcedb4c666caf5b98d0ef6603b1b9e355f8407e241d796f6763afce7dee1"
GENERATION = "16cfd15b7f5b1c01a4d8cb164d138cf7b26a709510af21d579e64f31bef0bd22"
EST = timezone(timedelta(hours=-5))
TORONTO = ZoneInfo("America/Toronto")
FIELDS = ("date_edt", "hour_start_edt", "ieso_date_est", "hour_ending_est",
          "grid_solar_mw", "ontario_demand_mw")


def source(path, expected):
    raw = Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError(f"Different report edition, review first: {path}")
    return raw


def slots():
    for day in range(1, 31):
        local = datetime(2024, 4, day, tzinfo=TORONTO)
        if local.weekday() != 0:
            continue
        for hour in range(24):
            start = (local + timedelta(hours=hour)).astimezone(EST)
            yield (start.date().isoformat(), start.hour + 1), (local.date().isoformat(), hour)


def extract(demand, generation):
    hours = dict(slots())
    loads, solar = {}, {}
    for row in csv.DictReader(s for s in demand.decode("utf-8-sig").splitlines() if not s.startswith("\\")):
        key = row["Date"], int(row["Hour"])
        if key in hours:
            if key in loads or int(row["Ontario Demand"]) <= 0:
                raise ValueError(f"Check Ontario demand {key}")
            loads[key] = int(row["Ontario Demand"])
    for day in ET.fromstring(generation).findall(".//{*}DailyData"):
        for record in day.findall("{*}HourlyData"):
            key = day.findtext("{*}Day"), int(record.findtext("{*}Hour"))
            if key not in hours:
                continue
            value, = record.findall("{*}FuelTotal[{*}Fuel='SOLAR']/{*}EnergyValue")
            if key in solar or value.findtext("{*}OutputQuality") != "0" or int(value.findtext("{*}Output")) < 0:
                raise ValueError(f"Check grid solar {key}")
            solar[key] = int(value.findtext("{*}Output"))
    if not hours.keys() == loads.keys() == solar.keys():
        raise ValueError("Missing hourly report")
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(FIELDS)
    for key, local in hours.items():
        writer.writerow((*local, *key, solar[key], loads[key]))
    return out.getvalue()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("demand")
    parser.add_argument("generation")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    rows = extract(source(args.demand, DEMAND), source(args.generation, GENERATION))
    if args.check:
        if rows != DEST.read_text(encoding="utf-8"):
            raise SystemExit("Published CSV differs")
    else:
        DEST.write_text(rows, encoding="utf-8")
