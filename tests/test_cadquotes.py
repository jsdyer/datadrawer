from pathlib import Path
import sys
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from drawers.cadquotes import euro, ruble


class Quotes(unittest.TestCase):
    def test_direction_precision_and_flags(self):
        groups = ["BBEX3.M.CAD.EUR.BB.AC.A0"+c for c in "12"]
        header = ";"+";".join(k+";"+k+"_FLAGS" for k in groups)
        raw = (header+"\nEinheit;CAD;;CAD;\n2026-01;1,5000;;1,4321;\n2026-02;1,6;;.;P").encode()
        result = euro(raw, "2026-02")
        self.assertEqual(list(result), ["2026-01"])
        self.assertEqual(result["2026-01"]["average"][0], 1.4321)
        for bad in (raw.replace(b"CAD", b"JPY"),raw.replace(b"1,5000;;",b"1,5000;P;")):
            with self.assertRaises(ValueError):
                euro(bad, "2026-02")

    def test_drop_partial_month_reject_incomplete_old_month(self):
        entries = [f'<Record Date="{n:02d}.05.2026" Id="R01350"><Nominal>1</Nominal><Value>{n},25</Value></Record>'
                   for n in range(1,16)]
        def xml(records):
            return ('<ValCurs ID="R01350">'+"".join(records)+'</ValCurs>').encode()
        month = ruble(xml(reversed(entries)), "2026-06")["2026-05"]
        self.assertEqual(month["high"],(15.25,"2026-05-15"))
        self.assertEqual(month["low"],(1.25,"2026-05-01"))
        self.assertEqual(ruble(xml(entries), "2026-05"),{})
        for bad in (xml(entries[:3]), xml(entries*2), xml(entries).replace(b">1<",b">10<")):
            with self.assertRaises(ValueError):
                ruble(bad,"2026-06")
