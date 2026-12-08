from drawers import *
import gzip
from functools import lru_cache

base = "https://raw.githubusercontent.com/jsdyer/govtrackercensus/main/"


@lru_cache(maxsize=3)
def capture(path, seed, expected):
    # The three measures share an archive digest and the same visit time.
    raw = (
        (seed.parent / "govtrackercensus" / path).read_bytes()
        if seed
        else get(base + path)
    )
    data = gzip.decompress(raw)
    if sha(data) != expected:
        raise ValueError("Source digest mismatch")
    return json.loads(data)["records"]


def collect(seed, index, errors):
    yield from collect_source({}, seed, index, errors)


def collect_source(meta, seed, index, errors):
    metric = meta.get("metric", "request_count")
    if metric not in ("request_count", "cookie_count", "third_party_count"):
        raise ValueError("Unknown visit measure")
    fetch = lambda f: (
        (seed.parent / "govtrackercensus" / f).read_bytes() if seed else get(base + f)
    )
    history = json.loads(fetch("data/history.json"))
    if not history:
        raise ValueError("Empty browser archive")
    for item in history:
        t = item["captured_at"]
        if index["latest"].get(t, {}).get("revision") == item["sha256"]:
            continue
        rows = []
        for x in capture(item["file"], seed, item["sha256"]):
            ok = x["status"] == "ok"
            detail = (
                (
                    str(x["third_party_count"])
                    + " third-party domains · "
                    + str(x["cookie_count"])
                    + " cookies · "
                    + (", ".join(x["services"]) or "No labelled service")
                )
                if ok
                else "Incomplete visit"
            )
            if metric != "request_count":
                detail = (
                    (str(x["request_count"]) + " requests · " + detail)
                    if ok
                    else "Incomplete visit · " + x["status"]
                )
            rows.append(
                row(
                    x["id"],
                    x["title"] + " · " + x["jurisdiction"],
                    x[metric] if ok else None,
                    detail,
                    homepage=x["url"],
                    read_at=x["checked_at"],
                )
            )
        yield t, base + item["file"], rows, now(), item["sha256"]
