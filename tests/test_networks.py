"""Check the calculations and fail closed on changes to the public source files."""

import io, json, sys, unittest
from pathlib import Path
from openpyxl import Workbook

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from archive import DATA, read
from drawers import networks as n
from drawers.international import response_counts


def meta(k):
    return read(DATA / k / "about.json")


def feed(value):
    return lambda *_: json.dumps(value).encode()


class Networks(unittest.TestCase):
    def test_bank_scope_and_unavailable_branches(self):
        records = [
            dict(
                data=dict(
                    ID=f"CB_{y}_USA",
                    YEAR=str(y),
                    STALP="USA",
                    BANKS=10,
                    OFFICES=10 + b,
                    BRANCHES=b,
                )
            )
            for y, b in [(1934, 0), (1935, 4)]
        ]
        doc = dict(meta=dict(total=2), data=records)
        values = {
            (y, r["id"]): r["value"] for y, r in n.banks(meta("bankdoors"), feed(doc))
        }
        self.assertNotIn(("1934", "offices"), values)
        self.assertEqual(values["1935", "perbank"], 1.4)
        records[-1]["data"]["OFFICES"] = 88
        with self.assertRaises(ValueError):
            list(n.banks(meta("bankdoors"), feed(doc)))

    def test_published_response_labels(self):
        agg = dict(
            doc_count_error_upper_bound=0,
            sum_other_doc_count=0,
            buckets=[dict(key="Yes", doc_count=4)],
        )
        doc = dict(aggregations=dict(timely=dict(doc_count=5, timely=agg)))
        self.assertEqual(response_counts(doc, "timely", 5)["No published label"], 1)
        agg["sum_other_doc_count"] = 1
        with self.assertRaises(ValueError):
            response_counts(doc, "timely", 5)

    def test_uk_licence_must_apply_to_exact_download(self):
        d = meta("ukcomplaints")
        url = "https://www.fca.org.uk/publication/data/aggregate-complaints-data-2026-h1.xlsx"
        html = dict(
            fca=f'<a href="{url}">Latest</a>',
            search='<a href="/dataset/example">FCA 2026 H1</a>',
            licence=f'<a href="{url}">file</a><footer><a href="{d["licence"]}">Terms</a></footer>',
        )
        get = lambda key, url: html[key].encode()
        with self.assertRaises(ValueError):
            n.licensed_workbook(d, get)
        html["licence"] = html["licence"].replace(
            '<a href="https://www.nationalarchives',
            '<a rel="dc:rights" href="https://www.nationalarchives',
        )
        self.assertEqual(n.licensed_workbook(d, get)[0], url)
        html["licence"] = html["licence"].replace(url, url + "x")
        with self.assertRaises(ValueError):
            n.licensed_workbook(d, get)

    def test_uk_half_year_sums_require_all_categories(self):
        d = meta("ukcomplaints")
        w = Workbook()
        s = w.active
        s.title = "Product Group"
        s.append(["Semester", "Product Group", "Variable type", "Variable", "Volume"])
        for name in d["products"]:
            s.append(["2025 H2", name, "Complaints opened", "Total", 4])

        def parse():
            f = io.BytesIO()
            w.save(f)
            return list(n.products(d, f.getvalue(), "file", "listing", "2025 H2"))

        date, r = parse()[0]
        self.assertEqual((date, r["value"]), ("2025-07", 20))
        s.delete_rows(2)
        with self.assertRaises(ValueError):
            parse()

    def test_forest_total_and_units(self):
        def tr(*cells):
            return "<tr>" + "".join("<td>" + x + "</td>" for x in cells) + "</tr>"

        html = (
            "<table>"
            + tr("Year", "Fires", "Acres", "Forest Service", "DOI Agencies", "Total")
            + tr("1985", "2", "5", "$1,200,000", "$800,000", "$2,000,000")
            + tr("", "5 year average")
            + "</table>"
        )
        get = lambda *_: html.encode()
        self.assertEqual(list(n.wildfire(meta("firecost"), get))[0][1]["value"], 1.2)
        html = html.replace("800,000", "810,000")
        with self.assertRaises(ValueError):
            list(n.wildfire(meta("firecost"), get))

    def test_boarding_zero_and_missing(self):
        rows = [
            dict(
                year="2020",
                month="April",
                mode=k,
                mode_name=k,
                reports="1",
                records="2",
                trips="0",
            )
            for k in ("MB", "FB", "HR", "LR")
        ]
        rows[-1].update(reports="0", trips=None)
        data = list(n.rides(meta("transitmodes"), feed(rows)))
        self.assertEqual(len(data), 3)
        self.assertEqual(data[0][1]["value"], 0)
        self.assertEqual(data[0][1]["profile"]["missing"], 1)
        with self.assertRaises(ValueError):
            list(n.rides(meta("transitmodes"), feed(rows * 2)))

    def test_routes_require_date_agency_and_rights(self):
        d = meta("seattleroutes")
        record = dict(
            download_date="01-13-2024",
            ntd_id="'00001'",
            route_id="1",
            route_type_text="Bus",
        )
        info = dict(ntd_id="00001", state="WA", license="CC-BY-3.0", routes=999)

        def get(key, url):
            if key == "snapshots":
                return json.dumps(
                    [dict(status="published", download_date="2024-01-13")]
                )
            return json.dumps(info if key.startswith("agency-") else [record])

        self.assertEqual(list(n.schedules(d, get))[0][1]["value"], 1)
        record["download_date"] = "01-14-2024"
        with self.assertRaises(ValueError):
            list(n.schedules(d, get))
        record["download_date"] = "2024-01-13"
        info["license"] = None
        with self.assertRaises(ValueError):
            list(n.schedules(d, get))

    def test_numbering_current_geographic_only(self):
        lines = ["File Date,12/31/2020", "NPA_ID,IN_SERVICE,USE,IN_SERVICE_DT,COUNTRY"]
        lines.extend(
            f"{i},Y,G,01-Jan-1947,CANADA" if i == 204 else f"{i},Y,N,01-Jan-2001,US"
            for i in range(200, 1000)
        )
        get = lambda *_: "\n".join(lines).encode()
        result = {(y, r["id"]): r["value"] for y, r in n.areas(meta("areacodes"), get)}
        self.assertEqual(result["1947", "CA"], 1)
        self.assertEqual(result["2001", "US"], 0)
        lines.pop()
        with self.assertRaises(ValueError):
            list(n.areas(meta("areacodes"), get))

    def test_registry_counts_numbers_and_excludes_undated(self):
        lines = [
            "2.3|arin|1|3|19700101|20240101|-0500",
            "arin|*|asn|*|3|summary",
            "arin|CA|asn|1|2|20000101|assigned|x",
            "arin|US|asn|4|1|20000101|assigned|y",
            "arin|CA|asn|5|8|00000000|assigned|z",
        ]
        get = lambda *_: "\n".join(lines).encode()
        self.assertEqual(list(n.arin(meta("netnumbers"), get))[0][1]["value"], 2)
        lines.pop()
        with self.assertRaises(ValueError):
            list(n.arin(meta("netnumbers"), get))

    def test_routing_uses_separate_bases(self):
        data = [
            dict(
                date=f"{y}-01-01",
                dataset_id=f"{y}0101.4.world",
                ip_version=4,
                number_prefixes=v,
                number_asns_seen=40,
            )
            for y, v in [(2012, 100), (2013, 125)]
        ]
        result = list(n.routes(meta("routegrowth"), feed(dict(data=data))))
        self.assertEqual(list(result[-1][1]["profile"].values()), [125, 100])
        data.pop(0)
        with self.assertRaises(ValueError):
            list(n.routes(meta("routegrowth"), feed(dict(data=data))))

    def test_release_days_are_distinct_utc_dates(self):
        d = dict(feed="https://example.org/", packages={"react": ["npm", "React"]})
        ident = dict(system="NPM", name="react")
        versions = [
            dict(
                versionKey=dict(**ident, version=v), publishedAt="2020-05-02T01:00:00Z"
            )
            for v in ["1.0.0", "1.0.1", "1.0.2-beta"]
        ]
        versions[-1]["publishedAt"] = "2020-05-03T01:00:00Z"
        get = feed(dict(packageKey=ident, versions=versions))
        date, r = next(n.releases(d, get))
        self.assertEqual((date, r["value"], sum(r["profile"])), ("2020", 1, 1))
        del versions[0]["publishedAt"]
        with self.assertRaises(ValueError):
            list(n.releases(d, get))
