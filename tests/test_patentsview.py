import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from review_patentsview import count_grants


class PatentsView(unittest.TestCase):
    def test_grant_date_type_and_withdrawal_filter(self):
        def grant(kind, year, withdrawn):
            return dict(patent_type=kind, patent_date=f"{year}-12-31", withdrawn=withdrawn)
        rows = [grant("plant", 2023, "0"), grant("plant", 2024, "1"),
                grant("design", 2024, "0"), grant("other", 2024, "0")]
        counts = count_grants(rows, {"plant", "design"}, 2023, 2024)
        self.assertEqual(dict(counts[2023]), {"plant": 1})
        self.assertEqual(dict(counts[2024]), {"design": 1})
        with self.assertRaisesRegex(ValueError, "withdrawal flag"):
            count_grants([grant("plant", 2024, "")], {"plant"}, 2024, 2024)
