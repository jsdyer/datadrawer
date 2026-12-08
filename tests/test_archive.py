import sys, pathlib, unittest, tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))
import collect as c
from drawers import row, parkingspaces, checkpointtime


class Archive(unittest.TestCase):
    def test_revisions(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = pathlib.Path(tmp)
            i = dict(latest={})
            for value in [1, 1, 2, 1]:
                c.add(
                    f,
                    i,
                    "2026-12",
                    "https://example.org",
                    [row("a", "A", value)],
                    "now",
                )
            self.assertEqual(len(c.read(f / "2026.json")), 3)
        with self.assertRaises(ValueError):
            c.validate([row("a", "A", 0), row("a", "B", 2)])

    def test_feeds(self):
        self.assertIsNone(
            parkingspaces.rows([dict(valid=False, lotID=1, name="A", address="A")])[0][
                "value"
            ]
        )
        b = '<div id="block-catsawaittimes"><table><tr><td>A</td><td>5–10 min</td></tr><tr><td>B</td><td>Not available</td></tr></table></div>'.encode()
        x = checkpointtime.extract(
            "Test", b"<!doctype html><meta charset=utf-8>" + b, "url", "now"
        )
        self.assertEqual((x[0]["lower"], x[0]["value"], x[1]["value"]), (5, 10, None))

    def test_drawers(self):
        for k, d in c.read(c.DATA / "status.json")["drawers"].items():
            folder = c.DATA / k
            idx = c.read(folder / "index.json")["latest"]
            self.assertEqual(len(idx), d["periods"])
            for bucket in set(x["file"] for x in idx.values()):
                seen = {}
                for x in c.read(folder / bucket):
                    c.validate(x["rows"])
                    self.assertEqual(c.sha(c.dump([x["rows"], x["source"]])), x["hash"])
                    seen[x["period"]] = x["hash"]
                self.assertEqual(
                    seen, {t: r["hash"] for t, r in idx.items() if r["file"] == bucket}
                )
