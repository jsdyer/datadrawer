from decimal import Decimal
import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"scripts"))
from drawers.localcpi import rates


class CPITests(unittest.TestCase):
    def setUp(self):
        self.table = {"v123": {f"2020-{i:02}": Decimal("160") for i in range(1,13)}}
        self.table["v123"]["2021-01"] = Decimal("159")
        self.meta = {"labels": {"XX":"Example"}, "vectors":{"v123":{"id":"XX","first":"2020-01"}}}

    def test_changes_use_corresponding_month(self):
        self.assertEqual(rates(self.meta,self.table)["2021-01"][0]["value"], -0.6)
        self.table["v123"]["2021-01"] = Decimal("162")
        self.assertEqual(rates(self.meta,self.table)["2021-01"][0]["value"], 1.3)

    def test_incomplete_updates(self):
        self.table["v123"]["2021-03"] = Decimal("165")
        with self.assertRaisesRegex(ValueError,"gap"):
            rates(self.meta,self.table)
        del self.table["v123"]["2020-01"]
        with self.assertRaisesRegex(ValueError,"Truncated"):
            rates(self.meta,self.table)
