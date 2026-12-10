"""Protect the denominator, exact release detail and archived coverage."""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from archive import DATA, read
from drawers import historical
from drawers.crawl import records


def table(key, series, body):
    meta = dict(id=key, start="CC-MAIN-2020-01", feed="test", series=series)
    return [entry for _, entry in records(meta, lambda *_: body.encode())]


class CrawlTests(unittest.TestCase):
    def test_pooled_languages_include_uncharted_captures(self):
        header = "crawl,primary_language,pages,%pages/crawl\n"
        part = "CC-MAIN-2020-01,fra,1,10\n"
        rest = "CC-MAIN-2020-01,eng,9,90\nCC-MAIN-2020-04,fra,9,100\n"
        series = {"fra": "French"}
        result, = table("weblanguages", series, header + part + rest)
        self.assertAlmostEqual(result["value"], 1000 / 19)
        self.assertEqual(result["profile"], [["CC-MAIN-2020-01", 1, 10], ["CC-MAIN-2020-04", 9, 9]])
        for bad in (part, part + part + rest):
            with self.assertRaises(ValueError):
                table("weblanguages", series, header + bad)

    def test_outcomes_account_for_remainder(self):
        header = "crawl,fetch total,fetch success\nCC-MAIN-2020-01,100,"
        series = dict(success="Fetched", other="Other")
        rows = table("webfetch", series, header + "88")
        self.assertEqual([r["value"] for r in rows], [88, 12])
        for bad in ("101", "-1", "5.5"):
            with self.assertRaises(ValueError):
                table("webfetch", series, header + bad)

    def test_an_extra_configured_language_uses_the_same_total(self):
        body = ("crawl,primary_language,pages,%pages/crawl\n"
                "CC-MAIN-2020-01,gla,1,25\n"
                "CC-MAIN-2020-01,<unknown>,3,75\n")
        rows = table("weblanguages", {"gla": "Scottish Gaelic", "<unknown>": "Unknown"}, body)
        self.assertEqual([(r["id"], r["value"]) for r in rows], [("gla", 25), ("unknown", 75)])

    def test_missing_protocol_count_is_not_zero(self):
        with self.assertRaises(ArithmeticError):
            table("webprotocol", dict(http="HTTP", https="HTTPS"),
                  "crawl,http,https\nCC-MAIN-2020-01,,42\n")

    def test_previously_saved_release_cannot_silently_disappear(self):
        meta = dict(id="websize", feed="test", period="year", reader="crawl",
                    retain_coverage=True, minimum_periods=1, series={"page": "Pages"},
                    start="CC-MAIN-2020-01")
        index = {"latest": {"2020-01": {"file": "year", "hash": "old"}}}
        old = [dict(hash="old", rows=[dict(id="page", profile=[["CC-MAIN-2020-02", 5, 1]])])]
        with patch.object(historical, "read", return_value=old), patch.object(
            historical, "get", return_value=b"crawl,page\nCC-MAIN-2020-01,10\n"
        ):
            with self.assertRaisesRegex(ValueError, "previously included crawl"):
                list(historical.collect_source(meta, None, index, []))

    def test_source_scope_and_refresh(self):
        for key in ("websize", "webprotocol", "webfetch", "weblanguages"):
            meta = read(DATA / key / "about.json")
            self.assertTrue(meta["independent"] and meta["retain_coverage"])
            self.assertEqual(meta["minutes"], 7 * 24 * 60)
