from drawers import *
import csv, io


def collect(seed, index, errors):
    resources = (
        read(seed / "cbcland")["result"]["resources"]
        if seed
        else package("fa25ff2c-be2f-41a5-97d9-6d34afa74754")
    )
    url = next(x["url"] for x in resources if x["format"] == "CSV")
    raw = (seed / "cbcland0").read_bytes() if seed else get(url)
    rows = []
    periods = set()
    for x in csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))):
        periods.add(
            datetime.strptime(x["Year"] + x["Month"][:3], "%Y%b").strftime("%Y-%m")
        )
        rows.append(
            row(
                x["Identifier"],
                x["Address"] + " · " + x["City"] + ", " + x["Prov"],
                float(x["Area"]) if x["Area"] else None,
                x["Tenure"] + " · " + x["Identifier"],
                unit=x["UOM"],
                tenure=x["Tenure"],
                city=x["City"],
            )
        )
    if len(periods) != 1 or len(rows) < 500:
        raise ValueError("Review inventory scope")
    yield periods.pop(), url, rows, mtime(seed / "cbcland0") if seed else now()
