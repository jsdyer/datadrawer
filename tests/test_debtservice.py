"""The StatCan reader must match dates, labels and amounts even when rows move."""
import csv
from io import BytesIO, StringIO
import json
from pathlib import Path
import sys
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from drawers import debtservice as d

DATA = ROOT / "web/data/debtservice"
META = json.loads((DATA / "about.json").read_text())


def sheet(rows):
    stream = StringIO(newline="")
    csv.writer(stream).writerows(rows)
    return stream.getvalue().encode("utf-8-sig")


def release(mutate=lambda records: None):
    # Two intentionally different series. Dollar amounts use a denominator of
    # 10,000 in one block and 5,000 in the other. These are synthetic fixtures.
    meta = [["Cube Title"], ["Debt service indicators of households, national balance sheet accounts",
                            "11100065", "", META["url"], "", "CURRENT - test", "Quarterly",
                            "1990-01-01", "1990-01-01", "3"],
            [], ["Dimension ID", "Member Name"], [1, "Canada", "", 1, "", ""]]
    for j, name in d.ADJUSTMENTS.items():
        meta.append([2, name, "", j, "", ""])
    for i in range(1, 30):
        meta.append([3, d.LABELS[i], "", i, {29: 21, 28: 27}.get(i, ""), ""])
    records = []
    for j in (1, 2):
        values = [0] * 30
        values[10:22] = [10000 // j - 500, 500, 10000 // j, 1200, 800, 400, 700, 450, 250, 500, 350, 150]
        values[29] = 100
        for i in range(1, 30):
            if i in d.PAYMENT:
                units = ["Ratio", "270", "units", 0]
                value = f"{100 * values[d.PAYMENT[i]] / values[12]:.2f}"
            else:
                units = ["Dollars", "81", "millions", 6]
                value = str(values[i])
            records.append(["1990-01", "Canada", "2016A000011124", d.ADJUSTMENTS[j], d.LABELS[i],
                            *units, d.vector(j, i), f"1.{j}.{i}", value, "", "", "", 2 if i in d.PAYMENT else 0])
    mutate(records)
    stream = BytesIO()
    with ZipFile(stream, "w") as z:
        z.writestr("11100065.csv", sheet([d.HEADER, *records]))
        z.writestr("11100065_MetaData.csv", sheet(meta))
    return stream.getvalue()


def parse(payload):
    return d.unpack(dict(META, minimum_periods=1), payload)


class DebtServiceTests(unittest.TestCase):
    def test_all_saved_ratios_still_match_their_numerators(self):
        index = json.loads((DATA / "index.json").read_text())["latest"]
        self.assertGreaterEqual(len(index), 147)
        buckets = {name: json.loads((DATA / name).read_text()) for name in {e["file"] for e in index.values()}}
        expected = ["v1001696804", "v1001696805", "v1001696806", "v1001696810",
                    "v1001696811", "v1001696812", "v1001757403"]
        for period, info in index.items():
            entry, = [e for e in buckets[info["file"]] if e["period"] == period and e["hash"] == info["hash"]]
            self.assertEqual(entry["source"], META["feed"])
            rows = entry["rows"]
            self.assertEqual([r["payment_vector"] for r in rows], expected)
            self.assertEqual([r["id"] for r in rows], [f"v{1001696813+i}" for i in range(7)])
            self.assertEqual(len({r["income_millions"] for r in rows}), 1)
            for r in rows:
                self.assertAlmostEqual(r["value"], 100*r["payment_millions"]/r["income_millions"], delta=.005)

    def test_reordering_and_only_adjusted_ratios(self):
        self.assertEqual(parse(release()), parse(release(list.reverse)))
        records = parse(release())["1990-01"]
        self.assertEqual([r["value"] for r in records], [12, 8, 4, 5, 3.5, 1.5, 1])
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            d.unpack(META, release())

    def test_identity_swaps_units_and_amounts(self):
        for line, column, replacement in [
            (21, 9, "v1001696841"), (21, 10, "1.1.23"), (21, 4, d.LABELS[25]), (21, 3, "Unadjusted"),
            (21, 11, "12.01"), (21, 11, ""), (21, 12, "x"), (21, 15, 3),
            (28, 11, "350"), (20, 11, "149"), (9, 11, "9501"), (11, 7, "units"),
            (0, 0, "1990-02"), (49, 9, "v1001696813"),
        ]:
            with self.subTest(line=line, column=column), self.assertRaises(ValueError):
                parse(release(lambda rows: rows[line].__setitem__(column, replacement)))

    def test_partial_and_duplicated_release(self):
        with self.assertRaisesRegex(ValueError, "Missing"):
            parse(release(lambda rows: rows.pop(10)))
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            parse(release(lambda rows: rows.append(rows[8])))
