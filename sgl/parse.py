"""Convierte un informe semanal XML de Safety Gate en registros normalizados."""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET

from .marketplace import parse_online_trader, parse_sold_online

_MEASURE_RE = re.compile(
    r"Category of measure\(s\):\s*(.*?)(?=Date of entry into force|Type of economic operator|$)",
    re.S,
)
_DIGITS = re.compile(r"\d{8,14}")


def _t(node, tag: str) -> str:
    el = node.find(tag)
    if el is None or el.text is None:
        return ""
    return " ".join(el.text.split())


def iso_date(d: str) -> str | None:
    """'25-11-2026' o '25/11/2026' -> '2026-11-25'."""
    m = re.match(r"(\d{1,2})[-/](\d{1,2})[-/](\d{4})", d or "")
    if not m:
        return None
    dd, mm, yy = m.groups()
    return f"{yy}-{int(mm):02d}-{int(dd):02d}"


def parse_measures(text: str) -> list[str]:
    out = []
    for m in _MEASURE_RE.findall(text or ""):
        m = m.strip().rstrip(".")
        if m and m not in out:
            out.append(m)
    return out


def parse_barcodes(text: str) -> list[str]:
    """EAN/UPC: secuencias de 8 a 14 dígitos (se ignoran los espacios internos)."""
    if not text:
        return []
    out = []
    for part in re.split(r"[,;/|\n]+", text):
        compact = re.sub(r"[\s.-]", "", part)
        for m in _DIGITS.findall(compact):
            if len(m) in (8, 12, 13, 14) and m not in out:
                out.append(m)
    return out


def alert_id(reference: str) -> str | None:
    m = re.search(r"alertDetail/(\d+)", reference or "")
    return m.group(1) if m else None


def parse_report(xml_bytes: bytes) -> dict:
    root = ET.fromstring(xml_bytes)
    report = {
        "year": _t(root, "report_year"),
        "week": _t(root, "report_week"),
        "date": iso_date(_t(root, "report_date")),
        "alerts": [],
    }
    for n in root.findall("notifications"):
        ref = _t(n, "reference")
        report["alerts"].append({
            "id": alert_id(ref),
            "case": _t(n, "caseNumber"),
            "date": iso_date(_t(n, "publicationDate")),
            "url": ref,
            "category": _t(n, "category"),
            "product": _t(n, "product"),
            "brand": _t(n, "brand"),
            "name": _t(n, "name"),
            "model": _t(n, "type_numberOfModel"),
            "barcodes": parse_barcodes(_t(n, "barcode")),
            "risk_type": _t(n, "riskType"),
            "risk_level": _t(n, "level"),
            "danger": _t(n, "danger"),
            "measures": parse_measures(_t(n, "measures")),
            "country": _t(n, "notifyingCountry"),
            "origin": _t(n, "countryOfOrigin"),
            "listings": (parse_online_trader(_t(n, "onlineTrader"))
                         or parse_sold_online(_t(n, "description"))),
            # Las fotos no se copian (pueden ser de terceros): solo se cuenta.
            "has_pictures": n.find("pictures/picture") is not None,
        })
    return report


def parse_report_list(xml_bytes: bytes) -> list[dict]:
    root = ET.fromstring(xml_bytes)
    out = []
    for w in root.findall("weeklyReport"):
        out.append({
            "reference": _t(w, "reference"),
            "date": iso_date(_t(w, "publicationDate")),
            "year": _t(w, "year"),
            "week": _t(w, "week"),
            "url": (w.findtext("URL") or "").strip(),
        })
    return out
