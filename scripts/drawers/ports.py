from drawers import *


def collect_source(meta, seed, index, errors):
    url = "https://coolcode.ca/ix-ledger/data/vanix-history.json"
    b = (seed / "ports").read_bytes() if seed else get(url)
    d = json.loads(b)
    if (
        d["source"] != meta["url"]
        or not d["years"]
        or any(len(r["annual"]) != len(d["years"]) for r in d["rates"])
    ):
        raise ValueError("Review the VANIX schedule")
    for i, y in enumerate(d["years"]):
        rows = [
            row(
                r["label"],
                "VANIX · " + r["label"],
                r["annual"][i],
                "Annual price in the schedule starting " + str(y),
            )
            for r in d["rates"]
        ]
        yield str(y) + "-01", url, rows, now(), sha(b)
