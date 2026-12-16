"""NASA Dial-A-Moon annual releases and the two archived SVS downloads."""

import json
from datetime import datetime, timezone

ROOT = "https://science.nasa.gov/specials/apps/dial-a-moon/"
# These annual overview pages redirect to NASA Science and remain in archived rows.
PAGES = {2026: "https://svs.gsfc.nasa.gov/5587/", 2027: "https://svs.gsfc.nasa.gov/5691/"}
PREVIOUS = {
    ROOT + "jsons/years/mooninfo_2026.json":
        "https://svs.gsfc.nasa.gov/vis/a000000/a005500/a005587/mooninfo_2026.json",
    ROOT + "jsons/years/mooninfo_2027.json":
        "https://svs.gsfc.nasa.gov/vis/a000000/a005600/a005691/mooninfo_2027.json",
}


def releases(raw, first):
    manifest = json.loads(raw)
    years = manifest.get("years") if isinstance(manifest, dict) else None
    if not isinstance(years, dict) or not years:
        raise ValueError("Missing NASA Dial-A-Moon release list")
    if any(len(y) != 4 or not y.isascii() or not y.isdigit() for y in years):
        raise ValueError("Invalid NASA release year")
    last = int(max(years))
    if last < max(first, datetime.now(timezone.utc).year):
        raise ValueError("Check for NASA’s next annual release")
    if manifest.get("maxTime") != f"{last}-12-31T23:00":
        raise ValueError("Incomplete NASA Dial-A-Moon coverage")
    for year in range(first, last + 1):
        entry = years.get(str(year))
        path = entry.get("data") if isinstance(entry, dict) else entry
        if path != f"jsons/years/mooninfo_{year}.json":
            raise ValueError(f"Missing or unexpected NASA Moon file for {year}")
        yield year, ROOT + path, PAGES.get(year, ROOT)
