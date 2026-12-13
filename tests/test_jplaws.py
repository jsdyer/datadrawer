"""Exercise catalogue pagination and original promulgation dates offline."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from drawers.jplaws import inventory


def page(identifier, kind, offset=None):
    info = dict(law_id=identifier, law_type=kind, promulgation_date="1890-02-13")
    return dict(total_count=2, count=1, next_offset=offset,
                laws=[dict(law_info=info, revision_info={"amendment_promulgate_date": "2016-01-01"})])


class CatalogueTests(unittest.TestCase):
    def test_mixed_records_count_once_under_original_year(self):
        pages = [page("a", "Act,CabinetOrder", 1), page("b", "Act")]
        years = inventory(pages.__getitem__)
        self.assertEqual(years, {1890: {"Act": 1, "other": 1, "total": 2}})

    def test_duplicates_truncation_and_bad_offsets(self):
        for pages in ([page("a", "Act", 1), page("a", "Act")],
                      [page("a", "Rule")], [page("a", "Rule", 0)],
                      [page("a", "Rule", 1), dict(page("b", "Act"), total_count=3)]):
            with self.assertRaises(ValueError):
                inventory(pages.__getitem__)
