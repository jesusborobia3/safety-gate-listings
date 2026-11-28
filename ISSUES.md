# Good first issues

Open each one with the label `good first issue`.

## 1. Recognise listing URLs from Kaufland, Fruugo and Cdiscount

`URL_PATTERNS` in `sgl/assets/search.js` reads the listing ID from Amazon, AliExpress, eBay, Temu,
Shein, Etsy, Allegro and Bol.com URLs. Kaufland (18 alerts, 1 with an ID), Fruugo (19, 8 with an ID)
and Cdiscount are already recognised as platforms in `sgl/marketplace.py`, but a pasted URL from them
falls back to text search. Add their URL patterns and a test in `tests/search.test.js` with a real URL shape.

## 2. Translate the search page

The site is in English only. Most users are in the EU. Add Spanish, German or French strings to
`sgl/assets/index.html` (a small dictionary chosen from `navigator.language` is enough; no framework).

## 3. Filter the ranking by category

`stats.json` already has `top_categories` per platform. Add a per-category table (toys, electrical
appliances, childcare articles) to `ranking.html`, built in `sgl/site.py`, with a test in `tests/test_site.py`.

## 4. Unify more names in "Other marketplaces"

Run `python3 run.py --no-fetch` and look at the listings with platform `Other` in `data/out/alerts.json`.
If a shop name appears 5+ times, add it to `PLATFORMS` in `sgl/marketplace.py` (mind the order:
the first keyword found wins) with a test in `tests/test_sgl.py`.

## 5. CSV download

Some journalists and consumer groups will want a spreadsheet. Write `site/data/alerts.csv` from the
same rows as `search.json` (one row per listing, official URL included) and link it from `ranking.html`.
