"""Genera la web estática en `site/`: buscador (index.html) y ranking."""
from __future__ import annotations

import html
import json
import pathlib
import shutil

ASSETS = pathlib.Path(__file__).parent / "assets"
SOURCE = "https://ec.europa.eu/safety-gate-alerts/"
LICENCE = "https://commission.europa.eu/legal-notice_en"
REPO = "https://github.com/jesusborobia3/safety-gate-listings"

SHORT_MEASURES = {
    "Removal of this product listing by the online marketplace": "listing removed",
    "Withdrawal of the product from the market": "withdrawn",
    "Recall of the product from end users": "recall",
    "Warning consumers of the risks": "consumer warning",
    "Stop of sales": "sales stopped",
    "Import rejected at border": "rejected at border",
    "Destruction of the product": "destroyed",
}


def gtin14(code: str) -> str | None:
    """EAN-8, UPC-A, EAN-13 o GTIN-14 -> GTIN-14 (relleno con ceros)."""
    d = "".join(c for c in (code or "") if c.isdigit())
    if len(d) in (8, 12, 13, 14):
        return d.zfill(14)
    return None


def site_data(alerts: list[dict], date_from=None, date_to=None) -> dict:
    """Datos compactos para el buscador del navegador.

    `keys` mapea un token en minúsculas (ID de anuncio o GTIN-14) a IDs de
    alerta. El ID se guarda sin plataforma: si alguien pega solo el número,
    sale igual; la plataforma se enseña en el resultado.
    """
    out_alerts: dict[str, dict] = {}
    keys: dict[str, set] = {}
    for a in alerts:
        aid = a["id"] or a["case"]
        listings = [{"p": l["platform"], "ids": l["listing_ids"], "shop": l["shop"]}
                    for l in a["listings"] if l["platform"] != ")"]
        out_alerts[aid] = {
            "d": a["date"], "u": a["url"], "c": a["category"], "pr": a["product"],
            "b": a["brand"], "n": a["name"], "m": a["model"],
            "r": a["risk_type"], "rl": a["risk_level"],
            "dg": (a["danger"] or "")[:400],
            "me": [SHORT_MEASURES.get(m, m) for m in a["measures"]],
            "co": a["country"], "l": listings, "e": a["barcodes"],
        }
        for l in a["listings"]:
            for lid in l["listing_ids"]:
                keys.setdefault(lid.lower(), set()).add(aid)
        for code in a["barcodes"]:
            g = gtin14(code)
            if g:
                keys.setdefault(g, set()).add(aid)
    return {
        "date_from": date_from, "date_to": date_to,
        "alerts": out_alerts,
        "keys": {k: sorted(v) for k, v in sorted(keys.items())},
    }


def _pct(a: int, b: int) -> str:
    return f"{100 * a / b:.0f} %" if b else "–"


def ranking_rows(stats: dict) -> str:
    rows = []
    for p in stats["platforms"]:
        if p["platform"] in (")",):
            continue
        name = "Own web shops (not a marketplace)" if p["platform"] == "Other" else p["platform"]
        cats = ", ".join(f"{html.escape(c)} ({n})" for c, n in p["top_categories"])
        rows.append(
            f"<tr><td>{html.escape(name)}</td><td class=n>{p['alerts']}</td>"
            f"<td class=n>{_pct(p['with_id'], p['alerts'])}</td>"
            f"<td class=n>{_pct(p['serious'], p['alerts'])}</td>"
            f"<td class=n>{_pct(p['removed'], p['alerts'])}</td><td>{cats}</td></tr>")
    return "\n".join(rows)


def render(alerts: list[dict], stats: dict, site_dir: pathlib.Path) -> None:
    site_dir.mkdir(parents=True, exist_ok=True)
    (site_dir / "data").mkdir(exist_ok=True)
    data = site_data(alerts, stats["date_from"], stats["date_to"])
    (site_dir / "data" / "search.json").write_text(
        json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    for f in ("search.js", "style.css"):
        shutil.copy(ASSETS / f, site_dir / f)
    subs = {
        "{{DATE_FROM}}": stats["date_from"] or "?",
        "{{DATE_TO}}": stats["date_to"] or "?",
        "{{TOTAL}}": str(stats["alerts_total"]),
        "{{WITH_LISTING}}": str(stats["alerts_with_listing"]),
        "{{WITH_ID}}": str(stats["alerts_with_listing_id"]),
        "{{WITH_EAN}}": str(stats["alerts_with_ean"]),
        "{{RANKING_ROWS}}": ranking_rows(stats),
        "{{SOURCE}}": SOURCE, "{{LICENCE}}": LICENCE, "{{REPO}}": REPO,
    }
    for page in ("index.html", "ranking.html"):
        text = (ASSETS / page).read_text()
        for k, v in subs.items():
            text = text.replace(k, v)
        (site_dir / page).write_text(text)
