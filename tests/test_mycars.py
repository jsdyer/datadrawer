"""Offline checks for the data.gov.my monthly car fuel mix."""

from datetime import date
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from drawers import mycars


META = json.loads((ROOT / "web/data/mycars/about.json").read_text())


def obs(fuel, n, day="2000-01-01", kind="car"):
    return dict(date=day, type=kind, fuel=fuel, registrations=n)


def parse(*items, meta=META):
    data = json.dumps(items).encode()
    return mycars.read_months(data, meta, date(2000, 4, 6))


class CarsTest(unittest.TestCase):
    def test_reconciles_sparse_fuels_and_excludes_open_month(self):
        result = parse(obs("all_fuels", 40), obs("electric", 2), obs("petrol", 38),
                       obs("all_fuels", 12, "2000-04-01"))
        self.assertEqual(list(result), ["2000-01"])
        cars = {r["id"]: r for r in result["2000-01"]}
        self.assertEqual(set(cars), set(META["labels"]))
        self.assertEqual(cars["electric"]["value"], 5)
        self.assertEqual(cars["electric"]["count"], 2)
        self.assertEqual(cars["electric"]["total"], 40)
        self.assertEqual(cars["hybrid"]["value"], 0)
        self.assertEqual(sum(r["value"] for r in cars.values()), 100)

    def test_denominator_breakdown_dates_and_scope_must_match(self):
        total = obs("all_fuels", 40)
        each = obs("petrol", 40)
        for records in ([total], [each], [total, obs("petrol", 39)],
                        [total, each, obs("diesel", 1)], [total, each, total],
                        [total, obs("petrol", 40, kind="all_types")],
                        [total, obs("petrol", 40, "2000-01-03")],
                        [obs("all_fuels", 0), obs("petrol", 0)],
                        [total, each, obs("petrol", 0)], [total, obs("unknown", 40)],
                        [total, each, obs("all_fuels", 10, "2000-03-01"),
                         obs("petrol", 10, "2000-03-01")],
                        [total, obs("petrol", 41), obs("hybrid", -1)],
                        [total, obs("electric", 40.0)]):
            with self.subTest(records=records), self.assertRaises(ValueError):
                parse(*records)
        with self.assertRaisesRegex(ValueError, "truncated"):
            parse(total, each, meta=dict(META, feed="https://example.org/?limit=2"))

    def test_anonymous_request_and_added_category(self):
        meta = dict(META, labels={**META["labels"], "new": "New fuel"})
        payload = json.dumps([obs("all_fuels", 2), obs("new", 2)]).encode()
        with patch.object(mycars, "get", return_value=payload) as get:
            [(month, source, rows, captured)] = mycars.collect_source(meta, None, {}, [])
        get.assert_called_once_with(meta["request"]["url"])
        self.assertEqual(month, "2000-01")
        self.assertEqual(source, meta["url"])
        self.assertEqual(rows[-1]["name"], "New fuel")
        self.assertEqual(rows[-1]["value"], 100)
