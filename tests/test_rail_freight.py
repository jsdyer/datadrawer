"""Identity, coverage, arithmetic and projection checks on rail carloadings."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"scripts"))
from archive import DATA, read
from drawers import rail_freight as rf


class RailChecks(unittest.TestCase):
    def test_detect_gaps_and_unreasonable_dates(self):
        self.assertEqual(len(rf.months("2026-09-01")),333)
        self.assertEqual(rf.months("1999-02-01"),["1999-01","1999-02"])
        for date in ["1998-12-01","1999-01-02","9999-01-01"]:
            with self.assertRaises(ValueError):
                rf.months(date)

    def test_metadata_units_and_coordinate_identity(self):
        dates=["2025-01"]
        labels={(1,1):"Canada",(2,3):"Wheat",(3,2):"Tonnes"}
        row=["2025-01","Canada","2016A000011124","Wheat","Tonnes","Tonnes","287","units",
             "0","v74871","1.3.2","42","","","","0"]
        for column,replacement,why in [
            (3,"Canola","category"),(6,"223","unit"),(7,"thousands","unit"),
            (8,"3","unit"),(15,"2","unit"),(10,"1.3.3","coordinate"),
            (11,"","value"),(11,"-1","value"),(12,"x","value"),(0,"2025-02","coordinate")]:
            bad=list(row)
            bad[column]=replacement
            with self.subTest(column=column),self.assertRaisesRegex(ValueError,why):
                rf.parse(iter([rf.HEADER,bad]),dates,labels)
        with self.assertRaisesRegex(ValueError,"duplicate"):
            rf.parse(iter([rf.HEADER,row,row]),dates,labels)
        with self.assertRaisesRegex(ValueError,"vectors"):
            rf.parse(iter([rf.HEADER,row]),dates,labels)

    def test_reconciliation_protects_both_dimensions(self):
        cells={k:0 for k in rf.KEYS}
        for g,n in enumerate((9,4,5),1):
            for k in ['1.2','2.2','3.2']:
                cells[f'{g}.{k}']=n
        rf.reconcile("2018-07",cells)
        with self.assertRaisesRegex(ValueError,"missing|Missing"):
            rf.reconcile("2018-07",{k:v for k,v in cells.items() if k!="1.3.2"})
        with self.assertRaisesRegex(ValueError,"disagree"):
            rf.reconcile("2018-07",dict(cells,**{"1.3.2":8}))
        with self.assertRaisesRegex(ValueError,"disagree"):
            rf.reconcile("2018-07",dict(cells,**{"1.3.2":8,"2.3.2":3}))
        # A suppressed value is never back-filled from another field.
        cells["2.3.2"]=None
        rf.reconcile("2018-07",cells)
        self.assertIsNone(cells["2.3.2"])
        rf.check_sum("2011-02",20,[10,9],1)
        with self.assertRaisesRegex(ValueError,"disagree"):
            rf.check_sum("2011-02",19,[10,10],1)

    def test_projection_agrees_with_native_archive(self):
        root=DATA/"railfreight"
        latest=read(root/'index.json')['latest']
        editions={item['period']:item for f in {r['file'] for r in latest.values()}
                  for item in read(root/f) if item['hash']==latest[item['period']]['hash']}
        self.assertGreaterEqual(len(editions),333)
        self.assertEqual(len(editions),len(latest))
        with TemporaryDirectory() as temp:
            rf.publish(Path(temp),'railfreight',editions)
            d=read(Path(temp)/'railfreight/seasons.json')
            self.assertEqual(len(d['series']),75)
            self.assertEqual(sum('cars' in x for x in d['series'].values()),64)
            self.assertNotIn('cars',d['series']['73'])
            self.assertEqual(d['dates'],sorted(latest))
            for n,period in enumerate(d['dates']):
                for r in editions[period]['rows']:
                    e=d['series'][str(int(r['id'][2:]))]
                    g=['ca','ea','we'].index(r['id'][:2])
                    self.assertEqual(e['tonnes'][n][g],r['value'])
                    if 'cars' in e:
                        self.assertEqual(e['cars'][n][g],r['cars'])
            rows=editions['2011-01']['rows']
            rows.append(rows[0])
            with self.assertRaisesRegex(ValueError,'Incomplete'):
                rf.publish(Path(temp),'railfreight',editions)
            rows.pop()
            rows.pop()
            with self.assertRaisesRegex(ValueError,'Incomplete'):
                rf.publish(Path(temp),'railfreight',editions)

if __name__=='__main__':
    unittest.main()
