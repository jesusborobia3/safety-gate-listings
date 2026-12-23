# safety-gate-listings

Find out whether something you bought on an online marketplace (Amazon, AliExpress, Temu, Shein, eBay…) later got an EU **Safety Gate** alert.

Safety Gate is the EU rapid alert system for dangerous non-food products. Its weekly XML reports include an `onlineTrader` field with the marketplace and, often, the listing ID (ASIN, AliExpress item ID…). This project normalizes those reports into a small JSON index that a static website (and later a Firefox extension) can search locally. Nothing is sent to a server.

## Status

Download, parse, normalize, a static website in `site/` and a monthly history (104 weeks, from November 2024). A GitHub Actions workflow (`.github/workflows/weekly.yml`) runs every Saturday: it restores the cached XML reports, fetches the new week, rebuilds, commits `data/out` and `site/data` and publishes `site/` to GitHub Pages.

Contributions: see `ISSUES.md` for small, self-contained tasks.

```
python3 run.py            # downloads the last 104 weekly reports (cached in data/raw/) and builds site/
python3 run.py --no-fetch # rebuilds from the cache
python3 -m unittest discover -s tests -t .   # Python tests (also runs the Node tests if node is installed)
node --test tests/search.test.js             # search logic only
python3 -m http.server -d site 8000          # preview at http://localhost:8000
```

Outputs in `data/out/`:

- `alerts.json`: alerts that mention a marketplace, with platform, listing IDs, barcodes (EAN/UPC), risk and measures.
- `index.json`: search keys (`amazon:b0…`, `aliexpress:1005…`, `ean:843…`) mapped to alert IDs.
- `stats.json`: alerts notified per platform and per month.

Until May 2026 the `onlineTrader` field came empty and the platform was only named in the description ("Product sold online, in particular via Amazon (ASIN: …)"). For those alerts the sentence is parsed instead (`parse_sold_online` in `sgl/marketplace.py`); the listing is marked `"source": "description"`.

The website (`site/`):

- `index.html`: paste a marketplace URL, a listing ID or a barcode. The ID is extracted from the URL in the browser (Amazon, AliExpress, eBay, Temu, Shein, Etsy, Allegro, Bol.com, Kaufland, Fruugo, Cdiscount) and looked up in `data/search.json` (all alerts, ~800 KB gzipped; the danger text is cut to 160 characters and the official URL is rebuilt from the alert ID). Barcodes are compared as GTIN-14, so EAN-8, UPC-A and EAN-13 all match. If no ID matches, it falls back to words in brand, name and model.
- `ranking.html`: alerts per platform with the share that give a listing ID, serious risk and listing removed, a monthly chart (inline SVG, no JavaScript) and table, plus the method.

No dependencies, Python 3.10+. Node 18+ only for the JS tests.

## Caveats

- The number of alerts per platform reflects where authorities looked and what they notified. It does not say one platform is more dangerous than another.
- Many alerts have no listing ID, and clones of the same product are sold under other IDs. The barcode helps, but a "no match" does not mean the product is safe.
- Product photos are not copied; each alert links to its official page.

## Data source and licence

Data: [Safety Gate](https://ec.europa.eu/safety-gate-alerts/), European Commission, reused under [CC BY 4.0](https://commission.europa.eu/legal-notice_en). The data is normalized by this project (platform names unified, IDs and barcodes extracted); the official alert page is always the reference.

Code: MIT.
