"""Statistics Canada culture tables, Groundhog Day and NASA eclipse catalogues."""

import csv, io, re, zipfile
from collections import Counter, defaultdict
from decimal import Decimal
from bs4 import BeautifulSoup
from drawers import row

NAICS = "North American Industry Classification System (NAICS)"
COUNTS = {
    "Number of employees (weekly average)": "employees",
    "Number of stations": "stations",
    "Number of paid admissions (attendance)": "admissions",
    "Number of screens": "screens",
    "Paid admissions": "admissions",
    "Full-time employment": "people",
    "Part-time employment": "people",
    "Working proprietors and family workers": "people",
    "Number of theatres": "theatres",
}


def records(data):
    return csv.DictReader(io.StringIO(data.decode("utf-8-sig")))


def culture(k, table, data):
    fields = {
        "radio": [NAICS, "Operating and financial detail"],
        "tv": [NAICS, "Operating and financial detail"],
        "music": ["Musical recordings"],
        "tapes": ["Format of recordings"],
        "movies": ["Theatre operations"],
        "drivein": ["Type of venue", "Summary characteristics"],
    }[k]
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for x in records(z.read(table + ".csv")):
            t = x["REF_DATE"]
            if k == "drivein":
                a, b = t.split("/")
                if int(b) != int(a) + 1:
                    raise ValueError("Unexpected reporting year")
            names = [x["GEO"]] + [" ".join(x[f].split()) for f in fields]
            scale = x["SCALAR_FACTOR"].strip()
            mult = {"units": 1, "thousands": 1000, "millions": 1000000}[scale]
            if x["UOM"] == "Number":
                if names[-1] == "Number of seats and cars":
                    unit = {
                        "Movie theatres": "seats",
                        "Drive-ins": "car spaces",
                        "Total movie theatres and drive-ins": "seats and car spaces",
                    }[names[1]]
                else:
                    unit = COUNTS[names[-1]]
            else:
                unit = {"Dollars": "CAD", "Percent": "%"}[x["UOM"]]
            if names[-1] == "Average ticket prices":
                unit = "CAD per ticket"
            flags = {
                "F": "Too unreliable",
                "x": "Suppressed",
                "..": "Unavailable",
                "0s": "Rounded to zero",
                "E": "Use with caution",
            }
            flag = x["STATUS"]
            detail = [t, x["VECTOR"]]
            if flag:
                detail.append(flags.get(flag, flag))
            if x["SYMBOL"]:
                detail.append(x["SYMBOL"])
            value = (
                float(Decimal(x["VALUE"]) * mult)
                if x["VALUE"] and flag not in ("F", "x", "..", "...")
                else None
            )
            if k == "radio" and x["UOM"] == "Number" and scale != "units":
                detail.append(
                    "Count withheld. The source labels "
                    + (x["VALUE"] or "a blank count")
                    + " as "
                    + scale
                    + "."
                )
                value = None
            yield t[:4], row(
                x["VECTOR"], " · ".join(names), value, " · ".join(detail), unit=unit
            )


def groundhog(data):
    for x in records(data):
        prediction = x["Prediction"].strip()
        value = {"Shadow (Long Winter)": 1, "No Shadow (Early Spring)": 0}[prediction]
        yield x["Year"], row(
            "sam", "Shubenacadie Sam · Groundhog Day", value, prediction
        )


def eclipses(data, first, url):
    soup = BeautifulSoup(data, "html.parser")
    text = soup.get_text()
    found = defaultdict(list)
    seen = set()
    for line in text.splitlines():
        if not re.match(r"^\s*\d{5}\s+\d{4}\s+[A-Z][a-z]{2}\s+\d", line):
            continue
        cols = line.split()
        serial, year, month, day = cols[:4]
        kind = cols[8][0]
        if serial in seen or kind not in "PATH":
            raise ValueError("Check eclipse catalogue format")
        seen.add(serial)
        found[int(year)].append((kind, month + " " + day))
    # Check every class against NASA's own century totals. A partial download
    # must never turn an absent event into a false zero.
    summary = soup.find("table").get_text(" ", strip=True)
    expected = {
        c: int(re.search(label + r"\s+" + c + r"\s+(\d+)", summary).group(1))
        for c, label in zip("PATH", ["Partial", "Annular", "Total", "Hybrid"])
    }
    totals = Counter(c for events in found.values() for c, _ in events)
    if totals != Counter(expected) or set(found) != set(range(first, first + 100)):
        raise ValueError("NASA century totals or dates disagree")
    for year, events in sorted(found.items()):
        for code, label in zip(
            "*PATH", ["All", "Partial", "Annular", "Total", "Hybrid"]
        ):
            dates = [t + " (" + c + ")" for c, t in events if code in ("*", c)]
            yield str(year), row(
                code,
                label + " solar eclipses worldwide",
                len(dates),
                ", ".join(dates) or "None in the catalogue this year",
                source=url,
            )


def read(meta, fetch):
    k = meta["id"]
    if k == "eclipse":
        for first in meta["centuries"]:
            url = meta["feed"] + f"SE{first}-{first+99}.html"
            yield from eclipses(fetch(k + str(first), url), first, url)
    elif k == "sam":
        yield from groundhog(fetch(k, meta["feed"]))
    else:
        yield from culture(k, meta["table"], fetch(k, meta["feed"]))
