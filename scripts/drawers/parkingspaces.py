from drawers import *

url = "https://fn-dbpkdta-g5is5uz3rgyo2.azurewebsites.net/api/GetParkadesData?"


def rows(records):
    out = []
    for x in records:
        # A counter can be out of range even when the city marks it valid.
        # Keep the other parkades, and distinguish a missing reading from zero.
        empty, total = x.get("empty"), x.get("total")
        valid = (
            x["valid"] is True
            and type(empty) is int
            and type(total) is int
            and 0 <= empty <= total
        )
        out.append(
            row(
                x["lotID"],
                x["name"],
                empty if valid else None,
                x["address"]
                + " · "
                + (str(total) + " total" if valid else "Reading unavailable"),
                capacity=total if valid else None,
            )
        )
    return out


def collect(seed, index, errors):
    if seed:
        for f in sorted(seed.glob("park-*")):
            t = mtime(f)
            yield t, url, rows(read(f)), t
    data = json.loads(get(url))
    values = rows(data)
    if not any(item["value"] is not None for item in values):
        raise ValueError("No valid parking readings")
    t = now()
    yield t, url, values, t
