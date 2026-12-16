import csv
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from collect import add
from municipal_csv import download, previous_download, validated_csv

NEW = "https://data.calgary.ca/api/v3/views/3u7d-jj5c/export.csv"
OLD = "https://data.calgary.ca/api/views/3u7d-jj5c/rows.csv?accessType=DOWNLOAD"


class Exports(unittest.TestCase):
    def test_grouped_numbers_are_limited_to_measures(self):
        raw = b'Station,Boardings,Year\n"1,234","1,785,585","2025"\n"North, Plaza","1,23","2025"\n'
        def fetch(url):
            return {NEW: raw, "https://data.calgary.ca/resource/3u7d-jj5c.json?$select=count(*)": b'[{"count":"2"}]'}[url]
        rows = list(csv.DictReader(io.StringIO(download(NEW, fetch).decode())))
        self.assertEqual([r["Station"] for r in rows], ["1,234", "North, Plaza"])
        self.assertEqual([r["Boardings"] for r in rows], ["1785585", "1,23"])

    def test_missing_rows_and_corrupt_headings(self):
        for raw in (b'a,b\n1,2', b'a,a\n1,2\n3,4', b'a,b\n1,2\n3', b''):
            with self.assertRaises(ValueError):
                validated_csv(raw, 2)

    def test_identical_readings_keep_the_original_hash_and_date(self):
        self.assertEqual(previous_download(NEW), OLD)
        index = {'latest':{}}
        with tempfile.TemporaryDirectory() as tmp:
            for source, value in [(OLD, 1), (NEW, 1), (NEW, 2)]:
                add(Path(tmp),index,'2025-01',source,[{'id':'a','name':'A','value':value}],'d'+str(value))
            rows=json.loads((Path(tmp)/'2025.json').read_text())
            self.assertEqual([(e['source'], e['observed']) for e in rows], [(OLD,'d1'),(NEW,'d2')])
