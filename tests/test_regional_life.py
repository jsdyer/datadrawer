"""Reject incomplete or misleading Nova Scotia trend updates before writing a period."""
import csv
import io
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from archive import DATA, dump, read, save, sha
from drawers import regional_life as ns


def example(key, coverage, records, reorder=False):
    """Small CSV and equivalent provider metadata, independent of the saved release."""
    meta = read(DATA / key / "about.json")
    meta["minimum_periods"] = 1
    out = io.StringIO()
    writer = csv.writer(out)
    fields = ns.HEADERS[key]
    if reorder:
        writer.writerow(fields[::-1])
        writer.writerows(item[::-1] for item in reversed(records))
    else:
        writer.writerow(fields)
        writer.writerows(records)
    columns = []
    for i, name in enumerate(fields):
        blanks = sum(not item[i] for item in records)
        counts = dict(count=str(len(records)), null=str(blanks), non_null=str(len(records) - blanks))
        columns.append(dict(name=name, cachedContents=counts))
    info = dict(id=meta["view"], license={"name": "Nova Scotia Open Government Licence"},
                columns=columns, rowsUpdatedAt=1735696800,
                metadata={"custom_fields": {"Detailed Metadata": {"Time Period Coverage": coverage}}})
    return meta, out.getvalue().encode(), dump(info).encode()


class RegionalLifeTests(unittest.TestCase):
    def test_real_captures_reconcile_to_their_latest_archived_rows(self):
        for key in ns.HEADERS:
            with self.subTest(key=key):
                folder = DATA / key
                meta = read(folder / "about.json")
                index = read(folder / "index.json")
                receipt = index["source_check"]
                self.assertFalse(index["errors"])
                self.assertEqual(receipt["source_rows"], sum(receipt[field] for field in (
                    "excluded_rows", "duplicate_rows", "combined_rows", "pending_rows", "output_rows")))
                self.assertEqual(receipt["periods"], len(index["latest"]))
                self.assertGreaterEqual(receipt["periods"], meta["minimum_periods"])
                self.assertIn(meta["default"], meta["labels"])
                latest = {t: ref["hash"] for t, ref in index["latest"].items()}
                groups = {e["period"]: e["rows"] for f in {r["file"] for r in index["latest"].values()}
                          for e in read(folder / f) if latest[e["period"]] == e["hash"]}
                ns.preserve(folder, groups, index)
                self.assertEqual(receipt["output_rows"], sum(len(v) for v in groups.values()))
                self.assertEqual(receipt["blank_rows"], sum(
                    item["value"] is None for values in groups.values() for item in values))
                for values in groups.values():
                    self.assertEqual({item["id"] for item in values}, set(meta["labels"]))
                    self.assertEqual(len(values), len(meta["labels"]))

    def test_boardings_repeat_and_missing_month_do_not_become_more_passengers(self):
        data = [["Sep 2024", "223,000"], ["Nov 2024", "112,000"], ["Sep 2024", "223,000"]]
        first, receipt = ns.parse(*example("nsboardings", "Sep 2024 - Nov 2024", data))
        second, _ = ns.parse(*example("nsboardings", "Sep 2024 - Nov 2024", data, True))
        self.assertEqual(first, second)
        self.assertEqual(receipt["duplicate_rows"], 1)
        self.assertEqual(receipt["missing_periods"], ["2024-10"])
        self.assertNotIn("2024-10", first)
        self.assertEqual(first["2024-09"][0]["value"], 223000)
        data[-1][-1] = "222,000"
        with self.assertRaisesRegex(ValueError, "Conflicting"):
            ns.parse(*example("nsboardings", "Sep 2024 - Nov 2024", data))
        with self.assertRaisesRegex(ValueError, "month missing"):
            ns.parse(*example("nsboardings", "Sep 2024 - Dec 2024", data[:2]))

    def test_catalogue_disagrees_with_partial_csv_or_changed_schema(self):
        meta, body, info = example("nsboardings", "Jan 2020 - Feb 2020",
                                   [["Jan 2020", "1,000"], ["Feb 2020", "2,000"]])
        with self.assertRaisesRegex(ValueError, "row or blank"):
            ns.parse(meta, body.rsplit(b"Feb", 1)[0], info)
        with self.assertRaisesRegex(ValueError, "row or blank"):
            ns.parse(meta, body.replace(b'"2,000"', b''), info)
        with self.assertRaisesRegex(ValueError, "width"):
            ns.parse(meta, body.replace(b'"2,000"', b'2,000'), info)
        with self.assertRaisesRegex(ValueError, "malformed"):
            ns.parse(meta, body.replace(b'2,000', b'2,00'), info)
        with self.assertRaisesRegex(ValueError, "columns"):
            ns.parse(meta, body.replace(b"Month/Year", b"Field"), info)
        with self.assertRaisesRegex(ValueError, "licence"):
            ns.parse(meta, body, info.replace(b"Government Licence", b"Licence"))

    def test_region_level_estimates_preserve_nulls_and_check_independent_total(self):
        data = [["Province", "April 2021", "1%", "10,000"], ["Halifax Metro", "April 2021", "1%", "7,000"],
                ["Eastern Shore", "April 2021", "0%", ""], ["New district", "April 2021", "0%", "3,000"]]

        def parse():
            meta, body, info = example("nsroomnights", "Apr 2021 - Apr 2021", data)
            meta["labels"] = {"province":"Nova Scotia", "halifax":"Halifax Metro",
                              "eastern":"Eastern Shore", "new":"New district"}
            return ns.parse(meta, body, info)

        groups, receipt = parse()
        self.assertEqual(receipt["blank_rows"], 1)
        self.assertIsNone(groups["2021-04"][0]["value"])
        data[2][3] = "0"
        self.assertEqual(parse()[0]["2021-04"][0]["value"], 0)
        data[3][3] = "15,000"
        with self.assertRaisesRegex(ValueError, "provincial total"):
            parse()
        data.pop(3)
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            parse()

    def test_country_and_region_inversions_do_not_change_series(self):
        data = [[mode, "April 2021", "Canada", "Ontario", "4,100"] for mode in ("Air", "Road")]
        data.append(["Air", "April 2021", "Germany", "Overseas", "1,000"])

        def parse():
            meta, body, info = example("nsvisits", "Apr 2021 - Apr 2021", data)
            meta.update(origins={"ontario":"Ontario"}, labels={"ontario-air":"Air", "ontario-road":"Road"})
            return ns.parse(meta, body, info)

        groups, receipt = parse()
        self.assertEqual((receipt["swapped_rows"], receipt["excluded_rows"]), (2, 1))
        data[0][2:4] = ["Ontario", "Canada"]
        self.assertEqual(parse()[0], groups)
        data[1][0] = "Air"
        with self.assertRaisesRegex(ValueError, "duplicate"):
            parse()

    def test_cruise_seasons_use_the_printed_months_and_hold_back_partial_years(self):
        data = []
        for year in range(2007, 2020):
            data.extend([str(year), str(q), window, port, "1,000"]
                        for q, window in enumerate(ns.SEASON, 1) for port in ns.PORTS)
        for port in ns.PORTS:
            data.extend([["2022", "", "Apr-Aug", port, "2,000"], ["2022", "", "Sep-Nov", port, "1,000"],
                         ["2023", "", "Apr-Jun", port, "1,000"]])
        groups, receipt = ns.parse(*example("nscruise", "Apr 2007 - Jun 2023", data))
        self.assertEqual(groups["2022-01"][0]["value"], 3000)
        self.assertEqual(groups["2022-01"][0]["detail"], "Apr-Aug + Sep-Nov")
        self.assertEqual(receipt["pending_rows"], 2)
        self.assertNotIn("2020-01", groups)
        self.assertNotIn("2023-01", groups)
        del data[0]
        with self.assertRaisesRegex(ValueError, "windows"):
            ns.parse(*example("nscruise", "Apr 2007 - Jun 2023", data))

    def test_an_existing_row_cannot_silently_go_blank_or_change_identity(self):
        rows = [ns.row("ontario-air", "Ontario by air", 3500)]
        period = "2021-03"
        source = "https://example.org/"
        digest = sha(dump([rows, source]))
        index = dict(latest={period:dict(file="2020s.json", hash=digest, count=1)})
        with TemporaryDirectory() as root:
            file = Path(root) / "2020s.json"
            save(file, [dict(period=period, rows=rows, source=source, hash=digest)])
            ns.preserve(Path(root), {period:[dict(rows[0], value=4000)]}, index)
            for changed in (dict(rows[0], value=None), dict(rows[0], id="ontario-road")):
                with self.assertRaisesRegex(ValueError, "coverage lost"):
                    ns.preserve(Path(root), {period:[changed]}, index)
            corrupt = read(file)
            corrupt[0]["rows"][0]["value"] = 200
            save(file, corrupt)
            with self.assertRaisesRegex(ValueError, "Damaged"):
                ns.preserve(Path(root), {period:rows}, index)
