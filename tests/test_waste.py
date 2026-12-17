"""Reconstruct the public Statistics Canada ZIP layout and simulate refresh errors."""
import csv
from io import BytesIO, StringIO
from pathlib import Path
import sys
import unittest
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from archive import DATA, read
from drawers import waste


def to_csv(rows):
    out = StringIO()
    csv.writer(out).writerows(rows)
    return out.getvalue().encode('utf-8-sig')


class WasteRefresh(unittest.TestCase):
    def setUp(self):
        base = DATA / 'wastedisposal'
        self.meta = read(base / 'about.json')
        product = self.meta['product']
        entries = read(base / 'index.json')['latest']
        self.header = waste.HEAD + list(waste.FIELDS[product]) + waste.TAIL
        places = {}
        self.rows = []
        by_sector = ['All sources', 'Residential sources', 'Non-residential sources']
        for period, info in sorted(entries.items()):
            if period > '2024-01':
                continue
            entry = next(e for e in read(base / info['file']) if e['hash'] == info['hash'] and e['period'] == period)
            for r in entry['rows']:
                code = r['area']
                region = waste.GEOS.index(code)+1
                places[region] = [1, r['place'], '['+code+']', region, '', '']
                dguid = '2021'+{'11124':'A0000','6':'A0001'}.get(code,'A0002')+code
                sector = r['sector']
                self.rows.append(dict(zip(self.header, [
                    period[:4], r['place'], dguid, by_sector[sector]+' of waste for disposal',
                    'Tonnes', '287', 'units', '0', r['id'], f'{region}.{sector+1}', r['value'],
                    r['status'], r['symbol'], '', '0'
                ], strict=True)))
        self.dictionary = [
            ['Cube Title'], [self.meta['table_title'],product,'',self.meta['url'],'','CURRENT - active',
                             'Every 2 years', '2002-01-01', '2024-01-01', 2], [],
            ['Dimension ID', 'Dimension name'], [1, 'Geography'], [2,'Sources of waste for disposal'],
            [], ['Dimension ID', 'Member Name'], *places.values(),
            *[[2,s+' of waste for disposal','',i,'',''] for i,s in enumerate(by_sector,1)],
            [], ['Symbol Legend']
        ]

    def decode(self, rows):
        buffer = BytesIO()
        with ZipFile(buffer,'w') as z:
            z.writestr('38100032.csv', to_csv([self.header,*[[r[k] for k in self.header] for r in rows]]))
            z.writestr('38100032_MetaData.csv', to_csv(self.dictionary))
        return waste.decode(self.meta, buffer.getvalue())

    def test_reordering_quoted_names_and_suppression(self):
        result = self.decode(reversed(self.rows))
        self.assertEqual(len(result), 12)
        self.assertEqual(result[2024][12,1]['place'], 'Yukon, Northwest Territories and Nunavut')
        self.assertEqual(result[2024][1,1]['id'], self.meta['default'])
        self.assertTrue(any(r['status']=='x' and r['value'] is None for rows in result.values() for r in rows.values()))

    def test_duplicate_or_truncated_records(self):
        for rows in [self.rows[:-1], self.rows[36:], self.rows+[self.rows[0]], self.rows[:-1]+self.rows[0:1]]:
            with self.assertRaises(ValueError):
                self.decode(rows)

    def test_unannounced_identity_swap_even_with_correct_record_counts(self):
        changes = {'1.2':'v42133775','1.3':'v42133774'}
        for r in self.rows:
            r['VECTOR'] = changes.get(r['COORDINATE'],r['VECTOR'])
        with self.assertRaisesRegex(ValueError, 'mapping'):
            self.decode(self.rows)

    def test_bad_cell_or_inconsistent_published_total(self):
        first = next(r for r in self.rows if r['COORDINATE']=='1.1')
        for field, value in [('UOM','Kilograms'),('SCALAR_FACTOR','thousands'),('GEO','Ontario'),
                             ('STATUS','x'), ('SYMBOL','?'),('VALUE',''),('VALUE','-10'),
                             ('VALUE','1000'),('TERMINATED','t'),('DGUID','2021A000259')]:
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                self.decode([dict(r,**{field:value}) if r is first else r for r in self.rows])

    def test_both_dictionary_and_data_swap_sector_meaning(self):
        field = waste.FIELDS[waste.DISPOSAL][0]
        changed = {'Residential sources of waste for disposal':'Non-residential sources of waste for disposal',
                   'Non-residential sources of waste for disposal':'Residential sources of waste for disposal'}
        for r in self.dictionary:
            if len(r)>1 and r[1] in changed:
                r[1] = changed[r[1]]
        for r in self.rows:
            r[field] = changed.get(r[field],r[field])
        with self.assertRaisesRegex(ValueError, 'sector order'):
            self.decode(self.rows)

    def test_archive_layout_changed(self):
        self.dictionary[1][1] = waste.MATERIALS
        with self.assertRaisesRegex(ValueError,'edition'):
            self.decode(self.rows)
