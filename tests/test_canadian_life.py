"""Offline checks for the four annual Statistics Canada tables."""

import csv
from decimal import Decimal
from io import BytesIO, StringIO
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from archive import DATA, dump, read, sha
from drawers import canadian_life as life
from drawers.canadian_life import Cell


def csv_text(lines):
    text = StringIO(newline="")
    csv.writer(text).writerows(lines)
    return text.getvalue().encode("utf-8-sig")


def fixture(meta, lines, end=2021):
    product = meta["product"]
    notes = [
        ["Cube Title", "Product Id", "CANSIM Id", "URL", "Cube Notes", "Archive Status",
         "Frequency", "Start Reference Period", "End Reference Period", "Total number of dimensions"],
        [meta["table_title"], product, "", meta["url"], "", "CURRENT - public", "Annual",
         "2020-01-01", f"{end}-01-01", "1"],
        [], ["Dimension ID", "Dimension name", "Dimension Notes", "Dimension Definitions"],
        ["1", "Geography", "", ""], [],
        ["Dimension ID", "Member Name", "Classification Code", "Member ID",
         "Parent Member ID", "Terminated", "Member Notes", "Member Definitions"],
        *[["1", f"City, {n}", "", str(n), "", "", "", ""] for n in range(1, 4)],
        [], ["Symbol Legend"],
    ]
    buf = BytesIO()
    with ZipFile(buf, "w") as z:
        # Footnotes after the identity tables can contain unescaped HTML.
        z.writestr(product + "_MetaData.csv", csv_text(notes) + b'1,"example href="addr" link"\r\n')
        z.writestr(product + ".csv", csv_text([["REF_DATE", "GEO", "DGUID", *life.TAIL], *lines]))
    return buf.getvalue()


def reading(year, place, amount):
    return [str(year), f"City, {place}", f"id{place}", "Rate", "257", "units", "0",
            f"v100{place}", str(place), amount, "", "", "", "1"]


class SourceChecks(unittest.TestCase):
    def setUp(self):
        self.meta = read(DATA / "cavacancy/about.json")
        self.lines = [reading(2020, 1, "2.5"), reading(2020, 2, "0.0"),
                      reading(2021, 1, "1.7"), reading(2021, 2, "0.0")]
        history, _, identities = life.unpack(self.meta, fixture(self.meta, self.lines))
        self.meta["inventory"] = life.inventory(history, identities, 2021)

    def results(self, lines, end=2021):
        fetch = Mock(return_value=fixture(self.meta, lines, end))
        rows = list(life.records(self.meta, fetch))
        fetch.assert_called_once_with("cavacancy", self.meta["feed"])
        return {(year, r["id"]): r["value"] for year, r in rows}

    def test_rows_can_move_and_values_can_be_revised(self):
        self.assertEqual(self.results(self.lines[::-1]), {("2021", "v1"): -0.8, ("2021", "v2"): 0})
        self.lines[2][9] = "4.0"
        self.assertEqual(self.results(self.lines)["2021", "v1"], 1.5)

    def test_new_area_does_not_borrow_an_earlier_rate(self):
        self.lines.extend([reading(2022, 2, "0.0"), reading(2022, 1, "2.5"), reading(2022, 3, "3.7")])
        data = self.results(self.lines, 2022)
        self.assertEqual(data["2022", "v1"], 0.8)
        self.assertIsNone(data["2022", "v3"])
        with self.assertRaisesRegex(ValueError, "dropped"):
            self.results(self.lines[:4] + self.lines[5:], 2022)

    def test_equal_count_wrong_geography_or_vector_must_stop(self):
        with self.assertRaisesRegex(ValueError, "coordinate"):
            self.results(self.lines[:3] + [reading(2021, 3, "1.1")])
        self.lines[0][7], self.lines[1][7] = self.lines[1][7], self.lines[0][7]
        with self.assertRaisesRegex(ValueError, "identity"):
            self.results(self.lines)
        self.lines[2][7], self.lines[3][7] = self.lines[3][7], self.lines[2][7]
        with self.assertRaisesRegex(ValueError, "vector"):
            self.results(self.lines)

    def test_duplicate_malformed_blank_date_and_unit_checks(self):
        for ix, broken in ((1, "Other, 1"), (2, "id9"), (3, "Dollars"), (6, "3"), (7, "v1002"),
                           (8, "2"), (9, ""), (9, "-1.0"), (9, "NaN"), (10, "x"),
                           (11, "unknown"), (12, "t"), (13, "0")):
            with self.subTest(field=ix, value=broken), self.assertRaises(ValueError):
                lines = [r[:] for r in self.lines]
                lines[0][ix] = broken
                self.results(lines)
        with self.assertRaisesRegex(ValueError, "Missing year"):
            self.results(self.lines, 2022)
        with self.assertRaisesRegex(ValueError, "CSV record"):
            self.results(self.lines + [["2021", "short"]])

    def test_suppression_is_a_gap_in_both_adjacent_comparisons(self):
        self.lines[2][9:11] = ["", "x"]
        self.lines += [reading(2022, 1, "3.0"), reading(2022, 2, "1.0")]
        results = self.results(self.lines, 2022)
        self.assertIsNone(results["2021", "v1"])
        self.assertIsNone(results["2022", "v1"])
        self.assertEqual(results["2022", "v2"], 1)


class Calculations(unittest.TestCase):
    def test_repeated_area_names_and_unusable_rents(self):
        names = [{"1": ("Town", "t"), "2": ("Town", "")}]
        cells = {(g, "4", u): Cell("v" + g + u, Decimal(600)) for u in "1234" for g in names[0]}
        cells["2", "4", "3"] = Cell("v23", Decimal(550))
        former, active = life.rents(2020, cells, names, {})
        self.assertNotEqual(former["name"], active["name"])
        self.assertEqual((former["value"], active["value"]), (0, -50))
        for source in (Cell("v23", 0), Cell("v23", None, "too unreliable to publish")):
            cells["2", "4", "3"] = source
            self.assertIsNone(list(life.rents(2020, cells, names, {}))[1]["value"])
        del cells["2", "4", "3"]
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            list(life.rents(2020, cells, names, {}))

    def test_housing_shares_need_two_levels_of_totals(self):
        names = [{"1": ("Canada", ""), "2": ("Province", "")}]
        cells = {(g, "1", str(i)): Cell("v" + g + str(i), Decimal(n))
                 for g in names[0] for i, n in enumerate([3, 1, 0, 2, 0, 2], 1)}
        result = list(life.housing(2020, cells, names, {}))
        self.assertEqual(len(result), 8)
        self.assertEqual(result[-1]["value"], 66.67)
        cells["1", "1", "6"] = Cell("v16", Decimal(1))
        with self.assertRaisesRegex(ValueError, "Components"):
            list(life.housing(2020, cells, names, {}))
        cells["1", "1", "5"] = Cell("v15", Decimal(1))
        with self.assertRaisesRegex(ValueError, "Provincial"):
            list(life.housing(2020, cells, names, {}))

    def test_wage_measure_and_population_scope(self):
        members = [{"1": ("Canada", "")}, {}, {}, {}, {}, {"1": ("15+", "")}]
        cells = {tuple(k): Cell("v" + k, Decimal("11.25")) for k in
                 ("121111", "141111", "121211", "121121", "151111", "122211")}
        actual = {r["id"]: r["name"] for r in life.wages(2024, cells, members, {})}
        self.assertEqual(set(actual), {"v121111", "v141111", "v121211"})
        self.assertIn("Median", actual["v141111"])
        self.assertIn("union coverage", actual["v121211"])

    def test_checked_archives_union_latest_hashes_and_defaults(self):
        for key in life.READERS:
            with self.subTest(drawer=key):
                folder = DATA / key
                meta, index = read(folder / "about.json"), read(folder / "index.json")
                self.assertGreaterEqual(len(index["latest"]), meta["minimum_periods"])
                buckets = {item["file"] for item in index["latest"].values()}
                saved = {(v["period"], v["hash"]): v for f in buckets for v in read(folder / f)}
                for period, item in index["latest"].items():
                    v = saved[period, item["hash"]]
                    rows = v["rows"]
                    self.assertEqual(sha(dump([rows, v["source"]])), item["hash"])
                    self.assertEqual(len(rows), item["count"])
                    self.assertEqual(len({r["id"] for r in rows}), len(rows))
                    self.assertIn(meta["default"], {r["id"] for r in rows})
                    if key == "cahousing":
                        self.assertAlmostEqual(sum(r["value"] for r in rows if r["id"].startswith("h1-")),
                                               100, delta=.021)


if __name__ == "__main__":
    unittest.main()
