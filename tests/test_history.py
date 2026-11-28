"""Pieza 3: plataforma sacada de la descripción y ranking mensual."""
import unittest

from sgl.build import monthly_stats
from sgl.marketplace import parse_sold_online
from sgl.site import ALERT_URL, monthly_svg, monthly_table, short_text, site_data


def plats(desc):
    return [(l["platform"], l["listing_ids"], l["shop"]) for l in parse_sold_online(desc)]


class TestSoldOnline(unittest.TestCase):
    def test_amazon_asin_and_ebay(self):
        d = ("Christmas lighting chain with 100 LED lights, 10 m. Product sold online, "
             "in particular via Amazon (ASIN: B0196IJF70) and eBay.")
        self.assertEqual(plats(d), [("Amazon", ["B0196IJF70"], None), ("eBay", [], None)])

    def test_several_asins(self):
        d = "Product sold online, in particular via Amazon (ASIN: B0DS25FC1T, B0DS258PPF)."
        self.assertEqual(plats(d), [("Amazon", ["B0DS25FC1T", "B0DS258PPF"], None)])

    def test_label_variants(self):
        d = "Product sold online, in particular via eBay (Unique identifier: 145854397267). "
        self.assertEqual(plats(d), [("eBay", ["145854397267"], None)])
        d = "Product sole online, in particular via Amazon (ASIN B08RRS8251)."
        self.assertEqual(plats(d), [("Amazon", ["B08RRS8251"], None)])

    def test_domain_in_sentence_is_not_end(self):
        d = "Product sold online, in particular via www.kralovstvo-hraciek.sk. Batch 12."
        self.assertEqual(plats(d), [("Other", [], "kralovstvo-hraciek.sk")])

    def test_known_names_and_typos(self):
        self.assertEqual(plats("Product sold online, in particular via Temu."), [("Temu", [], None)])
        self.assertEqual(plats("Product sold online, in particular via AliExpess "
                               "(product identification number: 4000345290950)."),
                         [("AliExpress", ["4000345290950"], None)])
        self.assertEqual(plats("Product sold online, in particular via TIKTOK."),
                         [("TikTok Shop", [], None)])

    def test_shop_name_without_domain(self):
        self.assertEqual(plats("Product sold online, in particular via Wilko and The Range."),
                         [("Other", [], "Wilko"), ("Other", [], "The Range")])

    def test_amazon_bad_ids_dropped(self):
        d = "Product sold online, in particular via Amazon (fulfillment number: FBA15JV2CVTNU000003)."
        self.assertEqual(plats(d), [("Amazon", [], None)])

    def test_no_shop(self):
        self.assertEqual(plats("Toy car. Product sold online."), [])
        self.assertEqual(plats("The product is sold online on several websites."), [])
        self.assertEqual(plats(""), [])

    def test_offline_sale_keeps_only_marketplaces(self):
        self.assertEqual(plats("Product sold, in particular via eBay."), [("eBay", [], None)])
        self.assertEqual(plats("Product sold, in particular via Lidl stores."), [])

    def test_marked_as_description(self):
        l = parse_sold_online("Product sold online, in particular via Shein.")[0]
        self.assertEqual(l["source"], "description")


def alert(date, *platforms):
    return {"date": date, "listings": [{"platform": p, "listing_ids": []} for p in platforms]}


class TestMonthly(unittest.TestCase):
    def setUp(self):
        self.alerts = [
            alert("2026-01-05", "Amazon"), alert("2026-01-20", "Amazon", "eBay"),
            alert("2026-03-02", "Temu", "Other"), alert("2026-03-09", "Other"),
            alert("2026-03-10", "Amazon", "Amazon"), alert(None, "Amazon"),
        ]

    def test_counts(self):
        m = monthly_stats(self.alerts, top=1)
        self.assertEqual(m["months"], ["2026-01", "2026-03"])
        self.assertEqual(m["total"], [2, 3])
        self.assertEqual(m["series"]["Amazon"], [2, 1])  # dos anuncios de Amazon, una alerta
        self.assertEqual(m["series"]["Other marketplaces"], [1, 1])  # eBay, Temu
        self.assertEqual(m["series"]["Own web shops"], [0, 2])
        self.assertNotIn("Other", m["series"])

    def test_svg_and_table(self):
        m = monthly_stats(self.alerts)
        svg = monthly_svg(m)
        self.assertTrue(svg.startswith("<svg") and svg.endswith("</svg>"))
        self.assertIn("<title>Amazon</title>", svg)
        self.assertNotIn("Own web shops", svg)
        t = monthly_table(m)
        self.assertLess(t.index("2026-03"), t.index("2026-01"))  # el mes más reciente arriba

    def test_empty(self):
        self.assertEqual(monthly_svg({"months": [], "series": {}}), "")
        self.assertEqual(monthly_stats([])["months"], [])


class TestCompactData(unittest.TestCase):
    def test_short_text(self):
        self.assertEqual(short_text("abc", 10), "abc")
        self.assertEqual(short_text("one two, three four", 12), "one two…")
        self.assertEqual(short_text(None, 5), "")

    def test_url_only_when_not_derivable(self):
        base = {"case": "c", "date": "2026-01-01", "category": "", "product": "", "brand": "",
                "name": "", "model": "", "risk_type": "", "risk_level": "", "danger": "",
                "measures": [], "country": "", "listings": [], "barcodes": []}
        a = dict(base, id="123", url=ALERT_URL + "123")
        b = dict(base, id=None, case="SR/1/26", url="https://example.org/x")
        d = site_data([a, b])["alerts"]
        self.assertNotIn("u", d["123"])
        self.assertEqual(d["SR/1/26"]["u"], "https://example.org/x")


if __name__ == "__main__":
    unittest.main()
