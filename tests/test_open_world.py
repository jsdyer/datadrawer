"""PWT 11.0 identity, units, missing cells and full archive reconciliation."""
from copy import deepcopy
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from archive import DATA, dump, read, sha
from drawers import open_world as pwt


class WorkbookChecks(unittest.TestCase):
    def setUp(self):
        self.header = ["countrycode", "country", "year", "rgdpo", "emp", "avh",
                       "rgdpe", "pop", "labsh", "i_outlier"]
        self.rows = [
            ["CAN", "Canada", 2022, 500, 2, 10, 400, 4, .624, "Regular"],
            ["CAN", "Canada", 2023, 660, 3, 11, 430, 5, .615, "Outlier"],
            ["KOR", "Republic of Korea", 2022, *([None] * 7)],
            ["KOR", "Republic of Korea", 2023, 200, 1, None, 170, 2, .4, "Regular"],
        ]
        self.years = range(2022, 2024)

    def panel(self, rows=None):
        return pwt.panel(self.header, self.rows if rows is None else rows, years=self.years, economies=2)

    def test_match_by_named_fields_and_country_year(self):
        data = self.panel()
        self.assertEqual(data, self.panel(list(reversed(self.rows))))
        self.assertEqual(data, pwt.panel(self.header[::-1], [r[::-1] for r in self.rows],
                                         years=self.years, economies=2))
        reading = pwt.observation("pwtoutput", "CAN", *data["CAN", 2023])
        self.assertEqual(reading["value"], 20)
        self.assertIn("outlier", reading["detail"])
        self.assertEqual(reading["inputs"], {"rgdpo": 660, "emp": 3, "avh": 11})
        self.assertEqual(pwt.observation("pwtlabour", "CAN", *data["CAN", 2022])["value"], 62.4)
        self.assertEqual(pwt.observation("pwtliving", "KOR", *data["KOR", 2023])["value"], 85)
        self.assertIsNone(pwt.observation("pwtoutput", "KOR", *data["KOR", 2023]))
        for metric in pwt.FIELDS:
            self.assertIsNone(pwt.observation(metric, "KOR", *data["KOR", 2022]))

    def test_invalid_and_ambiguous_cells_are_never_skipped(self):
        for field, wrong in (("countrycode", "Ca"), ("country", "United States"),
                             ("year", 2023), ("year", 2021), ("year", "2022"),
                             ("emp", 0), ("avh", float("nan")), ("avh", "=A1"),
                             ("rgdpo", -1), ("rgdpe", True), ("pop", None),
                             ("labsh", 1.1), ("i_outlier", "unknown")):
            with self.subTest(field=field, wrong=wrong), self.assertRaises(ValueError):
                changed = deepcopy(self.rows)
                changed[0][self.header.index(field)] = wrong
                self.panel(changed)
        for partial in (self.rows[1:], self.rows[:2] + self.rows[3:],
                        [self.rows[0][:-1], *self.rows[1:]]):
            with self.assertRaises(ValueError):
                self.panel(partial)
        self.header[-1] = "avh"
        with self.assertRaisesRegex(ValueError, "columns"):
            self.panel()

    def test_counts_alone_cannot_detect_swapped_readings(self):
        data = self.panel()
        grouped = {y: [pwt.observation("pwtoutput", "CAN", *data["CAN", y])] for y in self.years}
        meta = dict(id="pwtoutput", labels={"CAN": "Canada"}, reading_sha256=pwt.reading_digest(grouped),
                    coverage_counts=dict(source_rows=4, observations=2, missing_inputs=2))
        self.assertEqual(pwt.histories(meta, data, years=self.years), grouped)
        data["CAN", 2022], data["CAN", 2023] = data["CAN", 2023], data["CAN", 2022]
        with self.assertRaisesRegex(ValueError, "assignments"):
            pwt.histories(meta, data, years=self.years)
        data["CAN", 2022][1]["avh"] = None
        with self.assertRaisesRegex(ValueError, "coverage"):
            pwt.histories(meta, data, years=self.years)

    def test_changed_file_rejected_before_opening(self):
        with patch.object(pwt, "load_workbook") as parse:
            with self.assertRaisesRegex(ValueError, "file changed"):
                pwt.workbook(b"unreviewed replacement")
            parse.assert_not_called()


class PublishedCountryYears(unittest.TestCase):
    def test_every_edition_against_independent_workbook_readings(self):
        for key in pwt.FIELDS:
            folder = DATA / key
            meta = read(folder / "about.json")
            index = read(folder / "index.json")["latest"]
            self.assertEqual(meta["sha256"], pwt.DIGEST)
            self.assertEqual(meta["request"]["url"], pwt.SOURCE)
            self.assertEqual(set(index), {f"{y}-01" for y in pwt.YEARS})
            data = {}
            for filename in {v["file"] for v in index.values()}:
                for edition in read(folder / filename):
                    period = edition["period"]
                    if edition["hash"] != index[period]["hash"]:
                        continue
                    rows = edition["rows"]
                    self.assertEqual(edition["source"], pwt.SOURCE)
                    self.assertEqual(sha(dump([rows, edition["source"]])), index[period]["hash"])
                    self.assertEqual(len(rows), index[period]["count"])
                    self.assertEqual(len({r["id"] for r in rows}), len(rows))
                    year = int(period[:4])
                    self.assertNotIn(year, data)
                    data[year] = rows
                    for r in rows:
                        self.assertEqual(r["name"], meta["labels"][r["id"]])
                        d = {k: Decimal(str(v)) for k, v in r["inputs"].items()}
                        if key == "pwtoutput":
                            exact = d["rgdpo"] / d["emp"] / d["avh"]
                        elif key == "pwtliving":
                            exact = d["rgdpe"] / d["pop"]
                        else:
                            exact = d["labsh"] * 100
                        self.assertEqual(Decimal(str(r["value"])), exact.quantize(Decimal(".01"), ROUND_HALF_UP))
            self.assertEqual(set(data), set(pwt.YEARS))
            self.assertEqual(pwt.reading_digest(data), meta["reading_sha256"])
            self.assertEqual(sum(map(len, data.values())), meta["coverage_counts"]["observations"])
            self.assertEqual({r["id"] for rows in data.values() for r in rows}, set(meta["labels"]))
