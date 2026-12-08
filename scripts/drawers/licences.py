from drawers import *
from urllib.parse import urlencode
from collections import defaultdict, Counter


def collect(seed, index, errors):
    for legacy in [True, False]:
        slug = "business-licences" + ("-2013-to-2024" if legacy else "")
        fields = "folderyear,localarea,status"
        url = (
            "https://opendata.vancouver.ca/api/explore/v2.1/catalog/datasets/"
            + slug
            + "/exports/json?"
            + urlencode(
                dict(select=fields + ",count(*) as n", group_by=fields, limit=-1)
            )
        )
        groups = defaultdict(Counter)
        for x in (read(seed / slug) if seed else json.loads(get(url))):
            year = "20" + x["folderyear"]
            if (year < "2024") != legacy:
                continue
            for place in ["city", x["localarea"] or "Area unspecified"]:
                groups[year][place, x["status"]] += int(x["n"])
        if not groups:
            raise ValueError("Empty licence file")
        for y, counts in groups.items():
            rows = [
                row(
                    place + "|" + status,
                    ("Vancouver · all areas" if place == "city" else place)
                    + " · "
                    + status,
                    n,
                    "Legacy file" if legacy else "Current file",
                )
                for (place, status), n in counts.items()
            ]
            yield y + "-01", url, rows, mtime(seed / slug) if seed else now()
