from hashlib import sha256
import json, sys, tempfile, unittest
from pathlib import Path
from xml.etree import ElementTree

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "scripts"))
from pictures import Pictures, gaps, insight
from plots import draw


class Feed(unittest.TestCase):
    def test_new_collection(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            (p / "stories.json").write_text('{"topics":{},"context":{},"stories":[]}')
            feed = Pictures(p)
            dates = [str(y) + "-01" for y in range(2000, 2010)]
            data = dict(
                name="Example",
                period="year",
                publisher="Publisher",
                url="https://example.com",
                terms="Open",
                licence="https://example.com",
            )
            rows = {
                "new": dict(enumerate(range(10))),
                "gap": {i: i for i in range(10) if i != 4},
                "changed": {0: 1, 1: 2, 2: 3},
                "flat": {0: 5, 1: 5, 2: 5},
            }
            feed.add(
                "fresh",
                data,
                dates,
                rows,
                {i: {"name": i} for i in rows},
                {i: "count" for i in rows},
                12,
                {"changed"},
            )
            feed.finish()
            result = json.loads((p / "feed/index.json").read_text())
            self.assertEqual(
                {r["id"]: r["game"] for r in result["cards"]},
                {"new": True, "gap": False},
            )
            for r in result["cards"]:
                payload = (p / "feed" / (r["slug"] + ".json")).read_bytes()
                self.assertEqual(r["rev"], sha256(payload).hexdigest()[:24])
                f = json.loads(payload)
                self.assertEqual(len(f["pos"]), len(rows[r["id"]]))
                ElementTree.fromstring(f["svg"])

    def test_gaps_and_paired_series(self):
        self.assertEqual(gaps(["2023-12-31", "2024-01-02"], None, "day", [0, 1]), {1})
        self.assertEqual(gaps(["2019-01", "2021-01"], 12, "year", [0, 1]), {1})
        points = [
            ["2000-01", 1, None],
            ["2001-01", 2, 4],
            ["2004-01", 2, 5],
            ["2005-01", 3, 6],
        ]
        svg, pos = draw(
            "line",
            "night",
            points,
            [0, 1, 4, 5],
            {2},
            [p[0][:4] for p in points],
            "test",
            ["A & B", "Other"],
        )
        self.assertIn("A &amp; B", svg)
        self.assertEqual(svg.count("<path "), 3)
        self.assertGreater(pos[2][0] - pos[1][0], 2 * (pos[1][0] - pos[0][0]))
        self.assertIn(
            "Other 6",
            insight(points, ["a", "b", "c", "d"], "people", "test", ["A", "Other"]),
        )

    def test_paired_legend_preserves_names_and_plot_positions(self):
        points = [["2020-01", 20, 45], ["2021-01", 32, 31], ["2022-01", 46, 27]]

        def plot(names):
            svg, pos = draw(
                "line", "ice", points, [0, 1, 2], set(), ["2020", "2021", "2022"], "test", names
            )
            keys = [
                el for el in ElementTree.fromstring(svg).findall("{*}text")
                if float(el.attrib["y"]) < 49
            ]
            self.assertEqual([el.text for el in keys], names)
            return [float(el.attrib["y"]) for el in keys], pos

        y, expected = plot(["Canada", "Norway"])
        self.assertEqual(y[0], y[1])
        for names in (
            ["Medicare Advantage and other health plans", "Original Medicare"],
            ["All items", "Food and non-alcoholic drinks"],
            ["All projects with Canadian participants", "Two or more Canadian organisations"],
        ):
            with self.subTest(names=names):
                y, pos = plot(names)
                self.assertGreaterEqual(y[1] - y[0], 20)
                self.assertEqual(pos, expected)

    def test_stories(self):
        s = json.loads((root / "web/stories.json").read_text())
        self.assertEqual(len({r["slug"] for r in s["stories"]}), len(s["stories"]))
        for r in s["stories"]:
            self.assertIn(
                r["next"], {v["slug"] for v in s["stories"] if v["slug"] != r["slug"]}
            )
            self.assertRegex(r["slug"], r"^[a-z][a-z0-9-]*$")
            self.assertTrue(r["note"] and r["label"])
