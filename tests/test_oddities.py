import unittest
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from oddities import compare_period, numeric_reasons, period_end, permit_changes


def row(value, id="x", name="same", unit="kg"):
    return dict(value=value, id=id, name=name, unit=unit)


def comparisons(*rows):
    editions = [dict(observed=f"2027-01-0{i+1}T00:00:00Z", source="https://example.org",
                     hash=str(i), rows=records) for i, records in enumerate(rows)]
    return list(compare_period("lab", "2022-01", {}, editions, Counter()))


class OddityTests(unittest.TestCase):
    def test_boundaries_and_noise(self):
        for a, b, tags in [(0, 1, ["zero"]), (-1, 1, ["sign"]), (100, 10, ["scale"]),
                           (-4, -5, ["large"]), (4, 3.01, []), (1, 1+1e-14, [])]:
            self.assertEqual(numeric_reasons(a, b, False, set()), tags)
        self.assertEqual(numeric_reasons(5, 5+1e-14, True, set()), [])
        self.assertEqual(numeric_reasons(100, 99, True, set()), ["old"])
        self.assertEqual(period_end("2024-02", "month").day, 29)

    def test_return_and_definition(self):
        pairs = comparisons([row(100)], [row(101)], [row(100)], [row(500, unit="lb")], [row(101, unit="lb")])
        self.assertEqual([g["later"] for g in pairs], [2, 3, 4])
        self.assertEqual([g["hits"][0]["flags"] for g in pairs], [["return"], ["definition"], ["large"]])

    def test_spacing_blanks_and_absence(self):
        first = [row(0), row(2,"x ")]
        groups = comparisons(first, [row(None)], [row(0)])
        self.assertEqual([[r["flags"] for r in g["hits"]] for g in groups],
                         [[["space"], ["space"]], [["blank"], ["missing"]]])
        self.assertEqual(first[1]["id"], "x ")
        self.assertEqual(groups[1]["hits"][0]["x"], 0)

    def test_permits_replay(self):
        batches = [[["b","2017-01-02", None]], [["b","2017-01-03","West"]],
                   [["b",None,None]], [["b","2017-01-05",None]]]
        editions = [dict(count=int(n!=2), observed=str(n), source_sha256=str(n), changes=c)
                    for n,c in enumerate(batches)]
        groups = list(permit_changes(dict(source="city", editions=editions)))
        self.assertEqual([g["hits"][0]["flags"] for g in groups],
                         [["permit_date","permit_area"],["permit_missing"],["permit_back"]])

    def test_month_inventory_separates_capture_date_from_reporting_period(self):
        from collections import defaultdict
        import csv
        from tempfile import TemporaryDirectory
        from oddities import write_coverage
        groups = comparisons([row(100)], [row(300)])
        coverage = defaultdict(Counter)
        report = {"groups":groups, "drawers":{"lab":{"name":"=Lab", "publisher":"P", "url":"https://example.org"}}}
        ledger = {"files":[{"drawer":"lab", "observed":"2027-02-01", "accepted":False}],
                  "checks":[], "failures":[{"drawer":"lab","first":"2027-02-01"}]}
        with TemporaryDirectory() as d:
            base = Path(d)
            (base / "oddities/scan").mkdir(parents=True)
            write_coverage(base, coverage, report, ledger)
            with (base / "oddities/scan/coverage.csv").open() as f:
                a,b = csv.DictReader(f)
        self.assertEqual(a["capture_month_utc"], "2027-01")
        self.assertEqual((a["name"],a["priority_flags"],a["file_captures"]), ("'=Lab","1","0"))
        self.assertEqual((b["file_captures"],b["accepted_file_captures"],b["failure_episodes_started"]), ("1","0","1"))
