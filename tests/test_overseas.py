"""The source directory, archived releases and publisher-specific counting rules."""
import json
import sys
import unittest
from copy import deepcopy
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from archive import DATA, read
from drawers.overseas import annual_search, passengers
from inputs import inventory


def meta(key):
    return read(DATA / key / "about.json")


def reading(collection, period):
    folder = DATA / collection
    v = read(folder / "index.json")["latest"][period]
    edition, = [e for e in read(folder / v["file"]) if e["hash"] == v["hash"]]
    return {r["id"]: r["value"] for r in edition["rows"]}


class InternationalSources(unittest.TestCase):
    def test_disclosures_deduplicate_only_within_one_annual_log(self):
        m = meta("audisclosures")
        m["start_year"] = date.today().year - 1
        seen = []
        def fetch(key, url, body):
            seen.append((url, body))
            return json.dumps({"d": {"success": True, "data": [
                {"Title": r, "FOIDisclosureDate_Sort": "20240101"} for r in ["FA 22/A", "fa   22/a", "FA 22/B"]
            ]}})
        (year, row), = annual_search(m, fetch)
        self.assertEqual(row["value"], 2)
        self.assertEqual(seen, [(m["request"]["url"], {"webUrl": "/", "listName": "FOIDisclosureLog" + year})])
        self.assertTrue(row["source"].endswith("/" + year))

    def test_ted_uses_total_and_rejects_partial_response(self):
        m = meta("tednotices")
        m["start_year"] = date.today().year - 1
        result = {"timedOut": False, "totalNoticeCount": 123, "notices": [{"buyer-country": ["MLT"]}]}
        def fetch(key, url, body):
            self.assertNotIn("{year}", body["query"])
            self.assertEqual(body["limit"], 1)
            return json.dumps(result)
        self.assertEqual(list(annual_search(m, fetch))[0][1]["value"], 123)
        result["timedOut"] = True
        with self.assertRaises(ValueError):
            list(annual_search(m, fetch))

    def test_eurostat_indexes_country_time_and_keeps_unavailable_reading_missing(self):
        m = deepcopy(meta("euaviation"))
        m["labels"] = {"IE": "Ireland", "ES": "Spain"}
        dims = {k: {"category": {"index": {v: 0}}} for k, v in m["dimensions"].items()}
        dims["geo"] = {"category": {"index": {"IE": 1, "ES": 0}}}
        dims["time"] = {"category": {"index": {"2020": 0, "2021": 1}}}
        dataset = dict(id=list(dims), dimension=dims, size=[1]*5+[2,2],
                       value={"0": 22, "1": 23, "3": 9}, status={"3":"p"})
        results = {(r["id"], y): r for y, r in passengers(m, lambda *args: json.dumps(dataset))}
        self.assertNotIn(("IE","2020"), results)
        self.assertEqual(results["ES","2020"]["value"], 22)
        self.assertEqual(results["IE","2021"]["value"], 9)
        self.assertIn("flag p", results["IE","2021"]["detail"])

    def test_published_inputs_and_fiscal_years(self):
        self.assertEqual(reading("gbroaddeaths","1926-01")["killed"], 4886)
        self.assertIsNone(reading("gbroaddeaths","1940-01")["casualties"])
        self.assertEqual(reading("ukgamingduty","2026-01")["receipts"], 3830557)
        self.assertEqual(reading("aufoi","2026-01")["requests"], 46933)
        self.assertEqual(reading("eusafety","2025-01")["alerts"], 4671)
        self.assertEqual(reading("eucouncil","2025-01"), {"requests": 3881, "documents": 11952})
        self.assertEqual(reading("ukspending","2025-01")["health"], 241.8)
        d = inventory(read(DATA / "status.json")["drawers"], [])
        for key in ("tednotices","audisclosures","oecdhours","euaviation"):
            self.assertIn(d[key]["request"]["service"],d[key]["links"])
        self.assertEqual(d["ukgamingduty"]["method"], "file")
        self.assertEqual(d["aucontracts"]["method"], "review")
        self.assertEqual(d["audisclosures"]["region"], "Australia")
