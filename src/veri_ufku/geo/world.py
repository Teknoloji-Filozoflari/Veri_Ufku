"""Paketli dünya ülke sınırları ve ülke adı eşleme (çevrimdışı, ağ yok)."""

import json
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

ASSET = Path(__file__).resolve().parents[1] / "assets" / "world_countries.json"

# Veri setlerinde sık görülen yazımlar; anahtar normalleştirilmiş, değer ISO3.
ALIASES = {
    "usa": "USA",
    "us": "USA",
    "united states": "USA",
    "united states of america": "USA",
    "amerika birlesik devletleri": "USA",
    "uk": "GBR",
    "great britain": "GBR",
    "england": "GBR",
    "united kingdom": "GBR",
    "russia": "RUS",
    "russian federation": "RUS",
    "iran": "IRN",
    "iran islamic republic of": "IRN",
    "south korea": "KOR",
    "korea republic of": "KOR",
    "republic of korea": "KOR",
    "north korea": "PRK",
    "korea democratic people s republic of": "PRK",
    "democratic people s republic of korea": "PRK",
    "czech republic": "CZE",
    "czechia": "CZE",
    "turkey": "TUR",
    "turkiye": "TUR",
    "ivory coast": "CIV",
    "cote d ivoire": "CIV",
    "swaziland": "SWZ",
    "eswatini": "SWZ",
    "burma": "MMR",
    "myanmar": "MMR",
    "macedonia": "MKD",
    "north macedonia": "MKD",
    "cape verde": "CPV",
    "vietnam": "VNM",
    "viet nam": "VNM",
    "laos": "LAO",
    "syria": "SYR",
    "tanzania": "TZA",
    "bolivia": "BOL",
    "venezuela": "VEN",
    "moldova": "MDA",
    "brunei": "BRN",
    "palestine": "PSE",
    "congo kinshasa": "COD",
    "democratic republic of the congo": "COD",
    "congo brazzaville": "COG",
    "republic of the congo": "COG",
    "east timor": "TLS",
    "timor leste": "TLS",
    "the gambia": "GMB",
    "the bahamas": "BHS",
    "uae": "ARE",
    "holland": "NLD",
    "the netherlands": "NLD",
}


def normalize(value):
    text = unicodedata.normalize("NFKD", str(value)).replace("ı", "i")
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]+", " ", text.casefold()).strip()


@lru_cache(maxsize=1)
def countries():
    payload = json.loads(ASSET.read_text(encoding="utf-8"))
    return payload["countries"], payload


@lru_cache(maxsize=1)
def index():
    items, _ = countries()
    keys = {}
    for item in items:
        for name in (*item["names"], item["name_tr"], item["iso3"], item["iso2"]):
            if name:
                keys.setdefault(normalize(name), item["iso3"])
    for alias, iso3 in ALIASES.items():
        keys.setdefault(alias, iso3)
    return keys


def match(values):
    """Ülke adı/ISO kodu değerlerini ISO3'e eşler; eşleşmeyenleri sayıyla döndürür.

    Dönüş: (her değer için ISO3 veya None, eşleşmeyen değer → satır sayısı).
    """
    keys = index()
    cache, unmatched, out = {}, {}, []
    for v in values:
        if v is None:
            out.append(None)
            unmatched["(eksik)"] = unmatched.get("(eksik)", 0) + 1
            continue
        if v not in cache:
            cache[v] = keys.get(normalize(v))
        iso3 = cache[v]
        out.append(iso3)
        if iso3 is None:
            unmatched[str(v)] = unmatched.get(str(v), 0) + 1
    return out, unmatched
