"""Protect national totals and month labels in MOIS birth registration files."""

import csv
import io
import sys
import unittest
from pathlib import Path
from unittest.mock import call, patch
from urllib.parse import parse_qs

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from drawers import koreabulk as kr


def form(year, month):
    return (f'<input type="hidden" value="{year}" name="searchYearEnd">\n'
            f'<input type="hidden" value="{month:02}" name="searchMonthEnd">').encode()


def table(first, last):
    data = [["행정구역"], ["전국  (1000000000)"], ["서울특별시  (1100000000)"],
            ["부산광역시  (2600000000)"]]
    for year in range(first, last + 1):
        for month in range(1, 13):
            period = f"{year}년{month:02}월_"
            data[0].extend([period + "남자인구수", period + "여자인구수", period + "계"])
            # Earlier files publish only the totals, with no sex breakdown.
            data[1].extend(["", "", f"{1000 + month:,}"])
            data[2].extend(["", "", "1,000"])
            data[3].extend(["", "", str(month)])
    return data


def file_bytes(rows):
    buf = io.StringIO()
    csv.writer(buf, quoting=csv.QUOTE_ALL).writerows(rows)
    return buf.getvalue().encode("cp949")


class RegistrationTest(unittest.TestCase):
    def test_release_year_and_five_year_files(self):
        self.assertEqual(kr.last_full_year(form(2025, 12)), 2025)
        self.assertEqual(kr.last_full_year(form(2026, 1)), 2025)
        for data in (b"", form(2026, 13), form(2026, 0)):
            with self.assertRaises(ValueError):
                kr.last_full_year(data)
        source = dict(source="form", url="download", first_year=2019)
        files = [file_bytes(table(2019, 2023)), file_bytes(table(2024, 2025))]
        with patch.object(kr, "get", return_value=form(2026, 11)), \
                patch.object(kr, "download", side_effect=files) as download:
            rows = list(kr.years(source, None))
        self.assertEqual(download.call_args_list, [
            call("download", 2019, 2023), call("download", 2024, 2025)])
        self.assertEqual([y for y, _, _ in rows], list(range(2019, 2026)))
        self.assertEqual(rows[-1][1], list(range(1001, 1013)))
        self.assertIn("registration", rows[-1][2])

    def test_reject_wrong_scope_missing_totals_and_bad_regional_sums(self):
        for row, col, value in [
            (0, 3, "2024년02월_계"), (1, 0, "시도 (1000000000)"),
            (1, 3, ""), (1, 3, "1,0,01"), (2, 3, "998"),
            (3, 0, "구 (1100000000)"),
        ]:
            data = table(2024, 2024)
            data[row][col] = value
            with self.assertRaises(ValueError):
                list(kr.registrations(file_bytes(data), 2024, 2024))
        data = table(2024, 2024)
        for rows in (data[:1] + data[2:], [*data[:3], data[3][:-1]]):
            with self.assertRaises(ValueError):
                list(kr.registrations(file_bytes(rows), 2024, 2024))

    def test_csv_form_requests_births_for_the_whole_country(self):
        with patch.object(kr, "urlopen") as opened:
            opened.return_value.__enter__.return_value.read.return_value = b"csv"
            self.assertEqual(kr.download("https://example.org/file", 2018, 2022), b"csv")
            form_data = parse_qs(opened.call_args.args[0].data.decode())
        self.assertEqual(form_data["category"], ["birth"])
        self.assertEqual(form_data["sltOrgLvl1"], ["A"])
        self.assertEqual(form_data["searchMonthStart"], ["01"])
        self.assertEqual(form_data["searchMonthEnd"], ["12"])
