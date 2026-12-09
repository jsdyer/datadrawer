import json, sys, unittest
from pathlib import Path

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'scripts'))
from drawers.reviewed import collect_source


class Reports(unittest.TestCase):
    def test_report_windows_units_and_pages(self):
        meta=json.loads((root/'web/data/perimeter/about.json').read_text())
        data={t:{r['id']:r for r in rows} for t,_,rows,*_ in collect_source(meta,None,{},[])}
        self.assertEqual(data['2012-01']['talks']['value'],271+28)
        self.assertNotIn('papers',data['2012-01'])
        self.assertTrue(data['2018-01']['postdocs']['document'].endswith('#page=22'))
        self.assertTrue(data['2018-01']['papers']['document'].endswith('#page=10'))
        self.assertIn('Eight months',data['2025-01']['talks']['detail'])
        self.assertEqual(data['2026-01']['papers']['value'],593)
        self.assertEqual(data['2026-01']['videos']['value'],909)
        self.assertEqual(data['2026-01']['postdocs']['unit'],'researchers')
        self.assertEqual(len(data),len(meta['figures']))

    def test_extension_and_invalid_page(self):
        meta=dict(labels={'sample':'Sample'}, reviewed='2026-12-08T00:00:00Z',
            figures=[['2011-01','https://example.org/report',{'sample':13},'Example']])
        row=list(collect_source(meta,None,{},[]))[0][2][0]
        self.assertNotIn('document',row)
        self.assertNotIn('unit',row)
        meta['pages']={'2011-01':{'sample':0}}
        with self.assertRaises(ValueError):
            list(collect_source(meta,None,{},[]))
