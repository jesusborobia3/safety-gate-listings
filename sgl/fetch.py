"""Descarga la lista de informes semanales y los informes, con caché en disco.

Sin dependencias. Un informe ya descargado no se vuelve a pedir (los informes
publicados no cambian), salvo los de las últimas 2 semanas.
"""
from __future__ import annotations

import pathlib
import time
import urllib.request

from .parse import parse_report_list

LIST_URL = "https://ec.europa.eu/safety-gate-alerts/api/download/weeklyReport/list/xml/en"
UA = "safety-gate-listings/0.1 (+https://github.com/jesusborobia3/safety-gate-listings)"


def get(url: str, timeout: int = 60) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def fetch_all(raw_dir: pathlib.Path, weeks: int = 104, refresh_recent: int = 2,
              pause: float = 1.0, getter=get) -> list[pathlib.Path]:
    raw_dir.mkdir(parents=True, exist_ok=True)
    reports = parse_report_list(getter(LIST_URL))
    reports.sort(key=lambda r: r["date"] or "", reverse=True)
    paths = []
    for i, rep in enumerate(reports[:weeks]):
        path = raw_dir / f"{rep['reference']}.xml"
        if not path.exists() or i < refresh_recent:
            path.write_bytes(getter(rep["url"]))
            time.sleep(pause)
        paths.append(path)
    return paths
