import base64
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from archive import DATA, read, sha, dump
from drawers import experiments as e


class Experiments(unittest.TestCase):
    def test_all_published_inputs(self):
        stories = read(DATA.parent / "stories.json")
        independent = {"papertitles", "wordhistory", "webweight", "mapanchors"}
        for k in set(e.SNAP) | set(e.READERS):
            about = read(DATA / k / "about.json")
            self.assertEqual(
                stories["independentSources" if k in independent else "publicSources"][
                    k
                ],
                about["url"],
            )
            self.assertEqual(k in independent, bool(about.get("independent")))
            index = read(DATA / k / "index.json")
            self.assertGreaterEqual(len(index["latest"]), about["minimum_periods"])
            byfile = {}
            for t, r in index["latest"].items():
                f = r["file"]
                if f not in byfile:
                    byfile[f] = {
                        (x["period"], x["hash"]): x for x in read(DATA / k / f)
                    }
                entry = byfile[f][t, r["hash"]]
                rows = entry["rows"]
                self.assertEqual(sha(dump([rows, entry["source"]])), r["hash"])
                if k == "freezing":
                    for r in rows:
                        days = [e.straddles(v) for v in r["profile"]]
                        self.assertEqual(r["value"], days.count(True))
                        self.assertGreaterEqual(len(days) - days.count(None), 350)
                if k == "cropmaps":
                    for row in rows:
                        p = row["profile"]
                        self.assertIn("/" + t[:4] + "/ImageServer/", row["source"])
                        grid = base64.b64decode(p["grid"], validate=True)
                        self.assertEqual(len(grid), 96 * 96)
                        self.assertFalse(set(grid) - set(map(int, p["classes"])))
                        self.assertEqual(
                            row["value"],
                            round(100 * grid.count(p["code"]) / len(grid), 2),
                        )
                if k == "gdprevisions":
                    path = rows[0]["profile"]
                    self.assertEqual(path, sorted(path))
                    self.assertEqual(
                        [r["value"] for r in rows], [path[0][1], path[-1][1]]
                    )
                if k == "telescopeweek":
                    for week in rows[0]["profile"].values():
                        self.assertEqual(len(week["bins"]), 168)
                        ids = [
                            v
                            for hour in week["bins"]
                            for group in hour.values()
                            for v in group
                        ]
                        self.assertEqual(week["count"], len(set(ids)))
                        self.assertEqual(len(ids), len(set(ids)))
                if k == "dayclock":
                    for group in rows[0]["profile"].values():
                        for days in group.values():
                            self.assertEqual(list(map(len, days)), [288, 288])
                if k == "solarplaces":
                    for town in rows[0]["profile"].values():
                        self.assertEqual(list(map(len, town)), [6] * 13)

    def test_static_capture_is_reused_and_lost_locations_fail(self):
        k = "landmotion"
        meta = read(DATA / k / "about.json")
        index = read(DATA / k / "index.json")
        t = max(index["latest"])
        profile = e.edition(k, index, t)["rows"][0]["profile"]

        def capture(data):
            with patch.dict(e.SNAP, {k: lambda *_: (data, len(data))}), patch.object(
                e, "now", return_value="2030-01-02T00:00:00Z"
            ):
                return list(e.collect_source(meta, None, index, []))[0][0]

        self.assertEqual(capture(profile), t)
        with patch.dict(meta, {"url": "https://example.org/new-catalogue"}):
            self.assertEqual(capture(profile), "2030-01-02")
        self.assertEqual(capture(dict(profile, extra={})), "2030-01-02")
        with self.assertRaisesRegex(ValueError, "Missing previous coverage"):
            capture({})

    def test_retracted_release_requires_review(self):
        k = "gdprevisions"
        meta = read(DATA / k / "about.json")
        index = read(DATA / k / "index.json")
        incoming = []
        for t in index["latest"]:
            record = e.edition(k, index, t)
            incoming.append((t, record["source"], record["rows"]))
        incoming[0][2][0]["profile"].pop()
        with patch.dict(e.READERS, {k: lambda *_: incoming}), self.assertRaisesRegex(
            ValueError, "Missing GDP edition"
        ):
            list(e.collect_source(meta, None, index, []))

    def test_tap_counts_an_id_only_at_its_first_start(self):
        raw = b"instrument_name,observationID,time_bounds_lower\na,x,0.5\na,x,0.25\nb,y,6.9999\n"
        m = {"weeks": ["1858-11-17"], "feed": "https://example.org/"}
        data, _ = e.telescope(m, lambda *_: raw)
        w = data[m["weeks"][0]]
        self.assertEqual(w["count"], 2)
        self.assertEqual(w["bins"][6], {"a": ["x"]})
        self.assertEqual(w["bins"][167], {"b": ["y"]})
        with self.assertRaises(ValueError):
            e.telescope(m, lambda *_: raw + b"a,z,7\n")

    def test_incomplete_title_groups_fail(self):
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            list(
                e.papers(
                    {"feed": "https://example.org", "queries": {"a": "one"}},
                    lambda *_: json.dumps(
                        {"meta": {"groups_count": 1}, "group_by": []}
                    ),
                )
            )
