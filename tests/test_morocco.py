"""Check the two MTAESS tables and the national denominator without network access."""

from io import BytesIO
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

from openpyxl import Workbook

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from drawers import morocco

META = json.loads((ROOT / "web/data/morocco/about.json").read_text())
PLACES, MARKETS = META["sources"]


def package(spec):
    link = f'https://data.gov.ma/data/fr/dataset/{spec["dataset"]}/resource/file/download/data.xlsx'
    return {"success": True, "result": {
        "id": spec["dataset"], "organization": {"name": "ministere-du-tourisme"},
        "license_id": "odc-odbl", "state": "active",
        "resources": [{"id": "file", "format": "xlsx", "state": "active", "url": link}]
    }}


def workbook(spec, **changes):
    book = Workbook()
    sheet = book.active
    sheet.append([spec["header"], *range(2012, 2021)])
    for name, code in spec["rows"].items():
        value = {"RES": 600, "NON": 1400, "RAK": 500, "AGA": 300}.get(code, 25)
        sheet.append([name, *[value] * 9])
    for cell, value in changes.items():
        sheet[cell] = value
    data = BytesIO()
    book.save(data)
    book.close()
    return data.getvalue()


class MoroccoTest(unittest.TestCase):
    def test_ckan_identity_and_access(self):
        for key, bad in (("state", "deleted"), ("license_id", "other"),
                         ("id", MARKETS["dataset"]), ("organization", {"name": "other"})):
            doc = package(PLACES)
            doc["result"][key] = bad
            with self.subTest(key=key), self.assertRaises(ValueError):
                morocco.workbook_url(PLACES, doc)
        doc = package(PLACES)
        resources = doc["result"]["resources"]
        resources[0]["url"] = "https://other.example/data.xlsx"
        with self.assertRaisesRegex(ValueError, "address"):
            morocco.workbook_url(PLACES, doc)
        resources.append(resources[0])
        with self.assertRaisesRegex(ValueError, "single"):
            morocco.workbook_url(PLACES, doc)

    def test_missing_entries_are_never_zero_filled(self):
        for change in ({"B2": None}, {"B2": -1}, {"C1": 2014}, {"J1": 10**9},
                       {"A3": "Marrakech"}, {"A2": "Unlisted"}, {"A1": "visits"}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                morocco.table(PLACES, workbook(PLACES, **change))

    def test_total_excludes_overlapping_markets_and_places(self):
        responses = [json.dumps(package(PLACES)), workbook(PLACES, C2=100, B4=0),
                     json.dumps(package(MARKETS)), workbook(MARKETS)]
        with patch.object(morocco, "get", side_effect=responses) as get:
            result = list(morocco.collect_source(META, None, {}, []))
        self.assertEqual([p for p, *_ in result], [f"{y}-01" for y in range(2012, 2021)])
        first, second = ({r["id"]: r for r in record[2]} for record in result[:2])
        self.assertEqual(set(first), set(META["labels"]))
        self.assertEqual(first["ALL"]["value"], 2000)
        self.assertEqual(first["RES"]["share_pct"], 30)
        self.assertEqual(first["RAK"]["share_pct"], 25)
        self.assertEqual(first["RAK"]["rank"], 1)
        self.assertEqual(second["RAK"]["rank"], 2)
        self.assertEqual(second["RAK"]["change_pct"], -80)
        self.assertIsNone(first["RAK"]["change_pct"])
        self.assertIsNone(second["CAS"]["change_pct"])
        self.assertNotIn("rank", first["FRA"])
        self.assertEqual(first["RAK"]["source"], get.call_args_list[1].args[0])
        self.assertEqual(first["FRA"]["source"], get.call_args_list[3].args[0])

    def test_reject_divergent_editions_or_inconsistent_totals(self):
        destinations = morocco.table(PLACES, workbook(PLACES))
        markets = morocco.table(MARKETS, workbook(MARKETS))
        with self.assertRaisesRegex(ValueError, "different years"):
            list(morocco.compare(META, {}, markets, {}))
        markets[2012]["NON"] = 1
        with self.assertRaisesRegex(ValueError, "subtotals"):
            list(morocco.compare(META, destinations, markets, {}))
