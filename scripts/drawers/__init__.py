from archive import *


def row(key, name, value, detail="", **extras):
    return dict(id=str(key), name=name, value=value, detail=detail, **extras)


def mtime(f):
    return (
        datetime.fromtimestamp(f.stat().st_mtime, timezone.utc)
        .isoformat(timespec="seconds")
        .replace("+00:00", "Z")
    )


def package(key):
    return json.loads(
        get("https://open.canada.ca/data/api/3/action/package_show?id=" + key)
    )["result"]["resources"]
