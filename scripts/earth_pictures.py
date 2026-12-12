"""Render a small, repeatable true-colour Landsat view for each airport."""
import json
import math
import os
import re
import struct
from datetime import date
from html import escape
from urllib.request import Request, urlopen

from archive import read, save

WIDTH, HEIGHT = 480, 320
SCALE = 60  # metres per display pixel near the centre


def latest_summer(today):
    return today.year if today >= date(today.year, 9, 1) else today.year - 1


def select_scene(point, collection, year, fetch):
    params = {"startTime": f"{year}-06-01T00:00:00Z", "endTime": f"{year}-09-01T00:00:00Z",
              "region": json.dumps({"type": "Point", "coordinates": point}), "view": "FULL",
              "fields": "images(name,startTime,properties),nextPageToken", "pageSize": 100}
    candidates = []
    while True:
        page = fetch(params)
        for item in page.get("images", []):
            name = item["name"]
            cloud = item.get("properties", {}).get("CLOUD_COVER")
            if (re.fullmatch(re.escape(collection) + r"/LC08_\d{6}_\d{8}", name)
                    and isinstance(cloud, (float, int)) and 0 <= cloud <= 100):
                candidates.append((cloud, item["startTime"][:10], name))
        if not page.get("nextPageToken"):
            break
        params["pageToken"] = page["nextPageToken"]
    if not candidates:
        raise ValueError(f"No summer scenes with cloud estimates for {year}")
    return min(candidates)


def get_image(name, point):
    lon, lat = point
    dy = SCALE / 111320
    dx = dy / math.cos(math.radians(lat))
    body = {"fileFormat": "PNG", "bandIds": ["SR_B4", "SR_B3", "SR_B2"],
            "grid": {"dimensions": {"width": WIDTH, "height": HEIGHT}, "crsCode": "EPSG:4326",
                     "affineTransform": {"scaleX": dx, "scaleY": -dy, "translateX": lon - WIDTH*dx/2,
                                         "translateY": lat + HEIGHT*dy/2}},
            "visualizationOptions": {"ranges": [{"min": 7273, "max": 18182}]}}
    req = Request("https://earthengine.googleapis.com/v1/" + name + ":getPixels", data=json.dumps(body).encode(),
                  headers={"Content-Type": "application/json", "Authorization": "Bearer " + os.environ["EE_TOKEN"],
                           "X-Goog-User-Project": os.environ["EE_PROJECT"]})
    with urlopen(req, timeout=50) as response:
        data = response.read(2_000_000)
    if not data.startswith(b"\x89PNG\r\n\x1a\n") or struct.unpack(">II", data[16:24]) != (WIDTH, HEIGHT):
        raise ValueError("Incomplete Landsat preview")
    return data


def refresh(folder, places, collection, today, fetch):
    directory = folder / "imagery"
    directory.mkdir(exist_ok=True)
    year = latest_summer(today)
    records = []
    for key, point in places.items():
        for season in (year-1, year):
            cloud, day, name = select_scene(point, collection, season, fetch)
            filename = f"{key}-{day}.png"
            output = directory / filename
            if not output.is_file():
                temp = output.with_suffix(".tmp")
                temp.write_bytes(get_image(name, point))
                temp.replace(output)
            records.append(dict(place=key, date=day, file=filename, scene=name.rsplit("/", 1)[1], cloud=cloud))
    save(directory / "index.json", {"summer": year, "records": records})


def gallery(stage, labels):
    index = read(stage / "data/landsatscenes/imagery/index.json")
    if not index:
        return ""
    sections = []
    for code, label in labels.items():
        figures = []
        for item in sorted((r for r in index["records"] if r["place"] == code), key=lambda r: r["date"]):
            path = "../data/landsatscenes/imagery/" + item["file"]
            figures.append(f'<figure><a href="{escape(path)}"><img loading="lazy" width="{WIDTH}" height="{HEIGHT}" '
                           f'alt="True-colour Landsat view centred on {escape(label)}, {escape(item["date"])}" src="{escape(path)}"></a>'
                           f'<figcaption>{escape(item["date"])} · {item["cloud"]:g}% cloud across the full scene<br>'
                           f'<small>{escape(item["scene"])}</small></figcaption></figure>')
        sections.append(f'<h4>{escape(label)}</h4><div class="sat-pair">{"".join(figures)}</div>')
    return ('<h3>Compare two summers from orbit</h3><p>Each image covers the same 29 × 19 km around the airport. '
            'North is up. For each summer we chose the Landsat 8 scene with the lowest reported cloud cover over the full scene.</p>'
            + "".join(sections) + '<p>Images courtesy of the U.S. Geological Survey, rendered using Google Earth Engine. '
              '<a href="https://developers.google.com/earth-engine/datasets/catalog/LANDSAT_LC08_C02_T1_L2">Landsat collection</a></p>')
