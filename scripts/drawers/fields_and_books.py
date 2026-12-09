"""Two public series with stable, explicit selectors in each drawer's about.json."""

import csv
import io
import json
import re
import zipfile
from urllib.parse import urlencode

from drawers import row


def crops(meta, raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as z, z.open("32100359.csv") as f:
        for item in csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig")):
            key = item["VECTOR"]
            if key not in meta["crops"]:
                continue
            crop = meta["crops"][key]
            year = item["REF_DATE"]
            if (
                item["GEO"],
                item["Harvest disposition"],
                item["Type of crop"],
                item["UOM"],
                item["SCALAR_FACTOR"],
            ) != (
                "Canada",
                "Seeded area (hectares)",
                crop,
                "Hectares",
                "units",
            ) or not re.fullmatch(
                r"[12]\d{3}", year
            ):
                raise ValueError("Check the definition of " + key)
            if not item["VALUE"]:
                continue
            flag = item["STATUS"].strip()
            yield year, row(
                key,
                "Canada · " + crop,
                int(item["VALUE"]),
                "Seeded area · " + key + (" · status " + flag if flag else ""),
            )


def books(meta, fetch):
    for key, (title, creator) in meta["books"].items():
        exact = dict(title=title, creator=creator, materialtype="EBOOK")
        params = {
            **exact,
            "$select": "checkoutyear,checkoutmonth,sum(checkouts) as total,count(*) as records",
            "$group": "checkoutyear,checkoutmonth",
            "$order": "checkoutyear,checkoutmonth",
            "$limit": 5000,
        }
        months = json.loads(fetch(key, meta["feed"] + "?" + urlencode(params)))
        if not months or len(months) >= 5000:
            raise ValueError("Empty or truncated Seattle history for " + key)
        for m in months:
            year, month, n = (
                int(m["checkoutyear"]),
                int(m["checkoutmonth"]),
                int(m["records"]),
            )
            if year < 2005 or not 1 <= month <= 12 or n < 1:
                raise ValueError("Unexpected Seattle checkout period or count")
            url = (
                meta["feed"]
                + "?"
                + urlencode(
                    dict(
                        **exact,
                        checkoutyear=year,
                        checkoutmonth=month,
                        **{"$limit": 5000},
                    )
                )
            )
            yield f"{year}-{month:02d}", row(
                key,
                title + " · " + creator,
                int(m["total"]),
                f"Sum of checkouts across {n} matching "
                + ("record" if n == 1 else "records")
                + " · EBOOK",
                source=url,
            )


def read(meta, fetch):
    if "crops" in meta:
        yield from crops(meta, fetch(meta["id"], meta["feed"]))
    else:
        yield from books(meta, fetch)
