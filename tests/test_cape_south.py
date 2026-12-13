"""Check the actual Cape Town field mapping against a City export sample."""

import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from archive import DATA, read
from drawers.regional_sources import reservoirs


class CapeDamTest(unittest.TestCase):
    def test_maps_six_major_dams_and_keeps_the_city_percentage(self):
        meta = read(DATA / "capedams/about.json")
        item = dict(id=meta["item"], orgId=meta["organisation"], owner="cctgis",
                    type="Feature Service", url="https://example.org/FeatureServer/13")
        sample = (
            "day,wemmershoek_grossperc,steenbras_upper_grossperc,steenbras_lower_grossperc,"
            "voelvlei_grossperc,bergriver_grossperc,theewaterskloof_grossperc,major_grossperc\n"
            "2026/04/29 00:00:00+00,49.6,57.3,39.7,49.7,47.63,47.14,47.91693804\n"
        )
        sources = {meta["feed"]: json.dumps(item).encode(),
                   meta["additional_requests"][0]["url"]: sample.encode("utf-8-sig")}
        rows = list(reservoirs(meta, lambda key, url: sources[url]))
        self.assertEqual(len(rows), 7)
        self.assertTrue(all(m == "2026-04" and "2026-04-29" in r["detail"] for m, r in rows))
        self.assertEqual({r["id"]: (r["name"], r["value"]) for _, r in rows}, {
            "system": ("Six major reservoirs combined", 47.91693804),
            "wemmershoek": ("Wemmershoek", 49.6),
            "steenbrasupper": ("Steenbras Upper", 57.3),
            "steenbraslower": ("Steenbras Lower", 39.7),
            "voelvlei": ("Voëlvlei", 49.7),
            "bergriver": ("Berg River", 47.63),
            "theewaterskloof": ("Theewaterskloof", 47.14),
        })
