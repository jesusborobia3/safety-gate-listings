import json
import pathlib
import tempfile
import unittest

from sgl.build import build, platform_stats, search_index
from sgl.fetch import LIST_URL, fetch_all
from sgl.marketplace import extract_ids, parse_online_trader, platform_of, split_segments
from sgl.parse import iso_date, parse_barcodes, parse_measures, parse_report, parse_report_list

FIX = pathlib.Path(__file__).parent / "fixtures"


class TestSegments(unittest.TestCase):
    def test_two_platforms(self):
        self.assertEqual(split_segments("Amazon(B0BRZ1NY47) / AliExpress(1005009946201968) /"),
                         [("Amazon", "B0BRZ1NY47"), ("AliExpress", "1005009946201968")])

    def test_nested_parentheses(self):
        self.assertEqual(split_segments("Other(TEMU.com (unique identifier: 601100825958247)) /"),
                         [("Other", "TEMU.com (unique identifier: 601100825958247)")])

    def test_stray_closing_parenthesis(self):
        self.assertEqual(split_segments("Other(ManoMano ME90544942)) / "),
                         [("Other", "ManoMano ME90544942")])

    def test_empty(self):
        self.assertEqual(split_segments(""), [])
        self.assertEqual(split_segments("Amazon() /"), [("Amazon", "")])


class TestPlatforms(unittest.TestCase):
    def test_other_resolves_to_known(self):
        cases = {
            "Other(TEMU.com (unique identifier: 601100825958247)) /": ("Temu", ["601100825958247"]),
            "Other(Shein (sl251203326663246762)) /": ("Shein", ["sl251203326663246762"]),
            "Other(SHEIN) /": ("Shein", []),
            "Other(www.bol.com) /": ("Bol.com", []),
            "Other(Fruugo: 342637611-750769198) /": ("Fruugo", ["342637611-750769198"]),
            "Other(TIK TOK) /": ("TikTok Shop", []),
        }
        for raw, (plat, ids) in cases.items():
            l = parse_online_trader(raw)[0]
            self.assertEqual((l["platform"], l["listing_ids"]), (plat, ids), raw)

    def test_own_shop(self):
        l = parse_online_trader("Other(https://savontukkumyynti.fi) /")[0]
        self.assertEqual(l["platform"], "Other")
        self.assertEqual(l["shop"], "savontukkumyynti.fi")
        self.assertEqual(l["listing_ids"], [])

    def test_url_with_id(self):
        self.assertEqual(extract_ids("https://www.amazon.de/dp/B0ABCDEF12?ref=x"), ["B0ABCDEF12"])
        self.assertEqual(extract_ids("https://www.temu.com/x-g-601100825958247.html"), ["601100825958247"])

    def test_shop_url_without_id(self):
        self.assertEqual(extract_ids("https://gruenesgold.de/collections/cbd-kosmetik/products/cbd-vital"), [])

    def test_multiple_asins_and_case(self):
        l = parse_online_trader("Amazon(b0c89w212v,B0FQHSD9PR) /")[0]
        self.assertEqual(l["listing_ids"], ["B0C89W212V", "B0FQHSD9PR"])

    def test_aliexpress_variant(self):
        l = parse_online_trader("AliExpress(1005009307938451-12000048692422249) /")[0]
        self.assertEqual(l["listing_ids"], ["1005009307938451"])

    def test_word_boundaries(self):
        self.assertIsNone(platform_of("www.bottomless.se"))
        self.assertIsNone(platform_of("swishop.de"))
        self.assertEqual(platform_of("Wish"), "Wish")


class TestFields(unittest.TestCase):
    def test_iso_date(self):
        self.assertEqual(iso_date("25-11-2026"), "2026-11-25")
        self.assertEqual(iso_date("5/1/2026"), "2026-01-05")
        self.assertIsNone(iso_date(""))

    def test_measures(self):
        t = ("Type of economic operator taking notified measure(s): OtherCategory of measure(s): "
             "Removal of this product listing by the online marketplaceDate of entry into force: 17/04/2026"
             "Type of economic operator taking notified measure(s): OtherCategory of measure(s): "
             "Recall of the product from end usersDate of entry into force: 18/04/2026")
        self.assertEqual(parse_measures(t), [
            "Removal of this product listing by the online marketplace",
            "Recall of the product from end users"])

    def test_barcodes(self):
        self.assertEqual(parse_barcodes("8 435484 012345, 12345, 0123456789012"),
                         ["8435484012345", "0123456789012"])
        self.assertEqual(parse_barcodes(""), [])
        self.assertEqual(parse_barcodes("1234567890"), [])  # 10 dígitos: no es EAN/UPC


class TestReport(unittest.TestCase):
    def setUp(self):
        self.rep = parse_report((FIX / "report.xml").read_bytes())

    def test_header(self):
        self.assertEqual(self.rep["week"], "47")
        self.assertEqual(len(self.rep["alerts"]), 3)

    def test_alert(self):
        a = self.rep["alerts"][0]
        self.assertEqual(a["id"], "10119418")
        self.assertEqual(a["date"], "2026-11-25")
        self.assertEqual(a["barcodes"], ["8435484012345"])
        self.assertEqual([l["platform"] for l in a["listings"]], ["Amazon", "AliExpress"])
        self.assertTrue(a["has_pictures"])
        self.assertNotIn("pictures", a)

    def test_list(self):
        lst = parse_report_list((FIX / "list.xml").read_bytes())
        self.assertEqual(lst[0]["reference"], "Report-2026-47")
        self.assertIn("search=", lst[0]["url"])


class TestBuild(unittest.TestCase):
    def test_build_outputs(self):
        with tempfile.TemporaryDirectory() as d:
            out = pathlib.Path(d)
            s = build([FIX / "report.xml", FIX / "report.xml"], out)  # duplicado: se cuenta una vez
            self.assertEqual(s["alerts_total"], 3)
            self.assertEqual(s["alerts_with_listing"], 2)
            idx = json.loads((out / "index.json").read_text())
            self.assertEqual(idx["amazon:b0brz1ny47"], ["10119418"])
            self.assertEqual(idx["ean:8435484012345"], ["10119418"])
            plats = {p["platform"]: p for p in s["platforms"]}
            self.assertEqual(plats["Amazon"]["alerts"], 1)
            self.assertEqual(plats["Amazon"]["removed"], 1)
            self.assertEqual(plats["Temu"]["with_id"], 1)

    def test_platform_counted_once_per_alert(self):
        a = {"listings": [{"platform": "Amazon", "listing_ids": ["A"]},
                          {"platform": "Amazon", "listing_ids": []}],
             "risk_level": "Serious risk", "measures": [], "category": "Toys"}
        self.assertEqual(platform_stats([a])[0]["alerts"], 1)

    def test_index_empty(self):
        self.assertEqual(search_index([]), {})


class TestFetch(unittest.TestCase):
    def test_cache_and_refresh(self):
        calls = []
        lst = (FIX / "list.xml").read_bytes()

        def getter(url):
            calls.append(url)
            return lst if url == LIST_URL else b"<x/>"

        with tempfile.TemporaryDirectory() as d:
            raw = pathlib.Path(d)
            fetch_all(raw, weeks=3, refresh_recent=1, pause=0, getter=getter)
            self.assertEqual(len(calls), 4)  # lista + 3 informes
            calls.clear()
            fetch_all(raw, weeks=3, refresh_recent=1, pause=0, getter=getter)
            self.assertEqual(len(calls), 2)  # lista + el más reciente


if __name__ == "__main__":
    unittest.main()
