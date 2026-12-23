"""Keep ISED Figure 17, the chart comparison and the complete CSV in sync."""

import csv
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from archive import DATA, read
from drawers.reviewed import collect_source


class ComputersForSchools(unittest.TestCase):
    def test_device_counts_by_fiscal_year(self):
        directory = DATA / "cfsplus"
        meta = read(directory / "about.json")
        with (directory / "figure-17.csv").open(newline="") as file:
            records = list(csv.DictReader(file))
        self.assertEqual(len(records), 6)
        self.assertEqual(records[0], {"Fiscal Year": "2021-2022", "Desktop": "23154",
                                     "Laptop": "25699", "Printers": "12144", "Monitors": "1512"})
        figures = list(collect_source(meta, None, None, []))
        self.assertEqual(len(figures), len(records))
        crossover = []
        for year, (record, edition) in enumerate(zip(reversed(records), figures), 2016):
            period, url, rows, *_ = edition
            self.assertEqual(period, f"{year}-01")
            self.assertEqual(url, meta["url"])
            self.assertEqual(record.pop("Fiscal Year"), f"{year}-{year + 1}")
            counts = {r["id"]: r["value"] for r in rows}
            self.assertEqual(counts, {k.lower(): int(v) for k, v in record.items()})
            self.assertIn(f"Fiscal {year}–{(year + 1) % 100}", rows[0]["detail"])
            if counts["laptop"] > counts["desktop"]:
                crossover.append(year)
        self.assertEqual(crossover, [2021])
