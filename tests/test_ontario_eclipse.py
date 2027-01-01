import csv
import hashlib
import unittest
from unittest.mock import patch
from scripts import ontario_eclipse as eclipse


class TestEclipse(unittest.TestCase):
    def test_reviewed_hours(self):
        self.assertEqual(hashlib.sha256(eclipse.DEST.read_bytes()).hexdigest(),
                         "4d3ca657e2cde1c41e943a896a96562851543f41291eaefe52e2c8596da7f871")
        with eclipse.DEST.open() as saved:
            rows = list(csv.DictReader(saved))
        self.assertEqual(len(rows), 120)
        self.assertEqual([((r["ieso_date_est"], int(r["hour_ending_est"])),
                           (r["date_edt"], int(r["hour_start_edt"]))) for r in rows],
                         list(eclipse.slots()))
        self.assertEqual(rows[0]["ieso_date_est"], "2024-03-31")
        self.assertEqual(rows[0]["hour_ending_est"], "24")

    def test_bad_data(self):
        key = ("2024-04-08", 15)
        csv_bytes = b"Date,Hour,Ontario Demand\n2024-04-08,15,15930\n"
        xml = b"""<Document><DailyData><Day>2024-04-08</Day>
        <HourlyData><Hour>15</Hour><FuelTotal><Fuel>SOLAR</Fuel>
        <EnergyValue><Output>80</Output><OutputQuality>0</OutputQuality>
        </EnergyValue></FuelTotal></HourlyData></DailyData></Document>"""
        with patch.object(eclipse, "slots", return_value=[(key, key)]):
            self.assertIn("2024-04-08,15,80,15930", eclipse.extract(csv_bytes, xml))
            for demand, gen in [(csv_bytes+b"2024-04-08,15,15930\n", xml),
                                (csv_bytes, b"<Document/>"),
                                (csv_bytes, xml.replace(b">0<", b">1<"))]:
                with self.assertRaises(ValueError):
                    eclipse.extract(demand, gen)
