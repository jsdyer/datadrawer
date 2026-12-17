import csv
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"scripts"))
from drawers import emissions as e
from revisions import summary, classify, generate, recent_pair


def example(i, value, label="Production", unit="kg"):
    return dict(id=i, name=label, value=value, unit=unit)


class RevisionTests(unittest.TestCase):
    def test_join_by_id_not_order_or_table_size(self):
        before = [example("a",1),example("b",None),example("c",2),example("d",20)]
        after = [example("b",5),example("a",2),example("d",20),example("e",2)]
        self.assertEqual(summary(dict(rows=before), dict(rows=after), ""), dict(changed=1,coverage=3,same=1))

    def test_change_of_unit_or_label_cannot_be_a_revision(self):
        a=example("1",0)
        self.assertEqual(classify(a,example("1",5,unit="tonnes"),""),"definition")
        self.assertEqual(classify(a,example("1",5,label="Exports"),""),"definition")
        self.assertEqual(classify(a,example("1",None),""),"availability")
        self.assertEqual(classify(a,example("1",1),""),"changed")

    def test_adjacent_pair_can_revert_to_the_earliest_value(self):
        copies = [dict(observed=f"2026-12-0{n}T00:00:00Z", hash=str(n),
                       rows=[example("z", x), example("a", 0), example("b", None if n == 2 else 7)])
                  for n,x in enumerate((20, 10, 20), 1)]
        copies[1]["rows"][0]["detail"]="Provisional"
        copies[2]["rows"].reverse()
        pair=recent_pair("sample","2025-01",copies,{})
        self.assertEqual(summary(copies[0],copies[2],"")["changed"], 0)
        self.assertEqual(pair["records"],[dict(id="z",name="Production",unit="kg",x=10,y=20,earlier="Provisional")])
        self.assertEqual(pair["first"],"2")
        with self.assertRaisesRegex(ValueError,"out of order"):
            recent_pair("sample","2025-01",copies[::-1],{})

    def test_no_invented_change_from_metadata_and_no_silent_duplicate(self):
        copies=[dict(observed="2026-01-01T00:00:00Z",hash=str(n),rows=[example("x",n,unit=u)])
                for n,u in enumerate(("lb","kg"))]
        self.assertEqual(recent_pair("test","2025-01",copies,{})["records"],[])
        copies[1]["rows"].append(example("x",12))
        with self.assertRaisesRegex(ValueError,"Duplicate"):
            summary(*copies,"")
        copies[1]["rows"]=[example("x",True)]
        with self.assertRaisesRegex(ValueError,"numeric"):
            summary(*copies,"")

    def test_generated_digest_matches_reversal_and_latest_pair(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            output=root/"revisions"
            output.mkdir()
            folder=root/"data"/"test"
            folder.mkdir(parents=True)
            (folder.parent/"status.json").write_text(json.dumps(dict(attempted="sample",drawers={"test":{"name":"Sample","url":"https://example.org/"}})))
            (folder/"index.json").write_text('{"latest":{"2025-01":{"file":"2025.json","hash":"c"}}}')
            copies=[dict(period="2025-01",observed=f"2026-12-0{i}T02:00:00Z",hash=h,rows=[example("x",n)])
                    for i,(h,n) in enumerate(zip("abc",[10,11,10]),1)]
            (folder/"2025.json").write_text(json.dumps(copies))
            generate(root)
            index=json.loads((output/"index.json").read_text())
            raw=(output/"recent.json").read_bytes()
            self.assertEqual(index["latest_hash"],hashlib.sha256(raw).hexdigest())
            self.assertEqual(index["changes"],0)
            self.assertEqual(index["latest_changes"],1)
            self.assertEqual(index["drawers"]["test"]["periods"]["2025-01"]["previous"],"b")
            self.assertEqual(json.loads(raw)["pairs"][0]["records"][0]["x"],11)

    def test_wrong_final_hash_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/"revisions").mkdir()
            folder=root/"data"/"test"
            folder.mkdir(parents=True)
            (folder.parent/"status.json").write_text('{"drawers":{"test":{}}}')
            (folder/"index.json").write_text('{"latest":{"2025-01":{"file":"2025.json","hash":"abc"}}}')
            (folder/"2025.json").write_text(json.dumps([dict(period="2025-01",hash=k) for k in ["abc","def"]]))
            with self.assertRaisesRegex(ValueError,"mismatch"):
                generate(root)


class InventoryTests(unittest.TestCase):
    def file(self,fields,quantity,year=2026):
        output=io.StringIO()
        out=csv.writer(output)
        title="Greenhouse gas emissions"+(" by economic sector" if fields==e.SECTORS else "")
        out.writerow([title+", Canada, 1990 to "+str(year-2)])
        out.writerow([])
        out.writerow(["Year"]+[v+" (megatonnes of carbon dioxide equivalent)" for v in fields.values()])
        for t in range(1990,year-1):
            out.writerow([t]+[quantity]*len(fields))
        out.writerow([f"Source: Environment and Climate Change Canada ({year}) National Inventory Report"])
        return output.getvalue().encode()

    def test_edition_and_coverage(self):
        for k in (e.SECTORS,e.TOTAL):
            raw=self.file(k,5)
            self.assertEqual(len(e.table(raw,2026,k)),35)
            for edit in (raw.replace(b"1993,",b"1992,"),raw.replace(b"tonnes",b"grams"),
                         raw.replace(b"1993,5",b"1993,"),raw.replace(b"2024,5",b"2025,5")):
                with self.assertRaises(ValueError):
                    e.table(edit,2026,k)
        with self.assertRaises(ValueError):
            e.edition(e.urls(2025)["sector"]+e.urls(2026)["national"])

    def test_sum_and_rollback(self):
        def collect(total,previous):
            landing=" ".join(e.urls(2026).values()).encode()
            with patch.object(e,"get",side_effect=[landing,self.file(e.TOTAL,total),self.file(e.SECTORS,10)]):
                return list(e.collect_source({"url":"landing"},None,{"latest":{"x":{"revision":str(previous)}}},[]))
        self.assertEqual(len(collect(70,2026)),35)
        with self.assertRaisesRegex(ValueError,"rounding"):
            collect(71,2026)
        with self.assertRaisesRegex(ValueError,"backwards"):
            collect(70,2027)
