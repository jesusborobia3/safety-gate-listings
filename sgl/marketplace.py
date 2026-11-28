"""Interpreta el campo `onlineTrader` de Safety Gate.

Formato observado: segmentos `Nombre(contenido) /` seguidos, p. ej.
    'Amazon(B0BRZ1NY47) / AliExpress(1005009946201968) /'
    'Other(TEMU.com (unique identifier: 601100825958247)) /'
    'Other(www.bol.com) /'
El contenido puede llevar paréntesis anidados, así que se recorre a mano.
"""
from __future__ import annotations

import re

# Clave normalizada -> nombre para mostrar. El orden importa: se busca la
# primera palabra clave que aparezca en el texto.
PLATFORMS = [
    ("aliexpress", "AliExpress"),
    ("amazon", "Amazon"),
    ("ebay", "eBay"),
    ("temu", "Temu"),
    ("shein", "Shein"),
    ("wish", "Wish"),
    ("allegro", "Allegro"),
    ("etsy", "Etsy"),
    ("fruugo", "Fruugo"),
    ("kaufland", "Kaufland"),
    ("bol.com", "Bol.com"),
    ("bol", "Bol.com"),
    ("cdiscount", "Cdiscount"),
    ("joom", "Joom"),
    ("emag", "eMAG"),
    ("otto", "Otto"),
    ("tiktok", "TikTok Shop"),
    ("tik tok", "TikTok Shop"),
    ("fyndiq", "Fyndiq"),
    ("cdon", "CDON"),
    ("skroutz", "Skroutz"),
    ("wildberries", "Wildberries"),
    ("vinted", "Vinted"),
    ("lazada", "Lazada"),
    ("miravia", "Miravia"),
    ("manomano", "ManoMano"),
    ("rakuten", "Rakuten"),
    ("fnac", "Fnac"),
]

_ID_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{5,}")
_DOMAIN_RE = re.compile(r"(?:https?://)?(?:www\.)?([a-z0-9-]+(?:\.[a-z0-9-]+)+)", re.I)
_URL_ID_PATTERNS = [
    re.compile(r"/dp/([A-Z0-9]{10})"),                 # Amazon
    re.compile(r"/gp/product/([A-Z0-9]{10})"),         # Amazon
    re.compile(r"/item/(\d{8,})"),                     # AliExpress / eBay
    re.compile(r"/itm/(?:[^/]*/)?(\d{9,})"),           # eBay
    re.compile(r"goods_id=(\d{6,})"),                  # Temu
    re.compile(r"-g-(\d{6,})\.html"),                  # Temu
    re.compile(r"-p-(\d{6,})\.html"),                  # Shein
]
# Palabras que no son IDs aunque pasen la expresión regular.
_STOP = {"unique", "identifier", "listing", "product", "number", "https", "http"}


def split_segments(raw: str) -> list[tuple[str, str]]:
    """Devuelve [(nombre, contenido)] respetando paréntesis anidados."""
    out: list[tuple[str, str]] = []
    s = (raw or "").strip()
    i, n = 0, len(s)
    while i < n:
        while i < n and s[i] in " /\t\n)":  # ")" sueltos de más en el origen
            i += 1
        if i >= n:
            break
        j = s.find("(", i)
        if j == -1:
            name = s[i:].strip(" /")
            if name:
                out.append((name, ""))
            break
        name = s[i:j].strip()
        depth, k = 0, j
        while k < n:
            if s[k] == "(":
                depth += 1
            elif s[k] == ")":
                depth -= 1
                if depth == 0:
                    break
            k += 1
        content = s[j + 1:k].strip()
        out.append((name, content))
        i = k + 1
    return out


def platform_of(text: str) -> str | None:
    low = (text or "").lower()
    for key, label in PLATFORMS:
        if key == "bol":
            if re.search(r"\bbol\b", low):
                return label
            continue
        if key in ("otto", "wish", "etsy", "joom", "emag", "fnac"):
            if re.search(rf"\b{re.escape(key)}\b", low):
                return label
            continue
        if key in low:
            return label
    return None


def extract_ids(content: str) -> list[str]:
    """IDs de anuncio dentro del contenido (ASIN, IDs numéricos, etc.)."""
    if not content:
        return []
    ids: list[str] = []
    for pat in _URL_ID_PATTERNS:
        ids += pat.findall(content)
    if re.search(r"https?://|www\.", content, re.I):
        # Es una URL: solo valen los IDs reconocidos por patrón.
        return _dedupe(ids)
    cleaned = _DOMAIN_RE.sub(" ", content)
    for tok in _ID_RE.findall(cleaned):
        if tok.lower() in _STOP or not any(c.isdigit() for c in tok):
            continue
        ids.append(tok)
    return _dedupe(ids)


def shop_domain(content: str) -> str | None:
    m = _DOMAIN_RE.search(content or "")
    if not m:
        return None
    dom = m.group(1).lower()
    # Descarta cosas como "1005009-1200" que no son dominios.
    if not re.search(r"[a-z]", dom.split(".")[-1]):
        return None
    return dom


def _dedupe(items):
    seen, out = set(), []
    for x in items:
        x = x.strip(" -_")
        if x and x not in seen:
            seen.add(x)
            out.append(x)
    return out


def parse_online_trader(raw: str) -> list[dict]:
    """Lista de anuncios: {platform, listing_ids, shop, raw}.

    `platform` es el nombre normalizado ("Other" si es una tienda propia).
    """
    listings = []
    for name, content in split_segments(raw):
        if name.lower() == "other":
            plat = platform_of(content) or "Other"
        else:
            plat = platform_of(name) or name
        shop = None
        if plat == "Other":
            shop = shop_domain(content) or (content or None)
        ids = extract_ids(content)
        if plat == "Amazon":
            ids = [x.upper() for x in ids]
        elif plat == "AliExpress":
            # "1005009307938451-12000048692422249": producto-variante.
            ids = _dedupe([x.split("-")[0] for x in ids])
        listings.append({
            "platform": plat,
            "listing_ids": ids,
            "shop": shop,
            "raw": f"{name}({content})",
        })
    return listings
