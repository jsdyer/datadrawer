import csv
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from archive import dump, read, save, sha
from drawers import federal
from standard_target import FIELDS, KEY, LOG, SOURCE, changes, extract, reconcile, validate

FOLDER = ROOT / "web/data/standards"
STAMP = "2027-01-04T12:00:00Z"


def source(rows, extra=()):
    f = io.StringIO()
    writer = csv.DictWriter(f, sorted(FIELDS | {"owner_org_title"}))
    writer.writeheader()
    for year, row in rows.items():
        writer.writerow(dict(KEY, fiscal_yr=year, service_name_en=row["name"],
                             owner_org_title="Canadian Nuclear Safety Commission",
                             service_standard_en=row["wording"], channel=row["channel"],
                             target=row["target"], performance=row["actual"], target_met=row["met"],
                             volume_meeting_target=row["count"], total_volume=row["total"]))
    writer.writerows(extra)
    return f.getvalue().encode("utf-8-sig")


class StandardTarget(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        log = read(FOLDER / LOG)
        validate(log)
        log["editions"] = log["editions"][:2]
        log["sha256"] = sha(dump(log["editions"]))
        save(self.folder / LOG, log)
        self.rows = log["editions"][1]["rows"]

    def stage(self, raw, when=STAMP):
        pending = {}
        reconcile(self.folder, [(SOURCE, raw, when)], pending)
        return pending.get(LOG)

    def test_same_counts_different_target_and_two_flips(self):
        log = read(self.folder / LOG)
        # The file read by Service Promise also appears as an aggregate source in Data Drawer.
        self.assertIn(log["editions"][0]["source_sha256"], {e["revision"] for e in read(FOLDER / "2025.json")})
        report, = changes(log)
        self.assertEqual(report["observed"], "2026-12-17T05:40:49Z")
        self.assertEqual(report["saved"], "2027-01-01T20:58:09Z")
        self.assertEqual([(r["x"], r["y"]) for r in report["hits"]], [(90, 95)] * 3)
        self.assertEqual([r["old_met"] + r["met"] for r in report["hits"]], ["YN", "YN", "NN"])
        for hit, counts in zip(report["hits"], [(978, 1079), (1022, 1111), (1216, 1441)]):
            self.assertEqual((hit["old_count"], hit["old_total"]), counts)
            self.assertEqual((hit["count"], hit["total"]), counts)
            self.assertAlmostEqual(self.rows[hit["id"]]["actual"], counts[0] / counts[1])

    def test_same_download_as_aggregate_no_extra_request(self):
        self.rows["2023-2024"]["target"] = 0.94
        raw = source(self.rows)
        targets = []
        resource = dict(name="Service Standards & Performance Results", url=SOURCE)
        with patch.object(federal, "package", return_value=[resource]), \
                patch.object(federal, "now", return_value=STAMP), \
                patch.object(federal, "get", return_value=raw) as get:
            batch = federal.collect_source(read(FOLDER / "about.json"), None, {"latest": {}}, [], targets=targets)
            pending = {}
            reconcile(self.folder, targets, pending)
        get.assert_called_once()
        edition = pending[LOG]["editions"][-1]
        self.assertEqual(edition["source_sha256"], batch[0][4])
        self.assertEqual(edition["observed"], batch[0][3])
        hit, = list(changes(pending[LOG]))[-1]["hits"]
        self.assertEqual(hit["flags"], ["standard_target"])
        self.assertEqual(hit["y"], 94)
        self.assertEqual(len(read(self.folder / LOG)["editions"]), 2)

    def test_unchanged_data_new_period_and_absence(self):
        other = dict(KEY, owner_org="elsewhere", fiscal_yr="2025-2026", target="1")
        self.assertIsNone(self.stage(source(self.rows, [other])))
        self.rows["2026-2027"] = dict(self.rows["2023-2024"], met="NA", count=None, total=None, actual=None)
        new = self.stage(source(self.rows))
        self.assertEqual(len(list(changes(new))), 1)
        save(self.folder / LOG, new)
        absent = self.stage(source({}, [other]), "2027-02-01T00:00:00Z")
        self.assertEqual([h["flags"] for h in list(changes(absent))[-1]["hits"]], [["standard_missing"]] * 4)
        save(self.folder / LOG, absent)
        back = self.stage(source(self.rows), "2027-02-08T00:00:00Z")
        self.assertEqual([h["flags"] for h in list(changes(back))[-1]["hits"]], [["standard_back"]] * 4)

    def test_changed_basis_and_preserved_unassessed(self):
        self.rows["2025-2026"].update(wording="A revised definition", target=None, met="NA")
        hit, = list(changes(self.stage(source(self.rows))))[-1]["hits"]
        self.assertEqual(hit["flags"], ["standard_target", "standard_met", "standard_wording"])
        self.assertIsNone(hit["y"])
        self.assertEqual(hit["met"], "NA")

    def test_invalid_or_stale_inputs_do_not_rewrite_history(self):
        saved = (self.folder / LOG).read_bytes()
        for bad in (source({}), b"fiscal_yr,target\n2025-2026,1\n",
                    source(self.rows, [dict(KEY, fiscal_yr="2023-2024")])):
            with self.assertRaises(ValueError):
                self.stage(bad)
        for value in ("NaN", 75, -0.01):
            self.rows["2023-2024"]["target"] = value
            with self.assertRaises(ValueError):
                extract(source(self.rows))
        self.rows["2023-2024"]["target"] = 0.93
        with self.assertRaises(ValueError):
            self.stage(source(self.rows), "2026-12-01T22:00:00Z")
        log = self.stage(source(self.rows))
        log["editions"][-1]["rows"]["2023-2024"]["target"] = 0.77
        with self.assertRaises(ValueError):
            validate(log)
        self.assertEqual((self.folder / LOG).read_bytes(), saved)
