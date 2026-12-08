from drawers import *

url = "https://fn-dbpkdta-g5is5uz3rgyo2.azurewebsites.net/api/GetParkadesData?"


def rows(records):
    out = []
    for x in records:
        valid = x["valid"] is True
        if valid and not 0 <= x["empty"] <= x["total"]:
            raise ValueError("Invalid parking capacity")
        out.append(
            row(
                x["lotID"],
                x["name"],
                x["empty"] if valid else None,
                x["address"]
                + " · "
                + (str(x["total"]) + " total" if valid else "Reading unavailable"),
                capacity=x["total"] if valid else None,
            )
        )
    return out


def collect(seed, index, errors):
    if seed:
        for f in sorted(seed.glob("park-*")):
            t = mtime(f)
            yield t, url, rows(read(f)), t
    data = json.loads(get(url))
    t = now()
    yield t, url, rows(data), t
