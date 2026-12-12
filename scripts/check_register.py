"""Flag catalogue drift for review. This never publishes an unverified source."""
from datetime import datetime, timezone
import json
from pathlib import Path
from urllib.request import Request, urlopen
import sys

ROOT = Path(__file__).resolve().parent
BASE = "https://raw.githubusercontent.com/jsdyer/jsdyer.github.io/main/data/"

def compare(review, catalogue, changes):
    known = review["tools"]
    current = {item["id"] for item in catalogue} - {"datadrawer"}
    if not current or not changes:
        raise ValueError("Missing catalogue")
    newer = {slug for slug in current.intersection(known)
             if changes.get(slug, {}).get("date", "") > review["reviewed"]
             and not changes[slug]["url"].endswith("/" + known[slug]["revision"])}
    return {
        "New tools": sorted(current - known.keys()),
        "Retired tools": sorted(known.keys() - current),
        "Changed tools": sorted(newer)
    }

def fetch(filename):
    req = Request(BASE + filename + ".json", headers={"User-Agent": "CoolCode Data Drawer directory review"})
    with urlopen(req, timeout=15) as f:
        return json.load(f)

if __name__ == "__main__":
    if "--scheduled" in sys.argv and datetime.now(timezone.utc).hour != 14:
        sys.exit(0)
    try:
        result = compare(json.loads((ROOT / "tool-sources.json").read_text()), fetch("tools"), fetch("tool-changes"))
    except (ValueError, OSError, TypeError, KeyError):
        print("::warning::Catalogue review unavailable. The previously reviewed list is unchanged.")
        sys.exit(0)
    for section, slugs in result.items():
        if slugs:
            print("::warning::API review needed. " + section + " · " + ", ".join(slugs))
        else:
            print(section + " · none")
