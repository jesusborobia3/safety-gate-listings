import csv
import json
import pathlib
import shutil
import subprocess
import tempfile
import unittest

from sgl.build import build
from sgl.site import ALERT_URL, gtin14, ranking_rows, site_data, write_alerts_csv

FIX = pathlib.Path(__file__).parent / "fixtures"
ROOT = pathlib.Path(__file__).parent.parent


def alert(**kw):
    a = {"id": "1", "case": "C1", "date": "2026-11-01", "url": "https://x/1", "category": "Toys",
         "product": "Toy", "brand": "Acme", "name": "Blocks", "model": "X", "barcodes": [],
         "risk_type": "Choking", "risk_level": "Serious risk", "danger": "d" * 900,
         "measures": ["Removal of this product listing by the online marketplace"],
         "country": "France", "origin": "China", "listings": [], "has_pictures": True}
    a.update(kw)
    return a


class TestSiteData(unittest.TestCase):
    def test_gtin14(self):
        self.assertEqual(gtin14("4250525376548"), "04250525376548")
        self.assertEqual(gtin14("0 12345 67890 5"), "00012345678905")
        self.assertIsNone(gtin14("123"))

    def test_keys_ids_and_barcodes(self):
        a = alert(barcodes=["4250525376548"], listings=[
            {"platform": "Amazon", "listing_ids": ["B0ABCDEF12"], "shop": None, "raw": ""}])
        d = site_data([a])
        self.assertEqual(d["keys"], {"04250525376548": ["1"], "b0abcdef12": ["1"]})
        self.assertEqual(d["alerts"]["1"]["me"], ["listing removed"])
        self.assertLessEqual(len(d["alerts"]["1"]["dg"]), 161)
        self.assertTrue(d["alerts"]["1"]["dg"].endswith("…"))

    def test_alert_without_listing_is_searchable_by_barcode(self):
        d = site_data([alert(barcodes=["96385074"])])
        self.assertIn("00000096385074", d["keys"])

    def test_csv_matches_search_listings(self):
        a = alert(url=ALERT_URL + "1", name='Étoile, "bleue"', model="-blue", listings=[
            {"platform": "Amazon", "listing_ids": ["B01", "B02"], "shop": None},
            {"platform": "Other", "listing_ids": [], "shop": "example.org"},
            {"platform": ")", "listing_ids": [], "shop": None},
        ])
        b = alert(id=None, case="C2", url="https://example.org/alert", listings=[
            {"platform": "Etsy", "listing_ids": ["0001"], "shop": None},
        ])
        c = alert(id="3", listings=[])
        data = site_data([a, b, c])
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "alerts.csv"
            write_alerts_csv(data, path)
            with path.open(newline="", encoding="utf-8") as stream:
                rows = list(csv.DictReader(stream))

        self.assertEqual([(r["alert_id"], r["platform"]) for r in rows],
                         [("1", "Amazon"), ("1", "Other"), ("C2", "Etsy")])
        self.assertEqual(rows[0]["name"], 'Étoile, "bleue"')
        self.assertEqual(rows[0]["model"], "'-blue")
        self.assertEqual(rows[0]["listing_ids"], "B01; B02")
        self.assertEqual(rows[0]["shop"], "")
        self.assertEqual(rows[1]["shop"], "example.org")
        self.assertEqual(rows[0]["official_url"], ALERT_URL + "1")
        self.assertEqual(rows[2]["official_url"], "https://example.org/alert")


    def test_category_counts_each_platform_once_per_alert(self):
        from sgl.site import category_table

        listings = [{"platform": "<A>"}, {"platform": "<A>"}, {"platform": "Other"}]
        rows = [alert(listings=listings), alert(category="Electrical appliances and equipment",
                                                listings=listings[:1])]
        table = category_table(rows)
        self.assertIn("&lt;A&gt;", table)
        self.assertIn("Own web shops", table)
        self.assertIn("<td class=n>1</td><td class=n>1</td><td class=n>0</td>", table)
        self.assertNotIn("<td class=n>2</td>", table)

    def test_ranking_escapes_and_labels_own_shops(self):
        stats = {"platforms": [
            {"platform": "Other", "alerts": 2, "with_id": 0, "serious": 2, "removed": 1,
             "top_categories": [["<Toys>", 2]]}]}
        row = ranking_rows(stats)
        self.assertIn("Own web shops", row)
        self.assertIn("&lt;Toys&gt;", row)
        self.assertIn("50 %", row)


class TestRender(unittest.TestCase):
    def test_build_writes_site(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = pathlib.Path(tmp)
            build([FIX / "report.xml"], tmp / "out", tmp / "site")
            for f in ("index.html", "ranking.html", "search.js", "style.css", "data/search.json",
                      "data/alerts.csv"):
                self.assertTrue((tmp / "site" / f).exists(), f)
            for page in ("index.html", "ranking.html"):
                text = (tmp / "site" / page).read_text()
                self.assertNotIn("{{", text, page)
                self.assertIn("CC BY 4.0", text)
            data = json.loads((tmp / "site" / "data" / "search.json").read_text())
            self.assertTrue(data["alerts"])
            ranking = (tmp / "site" / "ranking.html").read_text()
            self.assertIn('href="data/alerts.csv" download', ranking)
            self.assertIn('Alerts by category', ranking)
            with (tmp / "site" / "data" / "alerts.csv").open(newline="", encoding="utf-8") as stream:
                rows = list(csv.DictReader(stream))
            expected = [(aid, item["p"]) for aid, rec in data["alerts"].items() for item in rec["l"]]
            self.assertTrue(expected)
            self.assertEqual([(r["alert_id"], r["platform"]) for r in rows], expected)


@unittest.skipUnless(shutil.which("node"), "node no instalado")
class TestSearchJs(unittest.TestCase):
    def test_node(self):
        r = subprocess.run(["node", "--test", str(ROOT / "tests" / "search.test.js")],
                           capture_output=True, text=True, cwd=ROOT)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
