"""NASA ASRS monthly intake and the independently selected public database report sets."""
import io
import re
from collections import Counter
from datetime import date, datetime
from urllib.parse import urljoin

from bs4 import BeautifulSoup
from pypdf import PdfReader

from drawers.agency_series import continuous_months
from drawers.civic_files import published_url
from drawers.overseas import datapoint


def intake(meta, fetch):
    index = BeautifulSoup(fetch("asrs-index", meta["feed"]), "html.parser")
    editions = {}
    for link in index.select("a[href]"):
        url = urljoin(meta["feed"], link["href"])
        m = re.fullmatch(r"https://asrs\.arc\.nasa\.gov/publications/callback/cb_(\d+)\.html?", url)
        if m:
            editions[int(m[1])] = url
    recent = sorted(editions)[-meta["issues"]:]
    if len(recent) != meta["issues"]:
        raise ValueError("Incomplete NASA CALLBACK edition index")
    seen = set()
    for number in recent:
        url = editions[number]
        doc = BeautifulSoup(fetch(f"asrs-cb-{number}", url), "html.parser")
        heading, = [h for h in doc.select("table th") if re.fullmatch(r"[A-Za-z]+ \d{4} Report Intake", h.get_text(" ", strip=True), re.I)]
        period = datetime.strptime(heading.get_text(" ", strip=True).rsplit(" ", 2)[0], "%B %Y").strftime("%Y-%m")
        cells = {}
        for tr in heading.find_parent("table").select("tr"):
            values = [c.get_text(" ", strip=True) for c in tr.find_all("td", recursive=False)]
            if values:
                name, value = values
                if name in cells or not re.fullmatch(r"\d+(,\d{3})*", value):
                    raise ValueError("Duplicate or invalid NASA intake cell")
                cells[name] = int(value.replace(",", ""))
        if period in seen or cells["TOTAL"] != sum(v for k, v in cells.items() if k != "TOTAL"):
            raise ValueError("NASA intake does not reconcile")
        seen.add(period)
        for key, label in meta["fields"].items():
            yield period, datapoint(meta, key, cells[label], f"NASA CALLBACK {number} · {period} intake table · {label}", url)
    continuous_months(seen)


def report_sets(meta, fetch):
    directory = BeautifulSoup(fetch("asrs-sets", meta["feed"]), "html.parser")
    links = {urljoin(meta["feed"], a["href"]) for a in directory.select("a[href]")}
    profile, all_ids = {}, set()
    for key, entry in meta["sets"].items():
        url = published_url(entry["url"], "asrs.arc.nasa.gov")
        if url not in links:
            raise ValueError("NASA no longer lists the selected report set")
        book = PdfReader(io.BytesIO(fetch("asrs-" + key, url)))
        pages = [p.extract_text() for p in book.pages]
        cover = pages[0]
        if entry["title"] not in cover or "ASRS Database Report Set" not in cover:
            raise ValueError("Unexpected NASA report set")
        declared = int(re.search(r"Number of Records in Report Set[.\s]+(\d+)", cover)[1])
        stamp = re.search(r"Date of Update[.\s]+([A-Za-z]+ \d{1,2}, \d{4})", cover)[1]
        updated = datetime.strptime(stamp, "%B %d, %Y").date()
        pattern = r"ACN:\s*(\d+)\s*\((\d+) of (\d+)\)\s*Time\s*/\s*Day\s*Date\s*:\s*(\d{6})\b"
        matches = re.findall(pattern, "\n".join(pages))
        ids, positions, years = set(), set(), Counter()
        for ident, position, total, month in matches:
            observed = datetime.strptime(month, "%Y%m").date()
            if (ident in ids or int(position) in positions or int(total) != declared
                    or observed > updated or updated > date.today()):
                raise ValueError("Inconsistent report metadata in the NASA sample")
            ids.add(ident)
            positions.add(int(position))
            years[str(observed.year)] += 1
        if not declared or positions != set(range(1, declared + 1)):
            raise ValueError("Incomplete NASA public report sample")
        profile[entry["title"]] = dict(total=declared, counts=dict(years), updated=updated.isoformat(), source=url)
        all_ids.update(ids)
    return profile, len(all_ids)
