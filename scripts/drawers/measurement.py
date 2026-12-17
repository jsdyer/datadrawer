"""Read the two language editions of Measurement Canada's rolling annual page."""

from datetime import date
import re

from bs4 import BeautifulSoup

from drawers import get, now, row


# Match the published sector names independently of their positions in a table.
SECTORS = {
    "retail-petroleum": ("Retail petroleum", "Pétrolier au détail"),
    "retail-food": ("Retail food", "Alimentation au détail"),
    "fishing": ("Fishing", "Pêche et produits de la pêche"),
    "forestry": ("Forestry", "Foresterie"),
    "grain": ("Grain and field crops", "Grains et grandes cultures"),
    "mining": ("Mining", "Exploitation minière"),
    "wholesale-petroleum": ("Wholesale petroleum", "Pétrole en gros"),
    "dairy": ("Dairy", "Produits laitiers"),
}
OTHER = "Sectors without mandatory inspection frequencies"
HEADERS = (["Trade sector", "Devices inspected", "Compliance"],
           ["Secteur commercial", "Appareils inspectés", "Conformité"])
HEADINGS = (r"Inspections performed between January 1 and December 31, (20[0-9]{2})",
            r"Inspections effectuées entre le 1er janvier et le 31 décembre (20[0-9]{2})")
TITLES = (r"Table [0-9]+: Trade sectors with mandatory inspection frequencies",
          r"Table(?:au)? [0-9]+ ?: Secteurs commerciaux avec des fréquences d’inspection obligatoires")
AGGREGATES = (
    r"For trade sectors without mandatory (?:inspection|recertification) frequencies, "
    r"([0-9,]+) devices were inspected in ([0-9]{4}) with a resulting compliance rate of ([0-9]+%)\.",
    r"Dans les secteurs commerciaux sans fréquence d’inspection obligatoire, "
    r"([0-9 ]+) appareils ont été inspectés en ([0-9]{4}), avec un taux de conformité de ([0-9]+ ?%)\.",
)


def text(tag):
    return " ".join(tag.stripped_strings) if tag else ""


def normalized(tag):
    return " ".join(text(tag).split()).replace("'", "’")


def reading(devices, rate, language):
    sep = (",", " ")[language]
    if (not re.fullmatch(r"[1-9][0-9]{0,2}(?:"+sep+r"[0-9]{3})*|[1-9][0-9]{3,7}", devices)
            or not re.fullmatch(r"(?:0|[1-9][0-9]?|100) ?%", rate)):
        raise ValueError("Invalid Measurement Canada device count or compliance percentage")
    return int(devices.replace(sep, "")), int(rate[:-1])


def parse(raw, url, language):
    doc = BeautifulSoup(raw.decode("utf-8-sig"), "html.parser")
    canonical = doc.select_one('link[rel="canonical"]')
    if not canonical or canonical.get("href") != url:
        raise ValueError("Unexpected Measurement Canada publication")
    keys = {names[language]: key for key, names in SECTORS.items()}
    tables = doc.select("article table")
    years = {}
    for table in tables:
        heading = normalized(table.find_previous(["h2", "h3"]))
        match = re.fullmatch(HEADINGS[language], heading)
        if not match or not 2024 <= int(match[1]) < date.today().year or match[1] in years:
            raise ValueError("Unknown or repeated inspection year")
        year = match[1]
        if (not re.fullmatch(TITLES[language], normalized(table.caption))
                or [normalized(c) for c in table.select("thead th")] != HEADERS[language]
                or len(table.select("tr")) != len(keys)+1):
            raise ValueError("Changed Measurement Canada sector table")
        records = {}
        for tr in table.select("tbody tr"):
            name, devices, rate = [normalized(c) for c in tr.select("td")]
            if name not in keys or keys[name] in records:
                raise ValueError("Changed or repeated Measurement Canada sector")
            records[keys[name]] = reading(devices, rate, language)
        if records.keys() != SECTORS.keys():
            raise ValueError("Missing Measurement Canada sector")
        # The ninth result is one combined group in prose after each table.
        combined = re.match(AGGREGATES[language], normalized(table.find_next_sibling()))
        if not combined or combined[2] != year:
            raise ValueError("Missing or mismatched combined sector figures for "+year)
        records["other"] = reading(combined[1], combined[3], language)
        years[year] = records
    if not years or len(years) != int(max(years))-int(min(years))+1:
        raise ValueError("Missing annual inspection data")
    return years


def collect_source(meta, seed, index, errors):
    result = []
    for lang, key in enumerate(("feed", "french")):
        url = meta[key]
        raw = (seed/("src-measures-"+("en","fr")[lang])).read_bytes() if seed else get(url, limit=2_000_000)
        result.append(parse(raw, url, lang))
    if result[0] != result[1]:
        raise ValueError("Measurement Canada English and French figures disagree")
    checked = now()
    for year, records in sorted(result[0].items()):
        rows = []
        for key, (devices, rate) in records.items():
            group = key == "other"
            name = OTHER if group else SECTORS[key][0]
            detail = f"{devices:,} devices inspected" + (" · combined group" if group else "")
            rows.append(row(key, name, rate, detail, devices=devices, mandatory=not group))
        yield year+"-01", meta["feed"], rows, checked
