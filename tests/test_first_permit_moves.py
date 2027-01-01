"""Reproduce the first two January 1 city captures, independent of later observations."""
import csv
import gzip
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from archive import DATA, read, sha
from vanpermits import LOG, replay


class FirstPermitMoves(unittest.TestCase):
    def test_first_changes_match_the_saved_city_files(self):
        log = read(DATA / "vanpermits" / LOG)
        first, second = log["editions"][:2]
        self.assertEqual([entry["observed"][:10] for entry in (first, second)], ["2027-01-01"] * 2)
        self.assertEqual([entry["processed"][:10] for entry in (first, second)], ["2026-12-31", "2027-01-01"])
        before = replay(dict(log, editions=[first]))
        after = replay(dict(log, editions=[first, second]))

        # Use the precise bytes for the second export. Never substitute the latest download.
        original = gzip.decompress((DATA / "evidence" / (second["source_sha256"] + ".gz")).read_bytes())
        self.assertEqual(sha(original), second["source_sha256"])
        records = json.loads(original)
        self.assertEqual(len(records), len(after))
        self.assertEqual({r["permitnumber"]: (r["issuedate"], r["geolocalarea"]) for r in records}, after)
        common = before.keys() & after.keys()
        self.assertEqual((len(before), len(after), len(common)), (53170, 53173, 53164))
        self.assertEqual((len(after.keys() - common), len(before.keys() - common)), (9, 6))
        changed = {k: (before[k][0], after[k][0]) for k in common if before[k][0] != after[k][0]}
        self.assertEqual(len(changed), 435)
        self.assertEqual(sum(a[:7] != b[:7] for a, b in changed.values()), 427)
        self.assertEqual(sum(a[:4] != b[:4] for a, b in changed.values()), 245)
        self.assertEqual(sum(max(a, b) < "2026-01-01" for a, b in changed.values()), 411)
        self.assertEqual(sum(a > b for a, b in changed.values()), 214)
        self.assertEqual(changed["BU468027"], ("2017-01-11", "2017-06-07"))
        self.assertEqual(before["BU467876"], after["BU467876"])

        # A movement between months differs from an ID first seen or absent.
        march = "2017-03"
        earlier = {k for k, (day, _) in before.items() if day.startswith(march)}
        later = {k for k, (day, _) in after.items() if day.startswith(march)}
        self.assertEqual((len(earlier), len(later)), (608, 612))
        self.assertEqual((len((later - earlier) & common), len((earlier - later) & common)), (5, 3))
        self.assertEqual((len(later - common), len(earlier - common)), (3, 1))

        with (Path(__file__).resolve().parents[1] / "web/oddities/permit-dates.csv").open() as stream:
            entries = csv.reader(stream)
            next(entries)
            november = {k: a for k, a, b in entries}
        self.assertEqual(len(changed.keys() & november.keys()), 263)
        self.assertEqual(sum(november.get(k) == b for k, (_, b) in changed.items()), 191)
