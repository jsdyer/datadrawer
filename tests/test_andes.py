"""Offline checks for the paired policy-rate history."""

import json
from datetime import date
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from drawers import andes


def peru(*days):
    return {"config": {"series": [{"name": "Tasa de Referencia de la Política Monetaria"}]},
            "periods": [{"name": d, "values": [r]} for d, r in days]}


def canada(*days):
    return {"seriesDetail": {"V39079": {"label": "Target for the overnight rate (business daily)",
                                        "metadata": {"unit": "Percent"}}},
            "observations": [{"d": d, "V39079": {"v": r}} for d, r in days]}


class PolicyRateTest(unittest.TestCase):
    def test_last_common_day_holidays_and_both_links(self):
        meta = json.loads((ROOT / "web/data/andesrates/about.json").read_text())
        ca = canada(("2024-09-26", "0"), ("2024-09-27", "4.00"), ("2024-10-01", "4.25"))
        pe = peru(("26.Set.24", "5.25"), ("27.Set.24", "n.d."),
                  ("30.Set.24", "5"), ("01.Oct.24", "5"))
        with patch.object(andes, "now", return_value="2024-10-01T18:21:00Z"), \
             patch.object(andes, "get", side_effect=[json.dumps(pe), json.dumps(ca)]) as get:
            result = list(andes.collect_source(meta, None, {}, []))
        self.assertEqual(len(result), 1)
        month, source, rows, observed = result[0]
        self.assertEqual(month, "2024-09")
        self.assertEqual(observed, "2024-10-01T18:21:00Z")
        self.assertEqual([(x["id"], x["value"]) for x in rows], [("CAN", 0), ("PER", 5.25)])
        self.assertEqual({x["as_of"] for x in rows}, {"2024-09-26"})
        self.assertEqual(source, rows[1]["source"])
        self.assertTrue(all("2024-09-26" in x["source"] for x in rows))
        self.assertIn("PD12301MD/json/2003-09-01/2024-10-01/ing", get.call_args_list[0].args[0])
        self.assertIn("V39079/json?start_date=", get.call_args_list[1].args[0])

    def test_do_not_close_a_month_on_a_partial_feed(self):
        data = {date(2024, 6, 28): "1.25", date(2024, 7, 2): "1.50"}
        lagged = {date(2024, 6, 28): "1.25"}
        today = date(2024, 7, 2)
        self.assertEqual(list(andes.shared_months(data, lagged, today)), [])
        self.assertEqual(list(andes.shared_months(data, data, date(2024, 6, 29))), [])
        self.assertEqual(list(andes.shared_months(data, data, today)),
                         [("2024-06", "2024-06-28", 1.25, 1.25)])

    def test_reject_duplicate_dates_or_wrong_series(self):
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            andes.daily(andes.peru(peru(("11.Sep.12", "1"), ("11.Set.12", "2"))))
        doc = peru(("25.Ago.20", "25"))
        doc["config"]["series"][0]["name"] = "Other rate"
        with self.assertRaisesRegex(ValueError, "monetary policy"):
            list(andes.peru(doc))
        ca = canada(("2020-08-25", "1"))
        ca["seriesDetail"]["V39079"]["metadata"]["unit"] = "Basis points"
        with self.assertRaisesRegex(ValueError, "series or units"):
            list(andes.canada(ca))

    def test_missing_days_are_never_zero_and_bad_numbers_never_parsed_in_part(self):
        ca = andes.daily(andes.canada(canada(("2025-01-31", "2"), ("2025-02-28", "3"),
                                            ("2025-03-03", "4"))))
        pe = andes.daily(andes.peru(peru(("31.Ene.25", "n.d."), ("28.Feb.25", "2.75,1"),
                                       ("03.Mar.25", "4"))))
        with self.assertRaisesRegex(ValueError, "Invalid daily"):
            list(andes.shared_months(ca, pe, date(2025, 3, 3)))
        pe[date(2025, 2, 28)] = "3.50"
        self.assertEqual(list(andes.shared_months(ca, pe, date(2025, 3, 3))),
                         [("2025-02", "2025-02-28", 3, 3.5)])
