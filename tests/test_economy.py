"""Offline checks for direct agency data, including historical editions."""
import io
import sys
import unittest
import zipfile
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from archive import DATA, read
from drawers.economy import bls, board, months, records


class Economy(unittest.TestCase):
    def test_exact_monthly_bls_rows(self):
        raw = b"""series_id year period value footnote_codes
LNS1 2020 M01 3.5 P
LNS1 2020 M02 - 9
LNS1 2020 M13 5
LNS1Q 2020 M01 9
LNS1 2020 Q01 8
"""
        self.assertEqual(bls(io.BytesIO(raw), ["LNS1"]), {"LNS1": {"2020-01-01": 3.5}})
        for extra in (b"LNS1 2020 M01 5", b"LNS1 2020 M02 NaN"):
            with self.assertRaises(ValueError):
                bls(io.BytesIO(raw + extra), ["LNS1"])

    def test_pair_before_averaging_and_omit_missing_days(self):
        a = {"2020-01-01": 2, "2020-01-02": 4, "2020-01-04": 9}
        b = {"2020-01-01": 3, "2020-01-02": 6, "2020-01-03": 7}
        self.assertEqual(list(months([a, b], True)), [("2020-01", -1.5, 2)])
        with self.assertRaises(ValueError):
            list(months([a], False))

    def test_board_holidays_and_unit_guard(self):
        def sample(unit, attrs=""):
            out = io.BytesIO()
            with zipfile.ZipFile(out, "w") as z:
                z.writestr("H10_data.xml", f"""
                <DataSet id="H10" xmlns="urn:test">
                  <Series SERIES_NAME="RXI_N.B.CA" UNIT="{unit}" UNIT_MULT="1" {attrs}>
                    <Obs OBS_STATUS="ND" OBS_VALUE="-9999" TIME_PERIOD="2020-01-01"/>
                    <Obs OBS_STATUS="A" OBS_VALUE="1.3" TIME_PERIOD="2020-01-02"/>
                  </Series>
                </DataSet>""")
            return out.getvalue()
        self.assertEqual(board(sample("Number"), "H10")["RXI_N.B.CA"], {"2020-01-02": 1.3})
        cad = 'CURRENCY="CAD" FX="CAD" FREQ="9"'
        self.assertEqual(board(sample("Currency", cad), "H10"), board(sample("Number"), "H10"))
        for unit, attrs in (("Percent", cad), ("Currency", ""), ("Currency", cad.replace("CAD", "USD", 1)),
                            ("Currency", cad.replace('FX="CAD"', 'FX="JPY"')),
                            ("Currency", cad.replace('FREQ="9"', 'FREQ="1"'))):
            with self.subTest(attrs=attrs), self.assertRaises(ValueError):
                board(sample(unit, attrs), "H10")

    def test_reject_unreviewed_feed_before_fetching(self):
        meta = dict(read(DATA / "loonie/about.json"), feed="https://example.org/series")
        with self.assertRaises(ValueError):
            list(records(meta, lambda *_: self.fail("unexpected fetch")))

    def test_all_saved_agency_editions_have_direct_provenance(self):
        status = read(DATA / "status.json")["drawers"]
        allowed = {"www.federalreserve.gov", "www.census.gov", "download.bls.gov"}
        keys = set("factory loonie yieldgap usjobs usstarts uswomen usemployed uscoffee useggs usgas uspower ushours".split())
        for k in keys:
            d = status[k]
            self.assertEqual(d["reader"], "economy")
            self.assertIn(urlsplit(d["feed"]).hostname, allowed)
            self.assertGreaterEqual(d["periods"], d["minimum_periods"])
            for path in (DATA / k).glob("*s.json"):
                for edition in read(path):
                    self.assertEqual(edition["source"], d["feed"])
                    self.assertEqual(edition["rows"][0]["source"], d["url"])
