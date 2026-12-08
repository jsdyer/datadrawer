import json, sys, unittest
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "scripts"))
from drawers.historical import records


class Yearbook(unittest.TestCase):
    def test_ice(self):
        def parse(s):
            return list(
                records(
                    dict(id="lakeice", feed="https://example.com"),
                    lambda k, u: ("year sup mic hur eri ont bas\n" + s).encode(),
                )
            )

        rows = parse("1973 1 2 3 4 5 6")
        self.assertEqual(rows[-1][1]["value"], 6)
        self.assertEqual(rows[4][1]["name"], "Lake Ontario")
        for bad in [
            "1974 1 2 3 4 5 6",
            "1973 1 2 3 4 5",
            "1973 1 2 3 4 5 101",
            "1973 1 2 3 nan 5 6",
        ]:
            with self.assertRaises(ValueError):
                parse(bad)

    def test_pinned_answers(self):
        games = json.loads((root / "web/endings.json").read_text())
        self.assertEqual(len({r["slug"] for r in games}), len(games))
        for r in games:
            self.assertEqual(r["samples"][-1][0], r["end"])
            self.assertIn(r["cut"], [s[0] for s in r["samples"]])
            self.assertIn(r["answer"], r["options"])
            self.assertEqual(len(set(r["options"])), 4)
            self.assertTrue(all(len(s[2]) == 64 for s in r["samples"]))
            self.assertTrue(r["source"].startswith("https://"))
