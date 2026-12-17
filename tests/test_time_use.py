"""Time-use import integrity, including retained missing cells and stable IDs."""

import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from drawers import dump, sha
from drawers.time_use import FIELDS, TAIL, GEOS, cells, minute_rows, observation


class TimeUse(unittest.TestCase):
    def setUp(self):
        self.key = "dayminutes"
        self.header = ["REF_DATE", "GEO", "DGUID", *FIELDS[self.key], *TAIL]
        self.members = [{"1": s} for s in ("Canada", "Sleep", "Ages 15+", "Everyone")]
        self.members.append({"1": "Mean", "2": "Low", "3": "High"})
        coordinates = [(f"1.1.1.1.{i}", "v" + i) for i in "123"]
        self.meta = dict(
            id=self.key,
            years=[2022],
            identity=sha(
                dump([sorted(m.items()) for m in self.members]) + dump(coordinates)
            ),
        )
        self.rows = [
            [
                "2022",
                "Canada",
                GEOS["Canada"],
                "Sleep",
                "Ages 15+",
                "Everyone",
                self.members[-1][coord[-1]],
                "Hours",
                "152",
                "units",
                "0",
                vector,
                coord,
                value,
                "",
                "",
                "",
                "1",
            ]
            for (coord, vector), value in zip(coordinates, ("3.2", "3.1", "3.3"))
        ]

    def read(self, rows):
        selected = cells(self.meta, self.members, iter([self.header, *rows]))
        return list(minute_rows(self.key, self.members, selected["2022"]))[0]

    def test_row_order_does_not_define_identity(self):
        r = self.read(self.rows[::-1])
        self.assertEqual(
            (r["id"], r["value"], r["lo"], r["hi"], r["vector"]),
            ("r1a1y1g1", 192, 186, 198, "v1"),
        )

    def test_reject_misalignment_even_with_unchanged_counts(self):
        for column, bad in (
            (1, "Ontario"),
            (2, GEOS["Quebec"]),
            (3, "Other"),
            (-7, "v411"),
            (-7, "v2"),
            (-6, "1.1.1.1.2"),
            (-5, "25.0"),
            (-3, "*"),
            (-1, "2"),
            (-11, "Percent"),
            (-9, "thousands"),
        ):
            rows = [r.copy() for r in self.rows]
            rows[0][column] = bad
            with self.subTest(column=column, bad=bad), self.assertRaises(ValueError):
                self.read(rows)
        with self.assertRaises(ValueError):
            self.read(self.rows[:-1])

    def test_bad_intervals_and_unknown_flags(self):
        self.rows[1][-5] = "3.9"
        with self.assertRaisesRegex(ValueError, "outside"):
            self.read(self.rows)
        self.rows[1][-5:-3] = ["", "F"]
        with self.assertRaisesRegex(ValueError, "Partial"):
            self.read(self.rows)
        for value, flag in (("1.2", "F"), ("", ""), ("", "A"), ("0.0", "0s")):
            self.rows[1][-5:-3] = [value, flag]
            with self.assertRaises(ValueError):
                observation(self.rows[1], True)

    def test_missing_is_not_zero(self):
        for value, flag, result in (
            ("", "F", None),
            ("", "..", None),
            ("", "0s", 0),
            ("1.7", "E", 102),
        ):
            self.rows[0][-5:-3] = [value, flag]
            self.assertEqual(observation(self.rows[0], True), (result, flag))

    def test_published_series_keep_the_same_people_and_vectors(self):
        for key, size in (("dayminutes", 3744), ("socialtime", 180)):
            folder = ROOT / "web" / "data" / key
            meta = json.loads((folder / "about.json").read_text())
            latest = json.loads((folder / "index.json").read_text())["latest"]
            self.assertEqual(sorted(latest), [str(y) + "-01" for y in meta["years"]])
            prior = None
            for period, item in sorted(latest.items()):
                records = json.loads((folder / item["file"]).read_text())
                rows = next(
                    r["rows"]
                    for r in records
                    if r["period"] == period and r["hash"] == item["hash"]
                )
                self.assertEqual(len(rows), size)
                identity = {(r["id"], r["name"], r["vector"]) for r in rows}
                self.assertEqual(len(identity), size)
                if prior is not None:
                    self.assertEqual(identity, prior)
                prior = identity
                for r in rows:
                    if r["value"] is None:
                        self.assertIn(r["flag"], ("F", "x", ".."))
                    else:
                        self.assertEqual(r["value"] % 6, 0)
                        self.assertTrue(0 <= r["lo"] <= r["value"] <= r["hi"] <= 1440)


if __name__ == "__main__":
    unittest.main()
