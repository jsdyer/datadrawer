"""Offline tests for the public INDEC CPI divisions CSV."""

import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from drawers import argprices as ar


META = json.loads((ROOT / "web/data/argprices/about.json").read_text())


def example():
    lines = [";".join(ar.FIELDS)]
    for period in ["201612"] + [f"2017{m:02}" for m in range(1, 13)]:
        for code, description in ar.DIVISIONS.items():
            for region in reversed(ar.REGIONS):
                level, rate = ("100", "NA")
                if period == "201712":
                    level, rate = ("103,11", "3,1")
                    if region == "Nacional" and code == "01":
                        level, rate = ("99,6", "-0,4")
                    if region == "GBA" and code == "0":
                        level, rate = ("100", "0")
                lines.append(";".join([code, description, ar.CLASS, period,
                                       level, "9,2", rate, region]))
    return lines


def readings(lines):
    return list(ar.history("\r\n".join(lines).encode("cp1252"), META["labels"]))


class ArgentinaInflationTests(unittest.TestCase):
    def test_public_file_uses_published_annual_rates(self):
        data = "\n".join(reversed(example()[1:]))
        csv = (";".join(ar.FIELDS) + "\n" + data).encode("utf-8-sig")
        with patch.object(ar, "get", return_value=csv) as request:
            [(month, source, rows, _)] = ar.collect_source(META, None, {}, [])
        request.assert_called_once_with(META["feed"])
        self.assertEqual(month, "2017-12")
        self.assertEqual(source, META["feed"])
        self.assertTrue(all(r["source"] == source for r in rows))
        results = {r["id"]: r["value"] for r in rows}
        self.assertEqual(results.keys(), META["labels"].keys())
        self.assertEqual(results["ARG"], 3.1)
        self.assertEqual(results["ARFOOD"], -0.4)
        self.assertEqual(results["ARGBA"], 0.0)
        self.assertEqual(results["AR12"], 3.1)

    def test_duplicate_or_incomplete_series(self):
        lines = example()
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            readings(lines + [lines[1]])
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            readings([line for line in lines if ";201709;" not in line])
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            readings(lines[:-1])

    def test_monthly_rate_cannot_replace_year_over_year(self):
        lines = example()
        lines[0] = lines[0].replace("v_i_a_IPC", "v_m_IPC")
        with self.assertRaisesRegex(ValueError, "columns"):
            readings(lines)
        lines = example()
        lines[-1] = lines[-1].replace(";3,1;", ";9,2;")
        with self.assertRaisesRegex(ValueError, "disagree"):
            readings(lines)

    def test_missing_values_and_unrecognized_divisions_fail_closed(self):
        lines = example()
        for bad in ["", "NA", "nan", "1.000,4", "3.1", "%", "-"]:
            with self.subTest(value=bad), self.assertRaisesRegex(ValueError, "invalid INDEC"):
                readings(lines[:-1] + [lines[-1].replace(";3,1;", ";" + bad + ";")])
        with self.assertRaisesRegex(ValueError, "Unknown INDEC"):
            readings(lines[:-1] + [lines[-1].replace("12;", "13;", 1)])

    def test_unrelated_aggregates_are_excluded(self):
        lines = example()
        lines.append("S;;Bienes y servicios;201712;120;3,1;20;Nacional")
        [(month, rows)] = readings(lines)
        self.assertEqual(month, "2017-12")
        self.assertEqual(len(rows), len(META["labels"]))
        self.assertEqual(rows["ARFOOD"], (-0.4, "Nacional", "01"))
