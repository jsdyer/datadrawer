"""The published comparison can be checked offline without distributing the UBC file."""

import csv
import io
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from archive import DATA, sha
from permit_comparison import HEADER, baseline, compare, differences, parse_november, stage_counts


class PermitComparison(unittest.TestCase):
    def test_published_comparison_uses_first_city_edition(self):
        raw = (DATA.parent / "oddities/permit-dates.csv").read_bytes()
        self.assertEqual(sha(raw), "0191d8514ef51dc142f463314f042cd4a28e7d29aa5b9da65e9fb403dac313d5")
        header, *rows = csv.reader(io.StringIO(raw.decode("utf-8")))
        self.assertEqual(tuple(header), HEADER)
        city = baseline()
        self.assertEqual(len(city), 53170)
        self.assertEqual(len(rows), 433)
        self.assertEqual([k for k, _, _ in rows], sorted({k for k, _, _ in rows}))
        self.assertEqual(sum(a[:7] != b[:7] for _, a, b in rows), 431)
        self.assertEqual(sum(a[:4] != b[:4] for _, a, b in rows), 230)
        self.assertEqual(sum(max(a, b) < "2026-01-01" for _, a, b in rows), 401)
        self.assertEqual(sum(b < a for _, a, b in rows), 213)
        self.assertEqual(sum(b > a for _, a, b in rows), 220)
        pairs = {k: (a, b) for k, a, b in rows}
        self.assertEqual(pairs["BU468027"], ("2017-06-07", "2017-01-11"))
        self.assertEqual(pairs["BP-2021-03085"], ("2022-02-09", "2022-05-13"))
        self.assertNotIn("BU467876", pairs)
        self.assertEqual(city["BU467876"], "2019-09-18")
        self.assertEqual(differences({k: a for k, a, _ in rows}, city), list(map(tuple, rows)))

    def test_compare_only_shared_changed_ids_and_ignore_other_columns(self):
        sample = ('permitnumber;issuedate;yearmonth;description\r\n'
                  'BP-2;2020-01-01;2020-01;"one;two\r\nthree"\r\n'
                  'BP-1;2017-03-02;2017-03;sample\r\nBP-3;2019-01-01;2019-01;old\r\n')
        earlier = parse_november(io.StringIO(sample))
        later = {"BP-1": "2017-03-01", "BP-2": "2020-01-01", "BP-4": "2026-01-01"}
        self.assertEqual(differences(earlier, later), [("BP-1", "2017-03-02", "2017-03-01")])

    def test_stage_words_and_shared_denominators(self):
        sample = ('permitnumber;issuedate;yearmonth;projectdescription\n'
                  'A;2017-01-02;2017-01;"stage 2;\nSTAGE 1"\n'
                  'B;2017-01-02;2017-01;Stage 1 Stage 20\n'
                  'C;2017-01-02;2017-01;Stage 1 + stage 2\n'
                  'D;2017-01-02;2017-01;Backstage 1 Stage 2\n'
                  'E;2017-01-02;2017-01;Stage 1 stage 2\n'
                  'G;2017-01-02;2017-01;Stage #1 Stage #2\n'
                  'H;2017-01-02;2017-01;Stage I stage II\n'
                  'J;2017-01-02;2017-01;Stage one stage two\n'
                  'K;2017-01-02;2017-01;Stage1 Stage  IIa\n')
        stages, variants = set(), set()
        earlier = parse_november(io.StringIO(sample), stages, variants)
        self.assertEqual(stages, {"A", "C", "E"})
        self.assertEqual(variants, stages | {"G", "H", "J"})
        later = {"A": "2017-01-01", "B": "2017-01-05", "C": earlier["C"],
                 "D": earlier["D"], "F": "2017-05-11"}
        self.assertEqual(stage_counts(earlier, later, stages), ((1, 2), (1, 2)))

    def test_unreviewed_csv_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "raw_data.csv"
            path.write_bytes(b"permitnumber;issuedate;yearmonth\nBU1;2020-02-01;2020-02\n")
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                compare(path)

    def test_reject_duplicate_or_malformed_inputs(self):
        valid = "permitnumber;issuedate;yearmonth\nBU1;2020-02-01;2020-02\n"
        for text in [valid + "BU1;2020-03-01;2020-03", valid.replace("BU1", " BU1"),
                     valid.replace("02-01", "02-31"), valid.replace("02-01", "03-01"),
                     valid + "BU2;2020-03-01", valid.replace("issuedate", "yearmonth")]:
            with self.subTest(text=text), self.assertRaises(ValueError):
                parse_november(io.StringIO(text))
