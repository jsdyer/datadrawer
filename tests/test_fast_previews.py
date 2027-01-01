"""Exercise the public chart wall and its independent audit at bucket boundaries."""

from collections import defaultdict
from pathlib import Path
import sys
import tempfile
import unittest
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from archive import read, save
from chart_integrity import audit_charts
from gallery import generate


class FastPreviews(unittest.TestCase):
    def preview(self, dates, minutes=0):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        stage = Path(temp.name)
        data = stage / "data"
        folder = data / "checkpointtime"
        meta = dict(name="Airport screening queues", publisher="CATSA", unit="minutes",
                    default="a", minutes=minutes, periods=len(dates), checked=dates[-1], url="https://example.org")
        save(data / "status.json", dict(drawers={"checkpointtime": meta}))
        save(stage / "stories.json", dict(topics={"Travel": ["checkpointtime"]}, context={}, stories=[]))
        latest, buckets = {}, defaultdict(list)
        for i, date in enumerate(dates):
            name = date[:7] + ".json"
            latest[date] = dict(file=name, hash="current")
            rows = [dict(id="a", name="Halifax", value=i * 5),
                    dict(id="b", name="Calgary", value=i if i < 3 else None)]
            buckets[name].append(dict(period=date, hash="current", rows=rows))
        save(folder / "index.json", dict(latest=latest))
        for name, editions in buckets.items():
            save(folder / name, editions)
        generate(stage)
        audit_charts(stage)
        self.assertEqual(read(folder / "index.json")["latest"], latest)
        return stage

    def test_one_january_check_keeps_the_prior_months_charts(self):
        dates = ["2026-12-01T23:59:59Z", "2026-12-02T00:00:00Z",
                 "2026-12-31T23:30:00Z", "2027-01-01T00:01:00Z"]
        stage = self.preview(dates)
        # The second checkpoint has only two recent readings; don't promote it.
        card, = read(stage / "feed/index.json")["cards"]
        self.assertEqual(card["id"], "a")
        doc = read(stage / "feed" / (card["slug"] + ".json"))
        self.assertEqual(doc["points"], [[dates[1], 5], [dates[2], 10], [dates[3], 15]])
        query = parse_qs(urlsplit(doc["record"]).query)
        self.assertEqual((query["from"], query["to"]), ([dates[1]], [dates[-1]]))

    def test_leap_day_window_can_span_three_buckets(self):
        dates = ["2024-01-30T22:00:00Z", "2024-01-31T00:00:00Z",
                 "2024-02-29T23:55:00Z", "2024-03-01T00:00:00Z"]
        stage = self.preview(dates)
        self.assertEqual(read(stage / "data/charts.json")["checkpointtime"]["dates"], dates[1:])

    def test_slow_series_keep_long_history(self):
        dates = ["2025-02-01T02:00:00Z", "2026-06-01T01:15:00Z", "2027-01-01T00:12:00Z"]
        stage = self.preview(dates, minutes=45)
        self.assertEqual(read(stage / "data/charts.json")["checkpointtime"]["dates"], dates)
