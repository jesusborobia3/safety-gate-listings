# Launch checklist

Target: public repo `safety-gate-listings` on the project's GitHub account, site on GitHub Pages
(`https://<account>.github.io/safety-gate-listings/`).

## Before the first push

- [x] `python3 run.py` downloads 104 weeks and builds `site/` (2024-11-13 to 2026-11-26, 8,833 alerts).
- [x] `python3 -m unittest discover -s tests -t .` green (Python and Node tests).
- [x] No product photos copied; every alert links to its official page; CC BY 4.0 credit in README and site footer.

## Publish

1. Create the empty public repo, push `main`.
2. Settings → Pages → Source: **GitHub Actions**.
3. Actions → "Weekly update" → Run workflow. The first run has no cache and downloads 104 reports
   (1 s pause, a few minutes). It commits `data/out` and `site/data` and publishes `site/`.
   If the push is rejected because the token lacks the *Workflows* permission, push without
   `.github/workflows/` and note it in the approvals file. Branch Pages only serves `/` or `/docs`,
   so until the workflow is in, publish a `gh-pages` branch with the contents of `site/` (no weekly update).
4. `curl -sI https://<account>.github.io/safety-gate-listings/` returns 200; `ranking.html` and
   `data/search.json` too. Search for `B0` + a known ASIN from `data/out/index.json` returns the alert.
5. Open the issues in `ISSUES.md` with the label `good first issue`.

## Repo settings

- Description: "Did something you bought on Amazon, AliExpress, Temu or Shein get an EU Safety Gate alert? Search by link, listing ID or barcode. Updated weekly."
- Topics: `safety-gate`, `product-safety`, `open-data`, `consumer-protection`, `marketplaces`, `eu`.
- Website: the Pages URL.

## Facts for posts (data to 2026-11-26)

- 8,833 Safety Gate alerts in 104 weekly reports (2024-11-13 to 2026-11-26).
- 2,562 name an online marketplace or web shop; 995 give at least one listing ID; 5,090 alerts have a barcode.
- Until May 2026 the marketplace only appears in the free-text description; 1,763 alerts were recovered that way.
- Alerts notified per platform (2 years): Amazon 854 (483 with an ASIN, 525 with "listing removed"),
  AliExpress 285, Shein 197, eBay 162, Temu 154, Wish 67, TikTok Shop 51 (none with an ID).
- Toys are the top category on Amazon (280), AliExpress (82), Shein (95) and Temu (69).
- Alerts that name a marketplace: 1,102 in 2025 and 1,377 in 2026 to 26 November. The rise may come
  from how alerts are written (the `onlineTrader` field exists since May 2026), not from more dangerous products.

Wording rule: "alerts notified that mention platform X", with dates and source. Never "the most
dangerous platform". A "no match" does not mean the product is safe.
