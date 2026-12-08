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
                    c.validate(x["rows"], d.get("signed", False))
                    self.assertEqual(c.sha(c.dump([x["rows"], x["source"]])), x["hash"])
                    seen[x["period"]] = x["hash"]
                self.assertEqual(
                    seen, {t: r["hash"] for t, r in idx.items() if r["file"] == bucket}
                )

    def test_ferry_calendar_and_page_integrity(self):
        import json
        from drawers.historical import records

        meta = dict(id="halifax", feed="https://example.org")
        data = dict(
            f0=dict(
                features=[
                    dict(
                        attributes=dict(
                            OBJECTID=1,
                            ROUTE_DATETIME=1735693200000,
                            ROUTE_NUMBER="DH",
                            ROUTE_NAME="Dartmouth",
                            RIDERSHIP_TOTAL=9,
                        )
                    )
                ]
            ),
            fcount=dict(count=1),
        )

        def read(k, url):
            return json.dumps(data[k])

        period, r = list(records(meta, read))[0]
        self.assertEqual((period, r["value"]), ("2024-12", 9))
        data["fcount"]["count"] = 2
        with self.assertRaises(ValueError):
            list(records(meta, read))
        data["f0"]["features"] *= 2
        with self.assertRaises(ValueError):
            list(records(meta, read))

    def test_full_year_state_data(self):
        from drawers.historical import statewide

        for temperature, field, code, m, missing, expected in [
            (True, "tmpcst", "002", 14.0, -99.9, -10.0),
            (False, "pcpnst", "001", 1.0, -9.99, 304.8),
        ]:
            directory = f'<a href="climdiv-{field}-v1.0.0-20261101">'.encode()

            def line(i, yr, jan):
                return f"{i:03}{code}{yr}" + f"{jan:7.2f}" + f"{m:7.2f}" * 11

            raw = "\n".join(
                [line(i, 2025, m) for i in range(1, 51)] + [line(1, 2026, missing)]
            ).encode()
            rows = list(statewide(directory, lambda k, u: raw, "url", temperature))
            self.assertEqual(len(rows), 50)
            self.assertEqual(
                (rows[44][1]["name"], rows[44][1]["value"]), ("Washington", expected)
            )

    def test_migration_balances(self):
        idx = c.read(c.DATA / "move/index.json")["latest"]
        bucket = c.read(c.DATA / "move" / idx["1961-07"]["file"])
        for e in bucket:
            rows = {r["id"]: r["value"] for r in e["rows"]}
            self.assertEqual(
                rows["Nova Scotia"], rows["Nova Scotia-in"] - rows["Nova Scotia-out"]
            )
