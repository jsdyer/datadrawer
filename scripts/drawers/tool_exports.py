"""Read documented CoolCode exports. Preserve the original publisher at row level."""

import json
import re
from urllib.parse import urlsplit
from drawers import row


def nonnegative(v):
    if type(v) is not int or v < 0:
        raise ValueError("Expected a nonnegative integer")
    return v


def source(url, domain):
    u = urlsplit(url)
    if (
        u.scheme != "https"
        or not u.hostname
        or u.username
        or not (u.hostname == domain or u.hostname.endswith("." + domain))
    ):
        raise ValueError("Unexpected publisher link")
    return url


def start(label, academic=False):
    year = int(label[:4])
    if label != (f"{year}/{year+1}" if academic else f"{year}-{str(year+1)[2:]}"):
        raise ValueError("Unexpected reporting year")
    return str(year)


def records(meta, fetch):
    k = meta["id"]
    d = json.loads(fetch(k, meta["feed"]))
    if k == "parkcounts":
        if len(d["sites"]) != d["count"] or set(d["years"]) != set(d["sources"]):
            raise ValueError("Incomplete park export")
        for site, years in d["sites"].items():
            for period, n in years.items():
                v = None if n in ("Blank", "TC", "UR") else nonnegative(n)
                yield start(period), row(
                    site,
                    site,
                    v,
                    "April–March "
                    + period
                    + " · "
                    + site
                    + (" · " + n if v is None else ""),
                    source=source(d["sources"][period], "open.canada.ca"),
                )
    elif k == "petlicences":
        # Membership can change as Toronto updates a ranking. Require the full
        # published depth for both species before accepting a new edition.
        years = {key[:4] for key in d}
        if set(d) != {y + "-" + animal for y in years for animal in ("cat", "dog")}:
            raise ValueError("Missing companion pet list")
        for key, group in d.items():
            if not re.fullmatch(r"\d{4}-(cat|dog)", key) or not group["rows"]:
                raise ValueError("Invalid animal or missing list")
            year, animal = key.split("-")
            if group["kind"] != ("historical" if int(year) < 2020 else "published"):
                raise ValueError("Review the pet list method")
            names = {r[0] for r in group["rows"]}
            if len(names) < 200 or len(names) != len(group["rows"]):
                raise ValueError("Incomplete or duplicate pet names")
            for name, n, rank in group["rows"]:
                if not name or "|" in name or not 1 <= nonnegative(rank) <= 200:
                    raise ValueError("Invalid pet name or rank")
                yield year, row(
                    animal + "|" + name,
                    name.title() + " · Toronto " + animal + "s",
                    nonnegative(n),
                    f"{year} · {animal} · {name} · rank {rank}",
                    source=source(
                        group["url"], "ckan0.cf.opendata.inter.prod-toronto.ca"
                    ),
                )
    elif k == "fees":
        for field, places in d["tuition"].items():
            for place, years in places.items():
                if "|" in field + place:
                    raise ValueError("Unexpected tuition key")
                for period, n in years.items():
                    note = period + (
                        " · preliminary" if period in d["preliminary"] else ""
                    )
                    yield start(period, True), row(
                        field + "|" + place,
                        place + " · " + field,
                        None if n == ".." else nonnegative(n),
                        note + " · " + place + " · " + field,
                        source=meta["url"],
                    )
    elif k == "grocer":
        for year, prices in d["periods"].items():
            if not re.fullmatch(r"\d{4}", year) or set(prices) != set(d["items"]):
                raise ValueError("Incomplete grocery year")
            for item, (tenths, url) in prices.items():
                name, size = d["items"][item]
                if size not in ("lb", "dozen") or not re.search(
                    r"#page=[1-9][0-9]*$", url
                ):
                    raise ValueError("Review package or page reference")
                unit = "Canadian cents per " + ("pound" if size == "lb" else size)
                yield year, row(
                    item,
                    name + " · Canada",
                    nonnegative(tenths) / 10,
                    f"{year} · {name} · {size} · {tenths} tenths of a cent",
                    unit=unit,
                    source=source(url, "publications.gc.ca"),
                )
    else:
        raise ValueError("Unknown tool export")
