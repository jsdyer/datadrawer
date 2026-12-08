from drawers import *
import gzip

base = "https://raw.githubusercontent.com/jsdyer/govtrackercensus/main/"


def collect(seed, index, errors):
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
        b = gzip.decompress(fetch(item["file"]))
        if sha(b) != item["sha256"]:
            raise ValueError("Source digest mismatch")
        rows = []
        for x in json.loads(b)["records"]:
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
            rows.append(
                row(
                    x["id"],
                    x["title"] + " · " + x["jurisdiction"],
                    x["request_count"] if ok else None,
                    detail,
                    homepage=x["url"],
                    read_at=x["checked_at"],
                )
            )
        yield t, base + item["file"], rows, now(), item["sha256"]
