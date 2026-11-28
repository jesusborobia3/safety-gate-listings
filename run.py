"""Uso: python3 run.py [--no-fetch] [--weeks 104]"""
import argparse
import pathlib

from sgl.build import build
from sgl.fetch import fetch_all

ROOT = pathlib.Path(__file__).parent

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-fetch", action="store_true", help="usa solo la caché data/raw")
    ap.add_argument("--weeks", type=int, default=104)
    args = ap.parse_args()
    raw = ROOT / "data" / "raw"
    if args.no_fetch:
        paths = sorted(raw.glob("*.xml"))
    else:
        paths = fetch_all(raw, weeks=args.weeks)
    s = build(paths, ROOT / "data" / "out", ROOT / "site")
    print(f"{s['alerts_total']} alertas ({s['date_from']} a {s['date_to']}), "
          f"{s['alerts_with_listing']} con marketplace, {s['alerts_with_listing_id']} con ID, "
          f"{s['alerts_with_ean']} con EAN")
    for p in s["platforms"][:15]:
        print(f"  {p['platform']:<14} {p['alerts']:>4}  con ID {p['with_id']:>4}  retirado {p['removed']:>4}")
