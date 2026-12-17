"""Damage drills run in disposable directories, never against published records."""
import io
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
from archive_integrity import audit_archive, check_batch
from drawers import row


FEED = "https://example.org/source"
STAMP = "2025-01-07T12:00:00Z"


def sample(period, value=1):
    return period, FEED, [row("a", "Alpha", value), row("b", "Beta", 2)], STAMP


class Integrity(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data = Path(tmp.name)
        self.folder = self.data / "sample"
        self.meta = dict(id="sample", adapter="historical", feed=FEED, period="month", minutes=60)
        self.index = dict(latest={}, errors=[], attempted=STAMP, checked=STAMP)
        # Repeated values across different months and a return to an earlier
        # value are both legitimate. The period, not the hash alone, is the key.
        for obs in (sample("2020-01"), sample("2020-02"), sample("2020-01", 3), sample("2020-01")):
            collect.add(self.folder, self.index, *obs, meta=self.meta)
        self.bucket = self.folder / "2020s.json"
        save(self.folder / "about.json", self.meta)
        save(self.folder / "index.json", self.index)
        summary = dict(self.meta, periods=2, rows=4, first="2020-01", last="2020-02",
                       attempted=STAMP, checked=STAMP, errors=[])
        save(self.data / "status.json", dict(drawers={"sample": summary}))

    def test_audit_is_read_only_and_sealing_requires_a_complete_archive(self):
        path = self.data / "status.json"
        old = path.read_bytes()
        self.assertEqual(audit_archive(self.data), dict(collections=1, buckets=1, periods=2,
            rows=4, editions=4, archived_rows=8))
        self.assertEqual(old, path.read_bytes())
        audit_archive(self.data, seal=True)
        sealed = path.read_bytes()
        self.assertEqual(len(read(path)["drawers"]["sample"]["archive_sha256"]), 64)
        # Removing a prior revision evades both the latest row hash and totals.
        save(self.bucket, read(self.bucket)[-3:])
        with self.assertRaisesRegex(ValueError, "checksum"):
            audit_archive(self.data, seal=True)
        self.assertEqual(sealed, path.read_bytes())

    def test_period_swap_even_when_latest_hashes_and_counts_are_identical(self):
        audit_archive(self.data, seal=True)
        editions = read(self.bucket)
        editions[0]["period"], editions[1]["period"] = editions[1]["period"], editions[0]["period"]
        save(self.bucket, editions)
        with self.assertRaisesRegex(ValueError, "checksum"):
            audit_archive(self.data)

    def test_old_status_still_rejects_source_and_count_damage(self):
        original = read(self.bucket)
        records = read(self.bucket)
        records[0]["source"] = "https://example.org/other"
        save(self.bucket, records)
        with self.assertRaisesRegex(ValueError, "hash"):
            audit_archive(self.data)
        save(self.bucket, original)
        self.index["latest"]["2020-01"]["count"] = 1
        self.index["latest"]["2020-02"]["count"] = 3
        save(self.folder / "index.json", self.index)
        with self.assertRaisesRegex(ValueError, "row count"):
            audit_archive(self.data)

    def test_status_dates_collection_and_unreferenced_buckets(self):
        status = read(self.data / "status.json")
        for field, value in (("id","neighbour"), ("first","2020-02"), ("rows",3), ("checked","2025")):
            changed = dict(status["drawers"]["sample"])
            changed[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                audit_archive(self.data, status=dict(drawers={"sample": changed}))
        save(self.folder / "2010s.json", read(self.bucket))
        with self.assertRaisesRegex(ValueError, "unindexed"):
            audit_archive(self.data)

    def test_publisher_can_withdraw_a_number_without_silent_loss_or_filling_with_zero(self):
        batch = [sample("2020-01"), sample("2020-02")]
        self.assertEqual(check_batch(self.folder, self.index, self.meta, batch), 0)
        batch[0][2][0]["value"] = None
        batch[1][2][1]["value"] = 0
        self.assertEqual(check_batch(self.folder, self.index, self.meta, batch), 1)
        self.assertIsNone(batch[0][2][0]["value"])

    def test_edition_and_row_identity_rejections(self):
        for problem in ("source", "duplicate", "missing", "date", "lost_id", "swap", "boolean", "time"):
            first, second = sample("2020-01"), sample("2020-02")
            batch = [first, second]
            if problem == "source":
                batch[1] = (second[0], "https://example.org/other", *second[2:])
            if problem == "duplicate":
                batch.append(second)
            if problem == "missing":
                batch.pop()
            if problem == "date":
                batch.append(sample("2020-13"))
            if problem == "lost_id":
                second[2].pop()
            if problem == "swap":
                second[2][0]["id"], second[2][1]["id"] = "b", "a"
            if problem == "boolean":
                second[2][0]["value"] = False
            if problem == "time":
                batch[1] = (*second[:3], "2020-01-01T00:00:00Z")
            with self.subTest(problem=problem), self.assertRaises(ValueError):
                check_batch(self.folder, self.index, self.meta, batch)

    def test_explicit_reporting_interval_without_assuming_every_source_is_continuous(self):
        incoming = [sample("2020-01"), sample("2020-02"), sample("2020-04")]
        check_batch(self.folder, self.index, self.meta, incoming)
        with self.assertRaisesRegex(ValueError, "reporting interval"):
            check_batch(self.folder, self.index, dict(self.meta, interval_months=1), incoming)

    def test_incremental_failure_retains_data_and_last_good_check(self):
        from contextlib import redirect_stdout
        # An incremental generator can fail after yielding new data.
        meta = dict(self.meta)
        meta.pop("adapter")
        save(self.folder / "about.json", meta)
        self.bucket = self.bucket.rename(self.folder / "2020.json")
        for ref in self.index["latest"].values():
            ref["file"] = self.bucket.name
        save(self.folder / "index.json", self.index)
        manifest = read(self.data / "status.json")
        manifest["drawers"]["sample"].pop("adapter")
        save(self.data / "status.json", manifest)
        def broken(*_):
            yield sample("2020-01", 9)
            raise ValueError("later page missing")
        with (patch.object(collect, "DATA", self.data), patch.object(archive, "DATA", self.data),
              patch.object(collect, "import_module") as module, patch.dict(os.environ, GITHUB_OUTPUT=""),
              redirect_stdout(io.StringIO())):
            module.return_value.collect = broken
            old = self.bucket.read_bytes()
            collect.collect(force=True)
            self.assertEqual(old, self.bucket.read_bytes())
            status = read(self.data / "status.json")["drawers"]["sample"]
            self.assertEqual(status["checked"], STAMP)
            self.assertIn("later page missing", status["errors"])
            audit_archive(self.data)

    def test_duplicate_keys_and_partial_downloads(self):
        path = self.folder / "index.json"
        path.write_text('{"latest":{},"latest":{}}')
        with self.assertRaisesRegex(ValueError, "Repeated JSON field"):
            read(path)
        with patch("archive.urllib.request.urlopen") as request, patch("archive.time.sleep"):
            response = request.return_value.__enter__.return_value
            response.status = 200
            response.headers = {"Content-Length": "5"}
            response.read.return_value = b"[]"
            with self.assertRaisesRegex(OSError, "Incomplete download"):
                archive.get(FEED)
            response.status = 206
            response.headers = {"Content-Length": "2"}
            with self.assertRaisesRegex(OSError, "Partial response"):
                archive.get(FEED)
