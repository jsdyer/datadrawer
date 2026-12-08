from drawers import *
from collections import Counter

url = "https://api.ca.fury.ca/api/tbr/lastSessionResults"


def collect(seed, index, errors):
    x = json.loads(get(url)) if not seed else read(seed / "lastdrop")
    c = Counter(r["registrarName"] for r in x["domains"])
    if sum(c.values()) != int(x["numberOfDomainNames"]):
        raise ValueError("Incomplete session")
    yield x["releaseDate"][:10], url, [
        row(
            "all",
            "All listed registrars",
            sum(c.values()),
            str(len(c)) + " registrar names",
        )
    ] + [row("reg-" + n, n, v) for n, v in c.items()], (
        mtime(seed / "lastdrop") if seed else now()
    ), x[
        "releaseDate"
    ]
