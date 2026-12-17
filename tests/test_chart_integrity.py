"""Damage the output after generation, without relying on the chart builder."""
from hashlib import sha256
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from archive import save
from chart_integrity import audit_charts


class ChartIntegrity(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.feed = self.root / "feed"
        data = self.root / "data"
        self.dates = ["2019-01", "2020-01", "2022-01", "2023-01"]
        a, b = self.dates[0], self.dates[-1]
        save(data / "status.json", {"drawers": {"rent": dict(minutes=60, unit="CAD", periods=4)}})
        self.story = dict(k="rent", id="a", other="b")
        save(self.root / "stories.json", dict(stories=[self.story], comparisons={"rent": {}}))
        self.cards = []
        self.lookup = {"a": ["Town A", {}], "b": ["Town B", {}]}
        dates, editions = {}, []
        for i, t in enumerate(self.dates):
            rows = [dict(id="a", name="Town A", value=i), dict(id="b", name="Town B", value=9-i if i else None)]
            self.lookup["a"][1][t] = i
            if i:
                self.lookup["b"][1][t] = 9-i
            dates[t] = dict(file="history.json", hash="current")
            editions.append(dict(period=t, rows=rows, hash="current"))
        save(data / "rent/index.json", dict(latest=dates))
        save(data / "rent/history.json", [dict(period=a, rows=[], hash="earlier")] + editions)
        self.docs = {}
        for key in ("a", "b"):
            self.cards.append(dict(slug=key, k="rent", id=key, title=key, start=a if key == "a" else self.dates[1], end=b))
            params = "a&compare=b&from=" + a if key == "a" else "b&from=" + self.dates[1]
            points = [[t, i, 9-i if i else None] if key == "a" else [t, 9-i]
                      for i, t in enumerate(self.dates) if i or key == "a"]
            self.docs[key] = dict(slug=key, title=key, unit="CAD", points=points, comparison=dict(file="choices.json"),
                                  other="b" if key == "a" else None,
                                  record="?drawer=rent&id=" + params + "&to=" + b + "#explore")

    def check(self):
        for card in self.cards:
            path = self.feed / (card["slug"] + ".json")
            save(path, self.docs[card["slug"]])
            # Recompute the checksum so the semantic check must catch the damage.
            card["rev"] = sha256(path.read_bytes()).hexdigest()[:24]
        save(self.feed / "choices.json", self.lookup)
        save(self.feed / "index.json", dict(cards=self.cards, groups={"rent": {}}))
        return audit_charts(self.root)

    def test_sparse_dates_missing_secondary_and_real_zero(self):
        self.assertEqual(self.check(), dict(cards=2, cells=11, comparisons=1))

    def test_correct_numbers_cannot_hide_swapped_place_names(self):
        self.cards[0]["seriesNames"] = ["Town A", "Town B"]
        self.check()
        self.cards[0]["seriesNames"].reverse()
        with self.assertRaisesRegex(ValueError, "Search labels"):
            self.check()

    def test_equal_size_series_swap(self):
        self.docs["a"]["points"][2][1:] = [7, 2]
        with self.assertRaisesRegex(ValueError, "Reading differs"):
            self.check()

    def test_missing_point_is_not_zero(self):
        self.docs["a"]["points"][0][2] = 0
        with self.assertRaisesRegex(ValueError, "Reading differs"):
            self.check()

    def test_no_silent_shift_to_another_year(self):
        self.docs["a"]["points"][1][0] = "2021-01"
        with self.assertRaisesRegex(ValueError, "chart dates"):
            self.check()

    def test_comparison_lookup_and_link_keep_identities(self):
        self.lookup["a"], self.lookup["b"] = self.lookup["b"], self.lookup["a"]
        with self.assertRaisesRegex(ValueError, "Comparison choices"):
            self.check()
        self.docs["a"]["record"] = self.docs["b"]["record"]
        with self.assertRaisesRegex(ValueError, "archive link"):
            self.check()

    def test_whole_card_lost(self):
        self.cards.pop()
        with self.assertRaisesRegex(ValueError, "Series missing"):
            self.check()

    def test_dated_sources_keep_a_stable_order(self):
        for field in ("documents", "pages"):
            with self.subTest(field=field):
                self.docs["a"][field] = {"2022-01": ["later"], "2019-01": ["earlier"]}
                with self.assertRaisesRegex(ValueError, "Unordered source dates in " + field):
                    self.check()
                del self.docs["a"][field]
