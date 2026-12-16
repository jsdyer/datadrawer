"""A drawer owns its source, history, check state and errors. No cross-drawer joins."""

from archive import *
from municipal_csv import previous_download
from lunar_sources import PREVIOUS as PREVIOUS_MOON
from importlib import import_module
import argparse, math, re


def validate(rows, signed=False):
    if not rows or len({x["id"] for x in rows}) != len(rows):
        raise ValueError("Empty edition or duplicate identifier")
    for r in rows:
        if not r["id"] or not r["name"]:
            raise ValueError("Missing identifier or display name")
        if r["value"] is not None and (
            not math.isfinite(r["value"]) or (not signed and r["value"] < 0)
        ):
            raise ValueError("Invalid value")


def add(folder, index, period, source, rows, observed, revision="", *, meta=None):
    meta = meta or {}
    validate(rows, meta.get("signed", False))
    if not re.fullmatch(r"\d{4}-\d\d(?:-\d\d(?:T\d\d:\d\d:\d\dZ)?)?", period):
        raise ValueError("Invalid date")
    if not source.startswith("https://"):
        raise ValueError("Missing source")
    bucket = period[:7] + ".json" if "T" in period else period[:4] + ".json"
    if meta.get("adapter") in ("historical", "profiles", "experiments") or meta.get("complete_history"):
        bucket = (period[:7] if meta.get("period") == "day" else period[:3] + "0s") + ".json"
    rows.sort(key=lambda r: r["id"])
    h = sha(dump([rows, source]))
    # A replacement URL alone must not create a new edition or change its date.
    prior = index["latest"].get(period, {}).get("hash")
    legacy = previous_download(source)
    if meta.get("id") == "moonlight":
        legacy = PREVIOUS_MOON.get(source)
    if prior == h or (legacy and prior == sha(dump([rows, legacy]))):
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


def collect(seed=None, only=None, force=False, initialize=False):
    old = read(DATA / "status.json", dict(drawers={}))
    at = datetime.now(timezone.utc)
    processed = False
    recheck_registration = initialize or os.getenv("GITHUB_EVENT_NAME") == "workflow_dispatch"
    for f in sorted(DATA.glob("*/about.json")):
        meta = read(f)
        k = f.parent.name
        if only and k != only:
            continue
        path = f.parent / "index.json"
        index = read(path, dict(latest={}, errors=[]))
        configured_openalex = "Repository credential" if os.getenv("OPENALEX_API_KEY") else "Anonymous"
        openalex_access_changed = k == "papertitles" and index.get("checked_access") != configured_openalex
        bls_registration_pending = (
            recheck_registration and meta.get("credential_provider") == "bls"
            and bool(os.getenv("BLS_REGISTRATION_KEY", "").strip())
            and index.get("checked_access") != "Repository credential"
        )
        verify_access = not seed and (openalex_access_changed or bls_registration_pending)
        first_provider_capture = meta.get("reader") == "provider_series" and not index.get("latest")
        if initialize and not (first_provider_capture or verify_access):
            continue
        if not force and index.get("retry_after") and at < datetime.fromisoformat(index["retry_after"]):
            continue
        processed = True
        if index.get("attribution"):
            meta["attribution"] = index["attribution"]
        if not force and not verify_access and not due(meta, index, at):
            # A source note can change between checks. Keep the true check time.
            if k in old["drawers"]:
                old["drawers"][k].update(meta)
            continue
        # A reviewed document has no automatic upstream check. Keep its real review date.
        if meta.get("adapter") == "reviewed" and index.get("checked") == meta["reviewed"] and not force:
            continue
        errors = []
        index.pop("retry_after", None)
        try:
            module = import_module("drawers." + meta.get("adapter", k))
            incoming = (
                module.collect_source(meta, seed, index, errors)
                if meta.get("adapter")
                else module.collect(seed, index, errors)
            )
            # Check the entire historical download before writing any revisions.
            if meta.get("adapter") in ("historical", "profiles", "experiments") or meta.get("complete_history"):
                incoming = list(incoming)
                periods = {a[0] for a in incoming}
                if meta.get("complete_history") and (len(periods) != len(incoming)
                        or len(periods) < meta["minimum_periods"]):
                    raise ValueError("Incomplete or duplicate companion periods")
                # Some annual feeds retire older years. Keep archived editions
                # before the new window, but reject gaps and backward moves.
                required = set(index["latest"])
                if meta.get("rolling_history") and periods:
                    required = {t for t in required if t >= min(periods)}
                if not meta.get("exhibit") and not required.issubset(periods):
                    raise ValueError(
                        "A previously published period is missing. Check source coverage."
                    )
                for period, url, rows, *_ in incoming:
                    datetime.strptime(period, "%Y-%m-%d" if meta.get("period") == "day" else "%Y-%m")
                    if not url.startswith("https://"):
                        raise ValueError("Missing source")
                    validate(rows, meta.get("signed", False))
            for args in incoming:
                add(f.parent, index, *args, meta=meta)
            if not index["latest"]:
                raise ValueError("No usable observations")
        except Exception as exc:
            if getattr(exc, "retry_after", None):
                index["retry_after"] = exc.retry_after
            errors.append(str(exc)[:220])
        index.update(attempted=now(), errors=errors)
        if not errors:
            index["checked"] = index["attempted"]
            if k == "bgsquakes":
                years = sorted({t[:4] for t in index["latest"]})
                span = years[0] if len(years) == 1 else f"{years[0]}–{years[-1]}"
                index["attribution"] = meta["attribution"] = f"Contains British Geological Survey materials © UKRI {span}."
            if k == "uslobbyreports":
                index["attribution"] = meta["attribution"] = incoming[0][2][0]["attribution"]
            if k == "routegrowth":
                years = sorted(t[:4] for t in index["latest"])
                index["attribution"] = meta["attribution"] = (
                    f"The CAIDA UCSD AS Rank - January {years[0]} to January {years[-1]}, "
                    "https://catalog.caida.org/dataset/as_rank"
                )
            if k == "waterstress":
                release = incoming[0][2][0]["release"]
                index["attribution"] = meta["attribution"] = (
                    f"FAO. {release[:4]}. AQUASTAT, water stress. UN SDG release {release}. "
                    f"Accessed {index['checked'][:10]} at {meta['url']}. "
                    "CC BY 4.0. CoolCode selected and charted national totals."
                )
            run = (
                os.getenv("GITHUB_RUN_ID", "")
                if os.getenv("GITHUB_REPOSITORY") == "jsdyer/datadrawer" and not seed
                else ""
            )
            index["checked_run"] = run
            if not seed and k == "papertitles":
                index["checked_access"] = "Repository credential" if os.getenv("OPENALEX_API_KEY") else "Anonymous"
            elif not seed and meta.get("reader") == "provider_series":
                index["checked_access"] = "Repository credential"
                if meta.get("credential_provider") == "earthengine":
                    index["checked_access"] = "Google workload identity (read-only)"
                if meta.get("credential_provider") == "bls":
                    access = {r["access"] for _, _, rows, *_ in incoming for r in rows}
                    index["checked_access"] = " / ".join(sorted(access))
            index["checked_method"] = (
                "GitHub Actions"
                if run
                else "Reviewed import" if seed else "Direct collection"
            )
        if meta.get("adapter") == "reviewed" and not errors:
            index.update(checked=meta["reviewed"], attempted=meta["reviewed"], checked_run="", checked_method="Manual document review")
        save(path, index)
        periods = sorted(index["latest"])
        old["drawers"][k] = dict(
            **meta,
            checked=index.get("checked"),
            checked_run=index.get("checked_run"),
            checked_method=index.get("checked_method"),
            attempted=index["attempted"],
            errors=errors,
            first=periods[0] if periods else "",
            last=periods[-1] if periods else "",
            periods=len(periods),
            rows=sum(x["count"] for x in index["latest"].values())
        )
        if index.get("checked_access"):
            old["drawers"][k]["checked_access"] = index["checked_access"]
    if initialize and not processed:
        return
    if not any(d["periods"] for d in old["drawers"].values()):
        raise ValueError("No saved data")
    finish(old, [k + " · " + e for k, d in old["drawers"].items() for e in d["errors"]])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--seed", type=Path)
    p.add_argument("--only")
    p.add_argument("--force", action="store_true")
    p.add_argument("--initialize", action="store_true", help="Initialize empty provider collections and recheck changed or unverified access")
    collect(**vars(p.parse_args()))
