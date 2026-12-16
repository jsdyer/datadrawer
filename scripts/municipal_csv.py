"""Validate the municipal CSV exports used by the six Socrata histories."""
import csv
import io
import json
import re

EXPORT = re.compile(
    r"(https://data\.(?:novascotia\.ca|calgary\.ca|seattle\.gov))"
    r"/api/v3/views/([a-z0-9]{4}-[a-z0-9]{4})/export\.csv"
)
GROUPED = re.compile(r"-?\d{1,3}(?:,\d{3})+(?:\.\d+)?")


def previous_download(url):
    match = EXPORT.fullmatch(url)
    if match:
        host, key = match.groups()
        return f"{host}/api/views/{key}/rows.csv?accessType=DOWNLOAD"


def download(url, fetch):
    host, key = EXPORT.fullmatch(url).groups()
    count, = json.loads(fetch(f"{host}/resource/{key}.json?$select=count(*)"))
    expected = int(count["count"])
    return validated_csv(fetch(url), expected)


def validated_csv(raw, expected=None):
    table = csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
    headings = next(table, [])
    if not headings or not all(headings) or len(set(headings)) != len(headings):
        raise ValueError("Missing or duplicate municipal columns")
    # Version 3 inserts thousands separators into some measures. Numeric
    # columns alone may be converted, and only in a recognized format.
    labels = {"Station", "Month", "Year", "YEAR", "Date", "COUNTY", "COUNTIES", "Prediction"}
    measures = [i for i, heading in enumerate(headings) if heading not in labels]
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(headings)
    count = 0
    for cells in table:
        if len(cells) != len(headings):
            raise ValueError("Incomplete municipal row")
        for i in measures:
            if GROUPED.fullmatch(cells[i]):
                cells[i] = cells[i].replace(",", "")
        writer.writerow(cells)
        count += 1
    if not count or (expected is not None and count != expected):
        raise ValueError("Municipal CSV count differs from the publisher")
    return output.getvalue().encode()
