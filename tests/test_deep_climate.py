"""The two NCEI records must keep their own identities and time scales."""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
import deep_climate as d


class AntarcticRecordTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(d.DEST.read_bytes())

    def test_full_record_and_missing_cells(self):
        d.validate(self.data)
        self.assertEqual(self.data['count'], 7689)
        ice = self.data['ice']['rows']
        self.assertEqual(sum(r[-1] is None for r in ice), 12)
        self.assertEqual(sum(r[-2] is None for r in ice), 15)
        self.assertEqual(ice[169][-2:], [None, .20])
        self.assertEqual(self.data['gas']['rows'][0], [-51.03, 368.02, .06])

    def test_incorrect_link_even_with_same_count(self):
        ice = self.data['ice']
        ice['rows'][18][0] = 60
        ice['digest'] = d.digest(ice['rows'])
        with self.assertRaisesRegex(ValueError, 'identity'):
            d.validate(self.data)

    def test_missing_values_never_become_zero(self):
        self.data['ice']['rows'][5][-1] = 0
        with self.assertRaisesRegex(ValueError, 'Missing temperature'):
            d.validate(self.data)

    def test_reordered_ages_and_unexpected_data(self):
        gas = self.data['gas']['rows']
        gas[130], gas[131] = gas[131], gas[130]
        with self.assertRaisesRegex(ValueError, 'disordered'):
            d.validate(self.data)
        with self.assertRaisesRegex(ValueError, 'study'):
            d.parse('ice', b'wrong study')

    def test_truncation_bad_sigma_and_substitution(self):
        rows = self.data['gas']['rows']
        with self.assertRaisesRegex(ValueError, 'number of samples'):
            d.validate_rows('gas', rows[:-1])
        rows[42][2] = -1
        with self.assertRaisesRegex(ValueError, 'sigma'):
            d.validate(self.data)
        rows[42][2] = .492
        with self.assertRaisesRegex(ValueError, 'checksum'):
            d.validate(self.data)
