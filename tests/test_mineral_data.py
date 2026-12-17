"""Reject changed geography, products, scales, duplicates and unbalanced flows."""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from drawers import mineral_data as m  # noqa: E402

MONTH = "2022-05"


def records(key):
    yield m.BASE + m.DIMENSIONS[key] + m.TAIL
    for coord, (_, vector, _, product, digits) in m.definitions(key):
        value = "2001" if key == m.VOLUME else "0.0"
        yield [MONTH, "Canada", "2021A000011124", *product, vector, coord, value, "", "", "", digits]


def parse(key, data):
    return m.select_rows({"id": key}, [MONTH], iter(data))[MONTH]


class MineralData(unittest.TestCase):
    def test_volume_scale_missing_and_zero(self):
        data = list(records(m.VOLUME))
        data[3][-5:-3] = ["", "x"]
        data[4][-5] = "0"
        data[5][-4] = "p"
        month = parse(m.VOLUME, data)
        self.assertEqual(month["AL"]["value"], 2001)
        self.assertEqual(month["CO"]["value"], 2.001)
        self.assertIsNone(month["COR"]["value"])
        self.assertEqual(month["COR"]["detail"], "Suppressed for confidentiality")
        self.assertEqual(month["CUC"]["value"], 0)
        self.assertEqual(month["CU"]["detail"], "Preliminary")

    def test_reject_invalid_rows(self):
        for pos, value in ((0, "2022-06"), (1, "Ontario"), (2, "CA"), (3, "Other ore"),
                           (4, "Stocks"), (5, "Kilograms"), (-7, "v0"), (-6, "1.999.1"),
                           (-5, "NaN"), (-5, "-1"), (-5, "1.3"), (-5, ""), (-4, "x"),
                           (-4, "?"), (-3, "*"), (-2, "t"), (-1, "1")):
            with self.subTest(field=pos, value=value):
                data = list(records(m.VOLUME))
                data[1][pos] = value
                with self.assertRaises(ValueError):
                    parse(m.VOLUME, data)

    def test_reject_missing_duplicate_and_incomplete_records(self):
        for key in [m.VOLUME, m.TRADE]:
            data = list(records(key))
            for bad in (data[1:], data[:-1], data + [data[-1]], data + [data[1][:-1]]):
                with self.assertRaises(ValueError):
                    parse(key, bad)

    def test_trade_directions_classification_and_rounding(self):
        data = list(records(m.TRADE))
        month = parse(m.TRADE, data)
        self.assertEqual(month["X152"]["vector"], "v1566910915")
        self.assertEqual(month["M152"]["vector"], "v1566910309")
        month["M152"]["value"] = .3  # Six rounded terms with 0.05 possible error each.
        m.check_sums(month)
        month["M152"]["value"] = .4
        with self.assertRaisesRegex(ValueError, "MC131"):
            m.check_sums(month)
        for pos, value in ((3, "Export"), (4, "Balance of payments"), (5, "Seasonally adjusted"),
                           (6, "Iron ores and concentrates [151]"), (9, "thousands"), (-1, "0")):
            data = list(records(m.TRADE))
            data[1][pos] = value
            with self.assertRaises(ValueError):
                parse(m.TRADE, data)

    def test_monthly_metadata_and_truncation(self):
        meta = json.loads((ROOT / "web/data/cametals/about.json").read_text())
        head = [meta["table_title"], meta["product"], "", meta["url"], "", "CURRENT - Monthly",
                "Monthly", "2020-01-01", "2026-09-01", "3"]
        self.assertEqual(len(m.reference_months(meta, head)), 81)
        for pos, v in [(1, "00000000"), (6, "Annual"), (7, "2020-02-01"), (8, "2024-01-01"),
                       (8, "2026-09-30"), (8, "2999-01-01")]:
            with self.assertRaises(ValueError):
                m.reference_months(meta, head[:pos] + [v] + head[pos + 1:])

    def test_all_saved_months_and_trade_subtotals(self):
        for key in (m.TRADE, m.VOLUME):
            base = ROOT / "web" / "data" / key
            latest = json.loads((base / "index.json").read_text())["latest"]
            expected = {spec[0]: spec[1] for _, spec in m.definitions(key)}
            seen = set()
            for f in {d["file"] for d in latest.values()}:
                for doc in json.loads((base / f).read_text()):
                    period = doc["period"]
                    if latest[period]["hash"] != doc["hash"]:
                        continue
                    self.assertNotIn(period, seen)
                    seen.add(period)
                    rows = doc["rows"]
                    self.assertEqual(len(rows), len(expected))
                    self.assertEqual({r["id"]: r["vector"] for r in rows}, expected)
                    for row in rows:
                        self.assertEqual(row["value"] is None, row["status"] in m.MISSING)
                    if key == m.TRADE:
                        m.check_sums({r["id"]: r for r in rows})
            self.assertEqual(seen, set(latest))
