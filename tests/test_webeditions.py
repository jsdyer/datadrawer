import gzip
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from drawers import webeditions


class VisitMeasures(unittest.TestCase):
    def test_same_visit_preserves_zero_missing_and_provenance(self):
        with tempfile.TemporaryDirectory() as tmp:
            seed = Path(tmp) / "datadrawer"
            source = seed.parent / "govtrackercensus"
            (source / "data").mkdir(parents=True)
            at = "2026-12-08T00:00:00Z"
            site = dict(
                title="City",
                jurisdiction="BC",
                url="https://example.org",
                checked_at=at,
            )
            data = json.dumps(
                dict(
                    records=[
                        dict(
                            site,
                            id="one",
                            status="ok",
                            services=[],
                            request_count=15,
                            cookie_count=0,
                            third_party_count=2,
                        ),
                        dict(site, id="two", status="blocked"),
                    ]
                )
            ).encode()
            (source / "visit.gz").write_bytes(gzip.compress(data))
            digest = hashlib.sha256(data).hexdigest()
            history = source / "data/history.json"
            history.write_text(
                json.dumps([dict(captured_at=at, file="visit.gz", sha256=digest)])
            )
            for measure, value in (
                ("request_count", 15),
                ("cookie_count", 0),
                ("third_party_count", 2),
            ):
                (batch,) = webeditions.collect_source(
                    dict(metric=measure), seed, dict(latest={}), []
                )
                self.assertEqual((batch[0], batch[4]), (at, digest))
                self.assertEqual(
                    [(r["id"], r["value"], r["read_at"]) for r in batch[2]],
                    [("one", value, at), ("two", None, at)],
                )
            history.write_text(history.read_text().replace(digest, "0" * 64))
            with self.assertRaisesRegex(ValueError, "digest mismatch"):
                list(webeditions.collect(seed, dict(latest={}), []))
