import sys
from pathlib import Path
from unittest import TestCase

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "scripts"))
from archive import read
from inputs import inventory, api_register
from registers import split_charts
from world import TOPICS, series


class Comparisons(TestCase):
    def test_declared_sources_and_saved_values(self):
        drawers = {}
        for topic, key in TOPICS.items():
            base = root / "web" / "data" / key
            drawers[key] = read(base / "about.json")
            result = series(base, topic)
            self.assertIn("CAN", result["places"])
            self.assertEqual(set(result["labels"]), set(result["places"]))
        directory = inventory(drawers, [])
        charts, refs, _ = split_charts(directory, api_register(directory, []))
        providers = {row["name"]: row["collections"] for row in charts["active"]}
        self.assertEqual(len(providers["Bank of Canada Valet"]), 2)
        self.assertEqual(len(providers["Statistics Sweden PxWeb"]), 1)
        self.assertIn("TAB6654", providers["Statistics Sweden PxWeb"][0]["additional_requests"][0]["url"])
        self.assertEqual({r["kind"] for r in refs["other_inputs"]}, {"Published file", "Published table"})
