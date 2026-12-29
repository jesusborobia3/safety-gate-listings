"""Genera la web estática en `site/`: buscador (index.html) y ranking."""
from __future__ import annotations

from collections import Counter, defaultdict
import csv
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


ALERT_URL = "https://ec.europa.eu/safety-gate-alerts/screen/webReport/alertDetail/"


def short_text(text: str | None, limit: int) -> str:
    """Recorta en un espacio y añade «…»; el texto completo está en la alerta oficial."""
    t = " ".join((text or "").split())
    if len(t) <= limit:
        return t
    return t[:limit].rsplit(" ", 1)[0].rstrip(",;:") + "…"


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
        rec = {
            "d": a["date"], "c": a["category"], "pr": a["product"],
            "b": a["brand"], "n": a["name"], "m": a["model"],
            "r": a["risk_type"], "rl": a["risk_level"],
            "dg": short_text(a["danger"], 160),
            "me": [SHORT_MEASURES.get(m, m) for m in a["measures"]],
            "co": a["country"], "l": listings, "e": a["barcodes"],
        }
        # La URL oficial se rehace en el navegador a partir del ID numérico.
        if not (a["id"] and a["url"] == ALERT_URL + a["id"]):
            rec["u"] = a["url"]
        out_alerts[aid] = rec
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


CSV_COLUMNS = (
    "alert_id", "date", "category", "product", "brand", "name", "model",
    "risk_type", "risk_level", "country", "platform", "listing_ids", "shop",
    "official_url",
)


def _csv_cell(value: str | None) -> str:
    """Keep spreadsheet imports from interpreting source text as formulas."""
    if value is None:
        return ""
    if value.startswith(("\t", "\r", "\n")) or value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def write_alerts_csv(data: dict, path: pathlib.Path) -> None:
    """Export one row per listing in the browser's search data."""
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(CSV_COLUMNS)
        for alert_id, alert in data["alerts"].items():
            for listing in alert["l"]:
                row = (
                    alert_id, alert["d"], alert["c"], alert["pr"], alert["b"],
                    alert["n"], alert["m"], alert["r"], alert["rl"], alert["co"],
                    listing["p"], "; ".join(listing["ids"]), listing["shop"],
                    alert.get("u", ALERT_URL + alert_id),
                )
                writer.writerow(map(_csv_cell, row))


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


def category_table(alerts: list[dict]) -> str:
    # top_categories solo incluye las tres categorías principales de cada plataforma.
    categories = ("Toys", "Electrical appliances and equipment", "Childcare articles and children's equipment")
    counts = defaultdict(Counter)
    for alert in alerts:
        if alert["category"] in categories:
            for platform in {listing["platform"] for listing in alert["listings"]} - {")"}:
                counts[platform][alert["category"]] += 1

    head = "".join(f"<th>{html.escape(c)}</th>" for c in categories)
    rows = []
    for platform in sorted(counts, key=lambda p: (-sum(counts[p].values()), p)):
        name = "Own web shops (not a marketplace)" if platform == "Other" else platform
        cells = "".join(f"<td class=n>{counts[platform][c]}</td>" for c in categories)
        rows.append(f"<tr><td>{html.escape(name)}</td>{cells}</tr>")
    return (f"<table><thead><tr><th>Platform</th>{head}</tr></thead>"
            f"<tbody>{''.join(rows)}</tbody></table>")


COLOURS = ["#0b5cad", "#d9480f", "#2b8a3e", "#862e9c", "#c2255c", "#1098ad", "#868e96"]


def monthly_svg(monthly: dict, width: int = 760, height: int = 300) -> str:
    """Gráfica de líneas por plataforma, sin JavaScript ni dependencias."""
    months = monthly["months"]
    series = {k: v for k, v in monthly["series"].items() if k != "Own web shops"}
    if not months or not series:
        return ""
    left, right, top, bottom = 40, 150, 10, 40
    w, h = width - left - right, height - top - bottom
    ymax = max(max(v) for v in series.values()) or 1
    step = 10 ** max(0, len(str(ymax)) - 1)
    ymax = ((ymax + step - 1) // step) * step
    def x(i): return left + (w * i / max(1, len(months) - 1))
    def y(v): return top + h - h * v / ymax
    out = [f'<svg viewBox="0 0 {width} {height}" role="img" class="chart" '
           f'aria-label="Safety Gate alerts per month and platform">']
    for t in range(0, ymax + 1, max(1, ymax // 4)):
        out.append(f'<line x1="{left}" x2="{left + w}" y1="{y(t):.1f}" y2="{y(t):.1f}" class="grid"/>'
                   f'<text x="{left - 6}" y="{y(t) + 4:.1f}" text-anchor="end">{t}</text>')
    for i, m in enumerate(months):
        if i % 3 == 0 or i == len(months) - 1:
            out.append(f'<text x="{x(i):.1f}" y="{top + h + 18}" text-anchor="middle">{m}</text>')
    for n, (name, vals) in enumerate(series.items()):
        c = COLOURS[n % len(COLOURS)]
        pts = " ".join(f"{x(i):.1f},{y(v):.1f}" for i, v in enumerate(vals))
        out.append(f'<polyline points="{pts}" fill="none" stroke="{c}" stroke-width="2">'
                   f'<title>{html.escape(name)}</title></polyline>')
        ly = top + 14 + n * 18
        out.append(f'<rect x="{left + w + 12}" y="{ly - 9}" width="10" height="10" fill="{c}"/>'
                   f'<text x="{left + w + 26}" y="{ly}">{html.escape(name)}</text>')
    out.append("</svg>")
    return "".join(out)


def monthly_table(monthly: dict) -> str:
    names = list(monthly["series"])
    head = "".join(f"<th>{html.escape(n)}</th>" for n in names)
    rows = []
    for i, m in reversed(list(enumerate(monthly["months"]))):
        cells = "".join(f"<td class=n>{monthly['series'][n][i]}</td>" for n in names)
        rows.append(f"<tr><td>{m}</td><td class=n>{monthly['total'][i]}</td>{cells}</tr>")
    return (f"<table><thead><tr><th>Month</th><th>Alerts</th>{head}</tr></thead>"
            f"<tbody>{''.join(rows)}</tbody></table>")


def render(alerts: list[dict], stats: dict, site_dir: pathlib.Path) -> None:
    site_dir.mkdir(parents=True, exist_ok=True)
    (site_dir / "data").mkdir(exist_ok=True)
    data = site_data(alerts, stats["date_from"], stats["date_to"])
    (site_dir / "data" / "search.json").write_text(
        json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    write_alerts_csv(data, site_dir / "data" / "alerts.csv")
    for f in ("search.js", "style.css"):
        shutil.copy(ASSETS / f, site_dir / f)
    subs = {
        "{{DATE_FROM}}": stats["date_from"] or "?",
        "{{DATE_TO}}": stats["date_to"] or "?",
        "{{TOTAL}}": str(stats["alerts_total"]),
        "{{WITH_LISTING}}": str(stats["alerts_with_listing"]),
        "{{WITH_ID}}": str(stats["alerts_with_listing_id"]),
        "{{WITH_EAN}}": str(stats["alerts_with_ean"]),
        "{{CATEGORY_TABLE}}": category_table(alerts),
        "{{RANKING_ROWS}}": ranking_rows(stats),
        "{{MONTHLY_SVG}}": monthly_svg(stats.get("monthly") or {"months": [], "series": {}}),
        "{{MONTHLY_TABLE}}": monthly_table(stats["monthly"]) if stats.get("monthly") else "",
        "{{FROM_DESCRIPTION}}": str(stats.get("from_description", 0)),
        "{{SOURCE}}": SOURCE, "{{LICENCE}}": LICENCE, "{{REPO}}": REPO,
    }
    for page in ("index.html", "ranking.html"):
        text = (ASSETS / page).read_text()
        for k, v in subs.items():
            text = text.replace(k, v)
        (site_dir / page).write_text(text)
