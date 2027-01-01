import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import archive
import collect
from archive import read, save
from archive_integrity import audit_archive
from vanpermits import LOG, replay


def permit(number, issued, area=None):
    return dict(permitnumber=number, issuedate=issued, yearmonth=issued[:7], geolocalarea=area)


def group(period, area, count=1):
    return dict(yearmonth=period, geolocalarea=area, n=count)


class PermitHistory(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.folder = self.root / "vanpermits"
        self.meta = read(archive.DATA / "vanpermits/about.json")
        save(self.folder / "about.json", self.meta)
        self.a = permit("BU123", "2017-03-23")
        self.b = permit("BP-2017-01", "2017-03-04", "Downtown")
        self.c = permit("DB321", "2017-04-02")
        self.records = [self.a, self.b, self.c]
        self.groups = [group("2017-03",None), group("2017-03","Downtown"), group("2017-04",None)]
        self.assertFalse(self.refresh(self.records, self.groups)["errors"])

    def refresh(self, records, groups, count=3):
        save(self.root / "src-vanpermits", groups)
        save(self.root / "src-vanpermits-rows", records)
        save(self.root / "src-vanpermits-meta", {
            "dataset_id": "issued-building-permits",
            "metas":{"default":{"records_count":count, "data_processed":"2026-12-31T12:00:00Z"}}
        })
        with patch.object(collect, "DATA", self.root), patch.object(archive, "DATA", self.root), \
                patch.dict(os.environ, {"GITHUB_OUTPUT": ""}):
            collect.collect(seed=self.root, only="vanpermits", force=True)
        audit_archive(self.root)
        return read(self.folder / "index.json")

    def snapshot(self):
        return [(self.folder / name).read_bytes() for name in ("2010s.json",LOG)]

    def test_verified_gap_then_return_preserves_history(self):
        history = self.folder / "2010s.json"
        initial = read(history)
        moved = [permit("BU123","2017-04-04"), self.b, self.c]
        groups = [self.groups[1], group("2017-04",None,2)]
        self.assertEqual(self.refresh(moved, groups)["newly_blank"], 1)
        revised = read(history)
        self.assertEqual(revised[:2], initial)
        self.assertEqual(len(revised), 4)
        self.assertEqual({r["id"]:r["value"] for r in revised[2]["rows"]},
                         {"Area unspecified":None,"city":1,"Downtown":1})
        self.assertEqual(read(self.folder / LOG)["editions"][-1]["changes"], [["BU123","2017-04-04",None]])
        before = self.snapshot()
        self.assertFalse(self.refresh(moved[::-1], groups[::-1])["errors"])
        self.assertEqual(self.snapshot(), before)
        self.assertFalse(self.refresh(self.records, self.groups)["errors"])
        self.assertEqual(read(history)[-2]["rows"], initial[0]["rows"])
        self.assertEqual(len(read(self.folder / LOG)["editions"]), 3)

    def test_changes_invisible_in_totals_and_absence(self):
        initial = self.snapshot()[0]
        changed = [dict(self.a, issuedate="2017-03-31"), dict(self.b, permitnumber="BU333"), self.c]
        self.assertFalse(self.refresh(changed, self.groups)["errors"])
        self.assertEqual(self.snapshot()[0], initial)
        log = read(self.folder / LOG)
        self.assertEqual(log["editions"][-1]["changes"], [
            ["BP-2017-01",None,None], ["BU123","2017-03-31",None], ["BU333","2017-03-04","Downtown"]])
        self.assertNotIn("BP-2017-01", replay(log))
        self.assertFalse(self.refresh(self.records, self.groups)["errors"])
        self.assertIn("BP-2017-01", replay(read(self.folder / LOG)))

    def test_invalid_exports_leave_both_histories_intact(self):
        before = self.snapshot()
        for records, groups, count in [
            ([self.b,self.c], self.groups[1:], 3),  # even if both exports drop a row
            (self.records, self.groups[1:], 3),
            (self.records, self.groups + self.groups[:1], 3),
            (self.records, [dict(self.groups[0],n=True),*self.groups[1:]], 3),
            (self.records, [dict(self.groups[0],geolocalarea=""),*self.groups[1:]], 3),
            (self.records+[self.a], [group("2017-03",None,2),*self.groups[1:]], 4),
            ([self.a,self.c], [self.groups[0],group("2017-04","Downtown")], 2),
        ] + [([dict(self.a,**edits),self.b,self.c],self.groups,3) for edits in [
            dict(permitnumber=" BU123"), dict(permitnumber="bu123"), dict(permitnumber="BU 123"),
            dict(issuedate="2017-03-32"), dict(issuedate="2017-04-01"), dict(geolocalarea=" "),
        ]]:
            with self.subTest(records=records, groups=groups):
                self.assertTrue(self.refresh(records, groups, count)["errors"])
                self.assertEqual(self.snapshot(), before)
        self.assertFalse(self.refresh(self.records,self.groups)["errors"])

    def test_log_is_bound_to_the_archive(self):
        path = self.folder / LOG
        path.write_bytes(path.read_bytes()+b" ")
        with self.assertRaisesRegex(ValueError, "checksum"):
            audit_archive(self.root)
        path.unlink()
        with self.assertRaisesRegex(ValueError, "checksum"):
            audit_archive(self.root)
