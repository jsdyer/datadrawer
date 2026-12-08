"""A drawer owns its source, history, check state and errors. No cross-drawer joins."""

from archive import *
from importlib import import_module
import argparse, math, re


def validate(rows):
    if not rows or len({x["id"] for x in rows}) != len(rows):
        raise ValueError("Empty edition or duplicate identifier")
    for r in rows:
        if not r["id"] or not r["name"]:
            raise ValueError("Missing identifier or display name")
        if r["value"] is not None and (not math.isfinite(r["value"]) or r["value"] < 0):
            raise ValueError("Invalid value")


def add(folder, index, period, source, rows, observed, revision=""):
    validate(rows)
    if not re.fullmatch(r"\d{4}-\d\d(?:-\d\d(?:T\d\d:\d\d:\d\dZ)?)?", period):
        raise ValueError("Invalid date")
    if not source.startswith("https://"):
        raise ValueError("Missing source")
    bucket = period[:7] + ".json" if "T" in period else period[:4] + ".json"
    rows.sort(key=lambda r: r["id"])
    h = sha(dump([rows, source]))
    if index["latest"].get(period, {}).get("hash") == h:
        index["latest"][period]["revision"] = revision
        return
    versions = read(folder / bucket, [])
    versions.append(
        dict(
            period=period,
            observed=observed,
            source=source,
            revision=revision,
            rows=rows,
            hash=h,
        )
    )
    save(folder / bucket, versions)
    index["latest"][period] = dict(
        file=bucket, hash=h, revision=revision, count=len(rows)
    )


def collect(seed=None, only=None, force=False):
    old = read(DATA / "status.json", dict(drawers={}))
    for f in sorted(DATA.glob("*/about.json")):
        meta = read(f)
        k = f.parent.name
        if only and k != only:
            continue
        path = f.parent / "index.json"
        index = read(path, dict(latest={}, errors=[]))
        age = (
            datetime.now(timezone.utc)
            - datetime.fromisoformat(index.get("checked") or "1970-01-01T00:00:00Z")
        ).total_seconds()
        if not force and not index["errors"] and age < meta["minutes"] * 60:
            continue
        errors = []
        try:
            module = import_module("drawers." + k)
            for args in module.collect(seed, index, errors):
                add(f.parent, index, *args)
            if not index["latest"]:
                raise ValueError("No usable observations")
        except Exception as exc:
            errors.append(str(exc)[:220])
        index.update(attempted=now(), errors=errors)
        if not errors:
            index["checked"] = index["attempted"]
        save(path, index)
        periods = sorted(index["latest"])
        old["drawers"][k] = dict(
            **meta,
            checked=index.get("checked"),
            attempted=index["attempted"],
            errors=errors,
            first=periods[0] if periods else "",
            last=periods[-1] if periods else "",
            periods=len(periods),
            rows=sum(x["count"] for x in index["latest"].values())
        )
    if not any(d["periods"] for d in old["drawers"].values()):
        raise ValueError("No saved data")
    finish(old, [k + " · " + e for k, d in old["drawers"].items() for e in d["errors"]])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--seed", type=Path)
    p.add_argument("--only")
    p.add_argument("--force", action="store_true")
    collect(**vars(p.parse_args()))
