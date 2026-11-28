"""Une los informes en `alerts.json`, un índice de búsqueda y estadísticas."""
from __future__ import annotations

import collections
import json
import pathlib

from .parse import parse_report
from . import site

REMOVAL = "Removal of this product listing by the online marketplace"


def load_alerts(paths) -> list[dict]:
    by_id: dict[str, dict] = {}
    for p in paths:
        rep = parse_report(pathlib.Path(p).read_bytes())
        for a in rep["alerts"]:
            key = a["id"] or a["case"]
            by_id[key] = a  # una alerta repetida en un addendum se queda una vez
    return sorted(by_id.values(), key=lambda a: (a["date"] or "", a["id"] or ""), reverse=True)


def search_index(alerts: list[dict]) -> dict[str, list[str]]:
    """Clave -> IDs de alerta. Claves: 'amazon:B0...', 'ean:8435...'."""
    idx: dict[str, list[str]] = collections.defaultdict(list)
    for a in alerts:
        for l in a["listings"]:
            for lid in l["listing_ids"]:
                idx[f"{l['platform'].lower()}:{lid.lower()}"].append(a["id"])
        for ean in a["barcodes"]:
            idx[f"ean:{ean}"].append(a["id"])
    return {k: sorted(set(v)) for k, v in sorted(idx.items())}


def platform_stats(alerts: list[dict]) -> list[dict]:
    """Alertas notificadas por plataforma (no mide lo peligrosa que es)."""
    stats: dict[str, dict] = {}
    for a in alerts:
        seen = set()
        for l in a["listings"]:
            p = l["platform"]
            if p in seen:
                continue
            seen.add(p)
            s = stats.setdefault(p, {"platform": p, "alerts": 0, "with_id": 0,
                                     "serious": 0, "removed": 0,
                                     "categories": collections.Counter()})
            s["alerts"] += 1
            if any(x["listing_ids"] for x in a["listings"] if x["platform"] == p):
                s["with_id"] += 1
            if a["risk_level"].lower().startswith("serious"):
                s["serious"] += 1
            if REMOVAL in a["measures"]:
                s["removed"] += 1
            s["categories"][a["category"] or "?"] += 1
    out = []
    for s in sorted(stats.values(), key=lambda s: -s["alerts"]):
        s = dict(s)
        s["top_categories"] = s.pop("categories").most_common(3)
        out.append(s)
    return out


def build(paths, out_dir: pathlib.Path, site_dir: pathlib.Path | None = None) -> dict:
    alerts = load_alerts(paths)
    out_dir.mkdir(parents=True, exist_ok=True)
    with_listing = [a for a in alerts if a["listings"]]
    (out_dir / "alerts.json").write_text(json.dumps(with_listing, ensure_ascii=False, indent=1))
    (out_dir / "index.json").write_text(json.dumps(search_index(with_listing), ensure_ascii=False))
    stats = {
        "alerts_total": len(alerts),
        "alerts_with_listing": len(with_listing),
        "alerts_with_listing_id": sum(1 for a in with_listing if any(l["listing_ids"] for l in a["listings"])),
        "alerts_with_ean": sum(1 for a in alerts if a["barcodes"]),
        "date_from": min((a["date"] for a in alerts if a["date"]), default=None),
        "date_to": max((a["date"] for a in alerts if a["date"]), default=None),
        "platforms": platform_stats(with_listing),
        "monthly": monthly_stats(with_listing),
        "from_description": sum(1 for a in with_listing
                                if any(l.get("source") == "description" for l in a["listings"])),
    }
    (out_dir / "stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=1))
    if site_dir is not None:
        site.render(alerts, stats, site_dir)
    return stats


def monthly_stats(alerts: list[dict], top: int = 6) -> dict:
    """Alertas con marketplace por mes y plataforma (las `top` mayores y el resto).

    Una alerta que nombra dos plataformas cuenta una vez en cada una, y una
    vez en `total`. Las tiendas propias ("Other") no entran como plataforma.
    """
    months = sorted({a["date"][:7] for a in alerts if a.get("date") and a["listings"]})
    per: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    total: collections.Counter = collections.Counter()
    for a in alerts:
        if not a.get("date") or not a["listings"]:
            continue
        m = a["date"][:7]
        total[m] += 1
        for p in {l["platform"] for l in a["listings"]}:
            per[p][m] += 1
    ranked = sorted((p for p in per if p != "Other"), key=lambda p: (-sum(per[p].values()), p))
    series = {p: [per[p][m] for m in months] for p in ranked[:top]}
    rest = ranked[top:]
    series["Other marketplaces"] = [sum(per[p][m] for p in rest) for m in months]
    series["Own web shops"] = [per["Other"][m] for m in months]
    return {"months": months, "total": [total[m] for m in months], "series": series}
