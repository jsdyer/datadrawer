"""Coverage, calendars, matching and unit checks for Ontario public properties."""
from datetime import datetime
from pathlib import Path
from statistics import median
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from archive import DATA, dump, read, sha
from drawers import building_energy as b


def sample():
    return b.Report('Municipal', 'Example', 'Library', 'Library', 101,
                    'Not Applicable: Standalone Property', datetime(2025, 12, 31),
                    '1 Main', 'Toronto', 'X0X 0X0', 200, 1, 205, 1.03, 2, 10)


def editions(key):
    root = DATA / key
    latest = read(root/'index.json')['latest']
    return {entry['period']: {r['id']: r for r in entry['rows']}
            for entry in read(root/'2020s.json')
            if latest[entry['period']]['hash'] == entry['hash']}


class Buildings(unittest.TestCase):
    def test_replacements_and_ambiguous_id(self):
        with self.assertRaisesRegex(ValueError, 'revised'):
            list(b.reports(2025, b'bad download'))
        x = sample()._replace(pid=24319621)
        self.assertEqual(b.inspect(2024, [x, x]), ({}, {'ambiguous': 2}))
        with self.assertRaisesRegex(ValueError, 'repeated ID'):
            b.inspect(2025, [x, x])
        with self.assertRaisesRegex(ValueError, 'repeated ID'):
            b.inspect(2024, [x])

    def test_selection(self):
        self.assertEqual(b.rejection(sample(), 2025, {}), '')
        for field, value, expected in (
            ('kind', 'K-12 School', 'differentCalendar'),
            ('end', datetime(2025, 8, 31), 'differentCalendar'),
            ('postcode', '', 'identity'), ('buildings', 2, 'multi'),
            ('parent', 999, 'multi'), ('sector', 'Non-BPS', 'outOfScope'),
            ('area', 1, 'small'), ('energy', 0, 'range'),
            ('intensity', 'Not Available', 'unavailable'),
            ('tonnes', 2000, 'ghgDiscrepancy'), ('energy', 999, 'energyDiscrepancy')
        ):
            with self.subTest(field=field):
                x = sample()._replace(**{field: value})
                self.assertEqual(b.rejection(x, 2025, {}), expected)
        with self.assertRaisesRegex(ValueError, 'unknown value'):
            b.rejection(sample()._replace(tonnes='..'), 2025, {})

    def test_stable_join(self):
        x = sample()
        self.assertTrue(b.comparable([x, x._replace(area=210, name='Library.')]))
        for replacement in ({'area':211}, {'org':'Other'}, {'address':'2 Main'}, {'city':'Elsewhere'}):
            self.assertFalse(b.comparable([x, x._replace(**replacement)]))
        albion = x._replace(org='City of Toronto', name='Albion Library', address='1515 ALBION RD',
                            postcode='M9V 1B2', area=2694.2)
        for year, pid in ((2021, 28033140), (2024, 35000294), (2025, 95830928)):
            self.assertEqual(b.key_for(albion._replace(pid=pid), year), 'tpl-AB')
            with self.assertRaisesRegex(ValueError, 'branch mismatch'):
                b.key_for(albion._replace(pid=pid, name='New library'), year)

    def test_every_saved_measure(self):
        energy, ghg = editions('onbuildingenergy'), editions('onbuildingghg')
        self.assertEqual(set(energy), {f'{year}-01' for year in b.BOOKS})
        self.assertEqual(set(energy), set(ghg))
        self.assertEqual(sum(book[0] for book in b.BOOKS.values()), 72169)
        self.assertEqual(sum(b.EXPECTED.values()), 3664)
        for period, groups in energy.items():
            self.assertEqual(set(groups), set(b.EXPECTED)-({'school'} if period=='2021-01' else set()))
            self.assertEqual(set(groups), set(ghg[period]))
            for code, row in groups.items():
                peer = ghg[period][code]
                rows = row['members']
                self.assertEqual(row['memberHash'], sha(dump(rows)))
                for key in ['memberHash', 'source', 'count', 'end', 'rawCount', 'exclusions']:
                    self.assertEqual(row[key], peer[key])
                year = int(period[:4]) - (code == 'school')
                self.assertEqual(row['end'], period[:4] + ('-08' if code=='school' else '-12'))
                self.assertEqual(row['source'], b.BASE + b.BOOKS[year][1])
                self.assertEqual(row['rawCount'], b.BOOKS[year][0])
                self.assertEqual(row['exclusions'].get('ambiguous', 0), 2 if year == 2024 else 0)
                keys = {v[0] for v in rows}
                self.assertEqual(len(keys), len(rows))
                self.assertEqual(keys, {v[0] for v in energy['2025-01'][code]['members']})
                eligible = [r for r in rows if r[-1]]
                self.assertEqual(len(eligible), b.EXPECTED[code])
                self.assertEqual(row['count'], len(eligible))
                for series, col in ((row, 6), (peer, 8)):
                    self.assertAlmostEqual(series['value'], median(r[col] for r in eligible))
                for key, _, _, pid, area, used, eui, tonnes, rate, included in rows:
                    if key.startswith('tpl-'):
                        branch = b.BRANCHES[key[4:]]
                        self.assertEqual(area, branch[3])
                        self.assertEqual(pid, branch[4 if year == 2021 else 6 if year == 2025 else 5])
                    else:
                        self.assertEqual(str(pid), key)
                    self.assertEqual(included, key not in {'tpl-CL','tpl-RD','tpl-AG'})
                    if eui is None:
                        self.assertFalse(included)
                        self.assertEqual((used, tonnes, rate), (None, None, None))
                    else:
                        x = sample()._replace(area=area, energy=used, eui=eui, tonnes=tonnes, intensity=rate)
                        self.assertEqual(b.rejection(x, year, {}), '')


if __name__ == '__main__':
    unittest.main()
