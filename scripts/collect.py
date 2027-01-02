"""A drawer owns its source, history, check state and errors. No cross-drawer joins."""

from archive import *
from raw_evidence import Capture, audit_evidence, save_evidence
from municipal_csv import previous_download
from lunar_sources import PREVIOUS as PREVIOUS_MOON
from importlib import import_module
from copy import deepcopy
from archive_integrity import audit_archive, bucket_for, check_batch, check_drawer, validate, valid_source
import argparse


def add(folder, index, period, source, rows, observed, revision="", *, meta=None, pending=None):
    meta = meta or {}
    if pending is None:
        validate(rows, meta.get("signed", False))
        valid_source(source)
    bucket = bucket_for(meta, period)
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
    if pending is None:
        versions = read(folder / bucket, [])
    else:
        if bucket not in pending:
            pending[bucket] = read(folder / bucket, [])
        versions = pending[bucket]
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
    if pending is None:
        save(folder / bucket, versions)
    index["latest"][period] = dict(
        file=bucket, hash=h, revision=revision, count=len(rows)
    )


def collect(seed=None, only=None, force=False, initialize=False):
    old = read(DATA / "status.json", dict(drawers={}))
    at = datetime.now(timezone.utc)
    ledger = audit_evidence(DATA)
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
        bot_pending = (k == "thaidebt" and recheck_registration and
                       (not index.get("checked_access") or index.get("errors")))
        verify_access = not seed and (openalex_access_changed or bls_registration_pending or bot_pending)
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
        # Never issue a fresh checksum for a previously damaged archive.
        if meta.get("id") != k:
            raise ValueError(f"{k} folder and metadata disagree")
        prior_status = old["drawers"].get(k)
        if prior_status is not None:
            check_drawer(f.parent, prior_status, index, prior_status)
        errors, pending = [], {}
        index.pop("retry_after", None)
        prior_index, prior_meta = deepcopy(index), deepcopy(meta)
        capture = Capture(k)
        targets = []
        try:
            with observe_public_gets(capture if not seed and not meta.get("credential_provider") else None):
                module = import_module("drawers." + meta.get("adapter", k))
                incoming = (
                    module.collect_source(meta, seed, index, errors,
                                          **({"targets": targets} if k == "standards" else {}))
                    if meta.get("adapter")
                    else module.collect(seed, index, errors)
                )
                # Incremental feeds can legitimately return no changes. Exhaust
                # every generator first so late failures cannot publish a prefix.
                incoming = list(incoming)
                if k == "vanpermits":
                    from vanpermits import reconcile
                    reconcile(f.parent, index, incoming, pending, seed)
            if errors:
                # Some adapters report individual failures without raising.
                # A surviving prefix cannot replace a complete historical observation.
                index, meta = prior_index, prior_meta
                pending.clear()
                incoming = []
            newly_blank = 0 if errors else check_batch(f.parent, index, meta, incoming)
            if not errors and k == "standards" and targets:
                from standard_target import reconcile
                reconcile(f.parent, targets, pending)
            for args in incoming:
                add(f.parent, index, *args, meta=meta, pending=pending)
            if not index["latest"]:
                raise ValueError("No usable observations")
        except Exception as exc:
            index, meta = prior_index, prior_meta
            pending.clear()
            if getattr(exc, "retry_after", None):
                index["retry_after"] = exc.retry_after
            errors.append(str(exc)[:220])
        index.update(attempted=now(), errors=errors)
        if not seed:
            capture.record(DATA, ledger, index["attempted"], errors, bool(pending))
        if not errors:
            index.pop("newly_blank", None)
            if newly_blank:
                index["newly_blank"] = newly_blank
                print(f"::warning::{k} has {newly_blank} previously numeric readings now blank. Review source revisions.")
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
        for bucket, versions in pending.items():
            save(f.parent / bucket, versions)
        if k == "thaidebt":
            from drawers.thaidebt import planned_pause, PAUSE_END
            if planned_pause(index):
                # An announced outage must stay visible, without retries every
                # 30 minutes or stalling the other collections during the pause.
                index["retry_after"] = PAUSE_END
                print("::warning::Bank of Thailand API unavailable during scheduled maintenance.")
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
        if k == "thaidebt" and planned_pause(index):
            old["drawers"][k]["maintenance_until"] = PAUSE_END
        if index.get("newly_blank"):
            old["drawers"][k]["newly_blank"] = index["newly_blank"]
        if index.get("checked_access"):
            old["drawers"][k]["checked_access"] = index["checked_access"]
    if initialize and not processed:
        return
    if not any(d["periods"] for d in old["drawers"].values()):
        raise ValueError("No saved data")
    audit_archive(DATA, seal=True, status=old)
    save_evidence(DATA, ledger, old)
    finish(old, [k + " · " + e for k, d in old["drawers"].items()
                 if not (k == "thaidebt" and d.get("maintenance_until", "") > now())
                 for e in d["errors"]])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--seed", type=Path)
    p.add_argument("--only")
    p.add_argument("--force", action="store_true")
    p.add_argument("--initialize", action="store_true", help="Initialize empty provider collections and recheck changed or unverified access")
    collect(**vars(p.parse_args()))
