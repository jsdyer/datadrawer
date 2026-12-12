"""Monthly counts of public Landsat scene footprints at two Canadian airports."""
import argparse
import json
import os
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from archive import DATA, read, save
from earth_pictures import latest_summer, refresh

FOLDER = DATA / "landsatscenes"
ASSET = "projects/earthengine-public/assets/LANDSAT/LC08/C02/T1_L2"
URL = "https://earthengine.googleapis.com/v1alpha/" + ASSET + ":listImages"


def months(start, end):
    year, month = start.year, start.month
    while (year, month) < (end.year, end.month):
        yield f"{year:04d}-{month:02d}"
        year, month = year + (month == 12), month % 12 + 1


def count_at(point, start, end, fetch):
    counts = dict.fromkeys(months(start, end), 0)
    params = {"startTime": start.isoformat() + "T00:00:00Z", "endTime": end.isoformat() + "T00:00:00Z",
              "region": json.dumps({"type": "Point", "coordinates": point}), "pageSize": 500,
              "fields": "images(name,startTime),nextPageToken"}
    images, tokens = set(), set()
    while True:
        data = fetch(params)
        for item in data.get("images", []):
            name = item["name"]
            month = item["startTime"][:7]
            if not name.startswith(ASSET + "/") or name in images or month not in counts:
                raise ValueError("Unexpected Landsat asset, date or duplicate across pages")
            images.add(name)
            counts[month] += 1
        token = data.get("nextPageToken")
        if not token:
            break
        if token in tokens:
            raise ValueError("Earth Engine repeated a page token")
        params["pageToken"] = token
        tokens.add(token)
    if not images:
        raise ValueError("Earth Engine returned no scenes across the entire monitoring period")
    return counts


def request_page(params):
    req = Request(URL + "?" + urlencode(params), headers={
        "Authorization": "Bearer " + os.environ["EE_TOKEN"], "X-Goog-User-Project": os.environ["EE_PROJECT"]})
    try:
        with urlopen(req, timeout=30) as response:
            return json.load(response)
    except HTTPError as exc:
        raise RuntimeError(f"Earth Engine image listing returned HTTP {exc.code}") from None


def current(data, now):
    return (data and data.get("end_exclusive") == now.date().replace(day=1).isoformat()
            and now - datetime.fromisoformat(data["checked"]) < timedelta(days=14))


def collect(meta, fetch):
    from drawers.provider_series import reading
    data = read(FOLDER / "counts.json")
    if not current(data, datetime.now(timezone.utc)):
        raise ValueError("A fresh, complete Earth Engine capture is required")
    for key in meta["labels"]:
        for month, count in data["places"][key].items():
            if type(count) is not int or count < 0:
                raise ValueError("Invalid Landsat scene count")
            yield month, reading(meta, key, count, "USGS Landsat 8 Collection 2 Tier 1 Level-2 · all cloud cover")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--due", action="store_true")
    args = parser.parse_args()
    now = datetime.now(timezone.utc)
    if args.due:
        pictures = read(FOLDER / "imagery/index.json", {})
        fresh = pictures.get("summer") == latest_summer(now.date()) and current(read(FOLDER / "counts.json"), now)
        print("due=" + ("false" if fresh else "true"))
        return
    meta = read(FOLDER / "about.json")
    end = now.date().replace(day=1)
    start = date(meta["start_year"], 1, 1)
    places = {key: count_at(point, start, end, request_page) for key, point in meta["points"].items()}
    refresh(FOLDER, meta["points"], ASSET, now.date(), request_page)
    save(FOLDER / "counts.json", dict(checked=now.isoformat(timespec="seconds"), end_exclusive=end.isoformat(), places=places))
    print(f"Read complete Landsat coverage for {len(places)} points through {max(next(iter(places.values())))}")


if __name__ == "__main__":
    main()
