"""Run the real collector with controlled feeds and temporary data directories."""
import gzip
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import archive
import collect
from archive import get, read, save, sha, observe_public_gets
from raw_evidence import Capture, REVIEWED, audit_evidence, save_evidence, safe_original
from vanpermits import SOURCE, CATALOGUE


class Evidence(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.ledger = audit_evidence(self.root)

    def save(self):
        manifest = {}
        save_evidence(self.root, self.ledger, manifest)
        save(self.root / "status.json", manifest)

    def test_bad_date_preserves_original_download_and_preceding_edition(self):
        path = self.root / "vanpermits"
        meta = read(archive.DATA / "vanpermits/about.json")
        save(path / "about.json", meta)
        feed = meta["feed"]
        bodies = {
            feed: b'[{"yearmonth":"2017-03","geolocalarea":null,"n":1},{"yearmonth":"2017-04","geolocalarea":null,"n":1}]',
            CATALOGUE: b'{"dataset_id":"issued-building-permits","fields":[],"metas":{"default":{"records_count":2,"data_processed":"2026-12-31T12:00:00Z"}}}',
            SOURCE: b'[{"permitnumber":"BU123","yearmonth":"2017-03","geolocalarea":null,"issuedate":"2017-03-01"},\r\n {"permitnumber":"BU456","yearmonth":"2017-04","geolocalarea":null,"issuedate":"2017-04-02"}]\n',
        }

        def request(req, **kwargs):
            return io.BytesIO(bodies[req.full_url])

        with (patch.object(archive, "DATA", self.root), patch.object(collect, "DATA", self.root),
              patch.object(archive.urllib.request, "urlopen", side_effect=request),
              patch.dict(os.environ, GITHUB_OUTPUT="")):
            original = bodies[SOURCE]
            collect.collect(force=True)
            before = audit_evidence(self.root)
            self.assertEqual(len(before["files"]), 3)
            self.assertEqual(before["checks"][0]["responses"], 3)
            history = (path / "permit-log.json").read_bytes()
            bodies[SOURCE] = json.dumps(list(reversed(json.loads(original)))).encode()
            collect.collect(force=True)
            self.assertEqual(audit_evidence(self.root), before)
            bodies[SOURCE] = invalid = original.replace(b"2017-03-01", b"2017-03-32")
            collect.collect(force=True)
            collect.collect(force=True)
            bad = audit_evidence(self.root)
            self.assertEqual(len(bad["failures"]), 1)
            event = bad["failures"][0]
            self.assertEqual((event["count"], event["code"], event["resolved"]), (2, "date", None))
            file = next(f for f in bad["files"] if f["sha256"] == sha(invalid))
            self.assertFalse(file["accepted"])
            self.assertEqual(gzip.decompress((self.root / file["path"]).read_bytes()), invalid)
            self.assertEqual(history, (path / "permit-log.json").read_bytes())
            bodies[SOURCE] = original
            collect.collect(force=True)
            after = audit_evidence(self.root)
            self.assertIsNotNone(after["failures"][0]["resolved"])
            self.assertEqual(len(list((self.root / "evidence").glob("*.gz"))), 4)
            self.assertEqual(history, (path / "permit-log.json").read_bytes())
            self.assertEqual(len(after["checks"]), 3)

    def test_group_fingerprint_and_secret_exclusion(self):
        with patch("archive.urllib.request.urlopen") as request, patch.dict(os.environ, GH_READ_TOKEN="confidential"):
            response = request.return_value.__enter__.return_value
            response.headers = {}
            response.read.side_effect = [b"B", b"A", b"A", b"POST", b"private", b"api"]
            batch = Capture("test")
            with observe_public_gets(batch):
                for _ in range(3):
                    get("https://example.org/feed")
                get("https://example.org/submit", body={"q": 1})
                get("https://example.org/?api_key=private")
                get("https://api.github.com/repos")
            batch.record(self.root, self.ledger, "2027-01-01T00:00:00Z", [], True)
            self.save()
            self.assertEqual(audit_evidence(self.root)["files"], [])
            record, = self.ledger["checks"]
            self.assertEqual((record["responses"], record["bytes"]), (3, 3))
            self.assertEqual(record["sha256"], sha("\n".join(sorted(map(sha, ["A", "A", "B"])))))
            self.assertNotIn("example", json.dumps(self.ledger))

    def test_errors_reported_without_exception_cannot_replace_old_data(self):
        folder = self.root / "sample"
        save(folder / "about.json", dict(id="sample", minutes=15))

        def fetch(seed, index, errors):
            yield "2017-01", "https://example.org", [{"id": "a", "name": "A", "value": 3}], "2026-12-30T00:00:00Z"

        def partial(seed, index, errors):
            yield "2017-01", "https://example.org", [{"id": "a", "name": "A", "value": 5}], "2026-12-31T00:00:00Z"
            errors.append("missing page")

        with (patch.object(collect, "DATA", self.root), patch.object(archive, "DATA", self.root),
              patch.object(collect, "import_module") as module, patch.dict(os.environ, GITHUB_OUTPUT="")):
            module.return_value.collect = fetch
            collect.collect(force=True)
            previous = (folder / "2017.json").read_bytes()
            module.return_value.collect = partial
            collect.collect(force=True)
            self.assertEqual((folder / "2017.json").read_bytes(), previous)
            self.assertEqual(audit_evidence(self.root)["failures"][0]["code"], "missing")

    def test_no_foreign_metadata_active_pages_or_wrong_zip(self):
        self.assertFalse(safe_original("vanpermits", "permits.json", b'[{"address": "not public"}]'))
        self.assertFalse(safe_original("planets", "discovery.csv", b"<html>Please sign in</html>"))
        self.assertFalse(safe_original("honey", "32100353.zip", b"not a ZIP"))
        for extra in ("", "../../file", "script.exe"):
            stream = io.BytesIO()
            with zipfile.ZipFile(stream, "w") as z:
                z.writestr("32100353.csv", '"REF_DATE","GEO"')
                z.writestr("32100353_MetaData.csv", '"Cube Title","Product Id"')
                if extra:
                    z.writestr(extra, "unknown")
            self.assertEqual(safe_original("honey", "32100353.zip", stream.getvalue()), not extra)

    def test_damage_and_ledger_seal(self):
        capture = Capture("planets")
        raw = b'disc_year,discoverymethod\n2001,"Transit"\n'
        capture(REVIEWED["planets"]["discovery.csv"], raw)
        capture.record(self.root, self.ledger, "2027-01-01T00:00:00Z", [], True)
        self.save()
        self.assertEqual(audit_evidence(self.root), self.ledger)
        path = self.root / self.ledger["files"][0]["path"]
        path.write_bytes(gzip.compress(b'changed'))
        with self.assertRaisesRegex(ValueError, "Damaged"):
            audit_evidence(self.root)
        path.write_bytes(gzip.compress(raw))
        (self.root / "evidence/ledger.json").write_text("{}")
        with self.assertRaisesRegex(ValueError, "ledger"):
            audit_evidence(self.root)
