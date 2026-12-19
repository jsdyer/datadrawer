"""One subscription item per collection and capture month, with dated comparisons."""

from datetime import datetime
from email.utils import format_datetime
from html import escape
from urllib.parse import urlencode
from xml.etree import ElementTree as X
from collections import defaultdict
import json

from pictures import date_label

BASE = "https://coolcode.ca/datadrawer/"


def candidate(k, d, a, b, file):
    same = a["period"] == b["period"]
    prior = {r["id"]: r for r in a["rows"]}
    options = []
    for r in b["rows"]:
        old = prior.get(r["id"])
        if (
            not old
            or r["value"] is None
            or old["value"] is None
            or old["value"] == r["value"]
        ):
            continue
        unit = r.get("unit", d["unit"])
        if old.get("unit", d["unit"]) != unit:
            continue
        options.append((r["id"] != d.get("default"), r["name"], r["id"], r, old, unit))
    if not options:
        return
    _, name, key, r, old, unit = min(options, key=lambda v: v[:3])

    def label(e):
        # The internal quarter key identifies the first month. A monthly
        # reading would misdate a quarterly total or quarter-end snapshot.
        rate = d.get("period")
        return date_label(e["period"], rate) if rate in ("year", "quarter") else e["period"]

    dates = (
        (
            "Revision to "
            + label(b)
            + " between checks on "
            + a["observed"][:10]
            + " and "
            + b["observed"][:10]
        )
        if same
        else label(a) + " to " + label(b)
    )
    return dict(
        k=k,
        collection=d["name"],
        date=b["observed"],
        revision=same,
        title=name
        + " · "
        + format(old["value"], ",")
        + " → "
        + format(r["value"], ",")
        + " "
        + unit,
        detail=dates,
        url=BASE
        + "?"
        + urlencode(dict(drawer=k, id=key, **{"from": a["period"], "to": b["period"]}))
        + "#explore",
        archive=BASE + "data/" + k + "/" + file,
    )


def items(root, k, d):
    folder = root / k
    index = json.loads((folder / "index.json").read_text())["latest"]
    files = sorted({x["file"] for x in index.values()})
    best = {}
    previous = None

    def consider(a, b, file):
        month = b["observed"][:7]
        same = a["period"] == b["period"]
        if month in best and (same, b["observed"]) <= (
            best[month]["revision"],
            best[month]["date"],
        ):
            return
        hit = candidate(k, d, a, b, file)
        if hit:
            best[month] = hit

    for file in files:
        byperiod = defaultdict(list)
        for e in json.loads((folder / file).read_text()):
            if e.get("observed") and e["period"] in index:
                byperiod[e["period"]].append(e)
        for period, versions in sorted(byperiod.items()):
            for a, b in zip(versions, versions[1:]):
                consider(a, b, file)
            current = versions[-1]
            if previous:
                consider(previous, current, file)
            previous = current
    return list(best.values())


def feed(rows, title):
    root = X.Element("rss", version="2.0")
    ch = X.SubElement(root, "channel")

    def add(parent, tag, text, **kw):
        X.SubElement(parent, tag, kw).text = text

    add(ch, "title", title)
    add(ch, "link", BASE + "changes/")
    add(ch, "description", "Dated comparisons and revisions found in Data Drawer.")
    for r in rows:
        i = X.SubElement(ch, "item")
        add(i, "title", r["collection"] + " · " + r["title"])
        add(i, "link", r["url"])
        add(
            i, "guid", "datadrawer/" + r["k"] + "/" + r["date"][:7], isPermaLink="false"
        )
        add(
            i,
            "description",
            escape(r["detail"])
            + ' · <a href="'
            + escape(r["archive"])
            + '">Saved editions</a>',
        )
        add(
            i,
            "pubDate",
            format_datetime(datetime.fromisoformat(r["date"].replace("Z", "+00:00"))),
        )
    return X.tostring(root, encoding="utf-8", xml_declaration=True)


def generate(stage):
    root = stage / "data"
    if not (root / "status.json").exists():
        return
    out = stage / "changes"
    out.mkdir(exist_ok=True)
    rows = []
    for k, d in json.loads((root / "status.json").read_text())["drawers"].items():
        if not d["periods"]:
            continue
        group = sorted(items(root, k, d), key=lambda r: r["date"], reverse=True)
        (out / (k + ".xml")).write_bytes(feed(group, "Data Drawer · " + d["name"]))
        rows.extend(group)
    rows.sort(key=lambda r: r["date"], reverse=True)
    (out / "feed.xml").write_bytes(
        feed(rows[:180], "Data Drawer · Monthly discoveries")
    )
    html = [
        """<!doctype html><html lang="en-CA" data-theme="custom"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Monthly discoveries and RSS | Data Drawer</title><meta name="description" content="Follow changes in Canadian and international data, including revisions to earlier readings. Subscribe by collection or follow everything."><link rel="canonical" href="https://coolcode.ca/datadrawer/changes/"><link rel="stylesheet" href="../style.css"><link rel="alternate" type="application/rss+xml" href="feed.xml" title="Monthly discoveries"></head><body data-tool-id="datadrawer"><main class="wrap"><a href="../">← Data Drawer</a><h1>Monthly discoveries</h1><p><a class="btn" href="feed.xml">Subscribe to all collections (RSS)</a></p><p>Grouped by the month a reading was saved. Each collection gets one pick per month. The pick can change as checks arrive. Revisions to the same period take priority, followed by comparisons between successive available dates. The usual starting series comes first when it changed. Dates can be far apart.</p><p>Charts show the latest saved values. For a revision, open the saved editions to see both versions. Copy a collection’s RSS link into your feed reader to follow just that subject.</p>"""
    ]
    month = ""
    for r in rows:
        if month != r["date"][:7]:
            if month:
                html.append("</div>")
            month = r["date"][:7]
            html.append(
                "<h2>"
                + datetime.strptime(month, "%Y-%m").strftime("%B %Y")
                + '</h2><div class="trails">'
            )
        v = {k: escape(str(x)) for k, x in r.items()}
        html.append(
            '<article class="panel"><small>{collection}</small><h3><a href="{url}">{title}</a></h3><p>{detail}</p><a href="{archive}">Saved editions</a><a href="{k}.xml">RSS for {collection}</a></article>'.format(
                **v
            )
        )
    if month:
        html.append("</div>")
    (out / "index.html").write_text("\n".join(html) + "</main></body></html>")
