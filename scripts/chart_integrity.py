"""Read back the actual visitor-facing chart files against the dated archive."""

from collections import defaultdict
from datetime import date
from hashlib import sha256
from urllib.parse import parse_qs, urlsplit

from archive import read


def source_rows(folder, latest, meta):
    # Audit the 31 UTC dates ending on the last real-time check, including
    # dates from earlier monthly files. Older editions get a full archive audit.
    if meta["minutes"] == 0 and "T" in max(latest):
        end = date.fromisoformat(max(latest)[:10])
        latest = {t: ref for t, ref in latest.items()
                  if (end - date.fromisoformat(t[:10])).days < 31}
    series, labels, units = defaultdict(dict), {}, defaultdict(set)
    for name in sorted({ref["file"] for ref in latest.values()}):
        by_date = {e["period"]: e for e in read(folder / name)}
        for t, edition in sorted(by_date.items()):
            if t not in latest:
                continue
            if edition["hash"] != latest[t]["hash"]:
                raise ValueError(f"Current edition differs for {folder.name} {t}")
            for row in edition["rows"]:
                key = row["id"]
                labels[key] = row["name"]
                units[key].add(row.get("unit", meta["unit"]))
                if row["value"] is not None:
                    series[key][t] = row["value"]
    return dict(series), labels, units


def verify_points(card, doc, series, units, partner):
    k, key, slug = card["k"], card["id"], card["slug"]
    if key not in series or partner != doc.get("other") or partner == key:
        raise ValueError(f"Unexpected series on {slug}")
    ids = [key, partner] if partner else [key]
    if any(i not in series or units[i] != {doc["unit"]} for i in ids):
        raise ValueError(f"Wrong series or unit on {slug}")
    dates = set(series[key])
    if partner:
        # Only these charts intentionally compare common reporting windows.
        if k in {"municipalshare", "banknotes", "islandstats", "oilpace", "estsales"}:
            dates.intersection_update(series[partner])
        else:
            dates.update(series[partner])
    if (not dates or [p[0] for p in doc["points"]] != sorted(dates)
            or card["start"] != min(dates) or card["end"] != max(dates)):
        raise ValueError(f"Missing or misplaced chart dates on {slug}")
    for field in ("documents", "pages"):
        refs = doc.get(field, {})
        if not isinstance(refs, dict) or list(refs) != sorted(refs):
            raise ValueError(f"Unordered source dates in {field} on {slug}")
    for date, *cells in doc["points"]:
        if (any(isinstance(v, bool) for v in cells)
                or cells != [series[i].get(date) for i in ids]):
            raise ValueError(f"Reading differs from the archive on {slug} at {date}")
    query = parse_qs(urlsplit(doc["record"]).query)
    expected = {"drawer": [k], "id": [key], "from": [card["start"]], "to": [card["end"]]}
    if partner:
        expected["compare"] = [partner]
    if query != expected:
        raise ValueError(f"Wrong archive link on {slug}")
    return len(dates) * len(ids)


def audit_charts(stage):
    root, feed = stage / "data", stage / "feed"
    directory = read(feed / "index.json")
    config = read(stage / "stories.json")
    partners = {(s["k"], s["id"]): s.get("other") for s in config["stories"]}
    drawers = read(root / "status.json")["drawers"]
    groups = defaultdict(list)
    slugs = set()
    for card in directory["cards"]:
        if card["slug"] in slugs or card["k"] not in drawers:
            raise ValueError("Repeated chart or unknown collection")
        slugs.add(card["slug"])
        groups[card["k"]].append(card)
    if not groups or groups.keys() != directory["groups"].keys():
        raise ValueError("Chart directory and collection list differ")
    cells = comparisons = 0
    for k, meta in drawers.items():
        cards = groups.get(k, [])
        if not meta["periods"] and not cards:
            continue
        latest = read(root / k / "index.json")["latest"]
        series, labels, units = source_rows(root / k, latest, meta)
        if meta.get("exhibit"):
            eligible = {meta["default"]}
        else:
            eligible = set()
            for key, readings in series.items():
                if len(readings) < 3 or len(set(readings.values())) == 1 or len(units[key]) != 1:
                    continue
                if meta.get("categorical") and (k, key) not in partners:
                    continue
                partner = partners.get((k, key))
                if partner and (partner not in series or units[key] != units[partner]):
                    continue
                eligible.add(key)
        if {card["id"] for card in cards} != eligible or len(cards) != len(eligible):
            raise ValueError(f"Series missing or repeated in the chart directory for {k}")
        comparison_file = None
        for card in cards:
            slug = card["slug"]
            path = feed / (slug + ".json")
            doc = read(path)
            if (sha256(path.read_bytes()).hexdigest()[:24] != card["rev"]
                    or doc["slug"] != slug or doc["title"] != card["title"]):
                raise ValueError(f"Chart differs from directory on {slug}")
            if meta.get("exhibit"):
                ref = latest[max(latest)]
                if (doc["exhibit"] != k or doc["period"] != max(latest)
                        or doc["archive"] != ref["file"] or doc["hash"] != ref["hash"]):
                    raise ValueError(f"Wrong interactive exhibit on {slug}")
                continue
            partner = partners.get((k, card["id"]))
            cells += verify_points(card, doc, series, units, partner)
            if k in ("carents", "cavacancy", "localcpi") or "seriesNames" in card:
                expected = [labels[card["id"]]] + ([labels[partner]] if partner else [])
                if card.get("seriesNames") != expected:
                    raise ValueError(f"Search labels differ from source series on {slug}")
            if k in config.get("comparisons", {}):
                name = doc["comparison"]["file"]
                if comparison_file is None:
                    comparison_file = name
                    actual = read(feed / name)
                    expected = {i: [labels[i], values] for i, values in series.items()}
                    if actual != expected or any(
                        type(v) not in (int, float) for _, values in actual.values() for v in values.values()
                    ):
                        raise ValueError(f"Comparison choices differ from the archive for {k}")
                    comparisons += 1
                elif name != comparison_file:
                    raise ValueError(f"Mixed comparison editions for {k}")
    return dict(cards=len(slugs), cells=cells, comparisons=comparisons)
