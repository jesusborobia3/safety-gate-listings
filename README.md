# safety-gate-listings

Find out whether something you bought on an online marketplace (Amazon, AliExpress, Temu, Shein, eBay…) later got an EU **Safety Gate** alert.

Safety Gate is the EU rapid alert system for dangerous non-food products. Its weekly XML reports include an `onlineTrader` field with the marketplace and, often, the listing ID (ASIN, AliExpress item ID…). This project normalizes those reports into a small JSON index that a static website (and later a Firefox extension) can search locally. Nothing is sent to a server.

## Status

Piece 1 of the plan: download, parse and normalize. No website yet.

```
python3 run.py            # downloads the last 26 weekly reports (cached in data/raw/)
python3 run.py --no-fetch # rebuilds from the cache
python3 -m unittest discover -s tests -t .
```

Outputs in `data/out/`:

- `alerts.json`: alerts that mention a marketplace, with platform, listing IDs, barcodes (EAN/UPC), risk and measures.
- `index.json`: search keys (`amazon:b0…`, `aliexpress:1005…`, `ean:843…`) mapped to alert IDs.
- `stats.json`: alerts notified per platform.

No dependencies, Python 3.10+.

## Caveats

- The number of alerts per platform reflects where authorities looked and what they notified. It does not say one platform is more dangerous than another.
- Many alerts have no listing ID, and clones of the same product are sold under other IDs. The barcode helps, but a "no match" does not mean the product is safe.
- Product photos are not copied; each alert links to its official page.

## Data source and licence

Data: [Safety Gate](https://ec.europa.eu/safety-gate-alerts/), European Commission, reused under [CC BY 4.0](https://commission.europa.eu/legal-notice_en). The data is normalized by this project (platform names unified, IDs and barcodes extracted); the official alert page is always the reference.

Code: MIT.
