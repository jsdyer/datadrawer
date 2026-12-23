"""Check year-end alignment, source definitions and public banknote fields."""

from pathlib import Path
import json
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from drawers import bojcompare as b
from archive_integrity import check_edition


def canada():
    labels = ["$ 1", "$ 2", "$ 5", "$ 10", "$ 20", "$ 25", "$ 50", "$ 100", "$ 500", "$ 1,000",
              "Total Bank of Canada"]
    details = {"K1"+c: dict(label=v, description="Notes issued by - Bank of Canada", dateFormat="annual")
               for c, v in zip("ABCDEFGHIJK", labels)}
    amounts = [1, 2, 3, 4, 20, 1, 6, 60, 1, 2, 100]
    values = {code: {"v": str(n)} for code, n in zip(details, amounts)}
    return dict(seriesDetail=details, observations=[dict(d=f"{year}-01-01", **values) for year in range(1978, 1984)])


def japan():
    series = []
    for code, suffix, n in [("MACCV2", "", 1000), ("MACCV2@01", "/10,000 Yen", 810),
                            ("MACCV2@02", "/5,000 Yen", 75), ("MACCV201D5", "/2,000 Yen", None),
                            ("MACCV2@03", "/1,000 Yen", 95), ("MACCV2@05", "/500 Yen", 15)]:
        series.append(dict(SERIES_CODE=code, NAME_OF_TIME_SERIES="Banknotes in Circulation"+suffix,
                           UNIT="100 million yen", FREQUENCY="MONTHLY",
                           VALUES=dict(SURVEY_DATES=[198211, 198212, 198312], VALUES=[1234, n, n])))
    return dict(STATUS=200, PARAMETER=dict(DB="MD05"), NEXTPOSITION=None, RESULTSET=series)


def collect(records=None, latest=None):
    meta = dict(sources=[dict(key=code, minimum_years=1, source=code, url=code) for code in ("CA", "JP")],
                labels={f"{c}-{v}":str(v) for c, codes in [("CA", b.CANADA), ("JP", b.JAPAN)]
                        for v in codes.values()})
    payloads = records or {"CA": canada(), "JP": japan()}
    with patch.object(b, "get", side_effect=lambda url, **_: json.dumps(payloads[url]).encode()), \
            patch.object(b, "now", return_value="1983-04-01T00:00:00Z"):
        return {period: {item["id"]:item for item in rows}
                for period, _, rows, _ in b.collect_source(meta, None, {"latest": latest or {}}, [])}


class BanknoteTests(unittest.TestCase):
    def test_year_end_shares_publish_amounts_only_for_canada(self):
        periods = collect()
        self.assertEqual(sorted(periods), [f"{year}-01" for year in range(1978, 1983)])
        self.assertNotIn("JP-10000", periods["1981-01"])
        year = periods["1982-01"]
        self.assertNotIn("JP-2000", year)
        ca, jp = year["CA-100"], year["JP-10000"]
        self.assertEqual((ca["value"], ca["amount"], ca["total"], ca["currency"]), (60, 60_000, 100_000, "CAD"))
        self.assertEqual((jp["value"], jp["currency"], jp["series"]), (81, "JPY", "MACCV2@01"))
        self.assertFalse({"amount", "total"} & jp.keys())
        self.assertNotIn("81,000", jp["detail"])
        self.assertIn("December 31, 1982", ca["detail"])

    def test_japanese_archive_rejects_raw_values_and_excess_precision(self):
        doc = japan()
        doc["RESULTSET"][0]["VALUES"]["VALUES"][1] = 1001
        jp = collect({"CA":canada(), "JP":doc})["1982-01"]["JP-10000"]
        self.assertEqual(jp["value"], 80.92)
        meta = dict(id="banknotes", period="year", labels={jp["id"]: jp["name"]},
                    sources=[dict(key="JP", source="JP")])
        def check(item):
            check_edition(meta, "1982-01", "https://www.bankofcanada.ca/", [item], "2026-12-13T00:00:00Z")
        check(jp)
        for change in (dict(amount=810), dict(total=1001), dict(detail="JPY 810 of 1001"),
                       dict(value=80.919081), dict(series="MACCV2@05")):
            with self.assertRaisesRegex(ValueError, "calculated shares"):
                check(dict(jp, **change))

    def test_two_thousand_yen_starts_only_when_reported(self):
        doc = japan()
        for item in doc["RESULTSET"]:
            item["VALUES"]["SURVEY_DATES"][-1] = 200012
        with self.assertRaises(ValueError):
            b.japan(doc, 2001)
        doc["RESULTSET"][3]["VALUES"]["VALUES"][-1] = 3
        self.assertEqual(b.japan(doc, 2001)[2000][1]["MACCV201D5"], 3)

    def test_reject_wrong_issuer_incomplete_or_wrong_units(self):
        doc = canada()
        doc["seriesDetail"]["K1K"]["label"] = "Total Bank of Canada Note Liabilities"
        with self.assertRaises(ValueError):
            b.canada(doc, 1983)
        doc = canada()
        doc["observations"][0]["K1K"] = {"v": "9000"}
        with self.assertRaises(ValueError):
            b.canada(doc, 1983)
        for change in (dict(UNIT="yen"), dict(FREQUENCY="DAILY"), dict(SERIES_CODE="MACCV1")):
            doc = japan()
            doc["RESULTSET"][0].update(change)
            with self.assertRaises(ValueError):
                b.japan(doc, 1983)
        with self.assertRaises(ValueError):
            b.japan(dict(japan(), NEXTPOSITION=5), 1983)
        doc = japan()
        doc["RESULTSET"][0]["VALUES"]["VALUES"].pop()
        with self.assertRaises(ValueError):
            b.japan(doc, 1983)

    def test_reject_duplicate_or_lost_observations_even_with_other_country_present(self):
        doc = canada()
        doc["observations"].pop(2)
        with self.assertRaises(ValueError):
            collect({"CA":doc, "JP":japan()})
        doc = japan()
        doc["RESULTSET"][0]["VALUES"]["SURVEY_DATES"][-1] = 198212
        with self.assertRaises(ValueError):
            b.japan(doc, 1983)
        with self.assertRaises(ValueError):
            collect(latest={"1982-01":{"count":15}})
