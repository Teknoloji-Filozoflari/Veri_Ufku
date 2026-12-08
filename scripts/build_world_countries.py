"""Natural Earth 110m ülke sınırlarından paketli, küçük dünya sınır dosyasını üretir.

Kaynak: Natural Earth (kamu malı) ne_110m_admin_0_countries.geojson.
Kullanım: python scripts/build_world_countries.py KAYNAK.geojson
Çıktı: src/veri_ufku/assets/world_countries.json (WGS84 / OGC:CRS84 WKT, 2 ondalık).
"""

import json
import sys
from pathlib import Path

import shapely

OUT = (
    Path(__file__).resolve().parents[1]
    / "src"
    / "veri_ufku"
    / "assets"
    / "world_countries.json"
)
FIELDS = ("NAME", "NAME_LONG", "FORMAL_EN", "ABBREV", "NAME_TR", "NAME_EN")


def main(source):
    data = json.loads(Path(source).read_text(encoding="utf-8"))
    countries = []
    for feature in data["features"]:
        p = feature["properties"]
        iso3 = (
            p.get("ISO_A3_EH")
            if p.get("ISO_A3_EH") not in (None, "-99")
            else p.get("ADM0_A3")
        )
        if (
            not iso3 or iso3 == "ATA"
        ):  # Antarktika harita okunurluğunu bozar; veride beklenmez.
            continue
        geometry = shapely.simplify(
            shapely.from_geojson(json.dumps(feature["geometry"])), 0.05
        )
        names = list(dict.fromkeys(p[f] for f in FIELDS if p.get(f)))
        countries.append(
            dict(
                iso3=iso3,
                iso2=p.get("ISO_A2_EH")
                if p.get("ISO_A2_EH") not in (None, "-99")
                else None,
                name=p["NAME_EN"] or p["NAME"],
                name_tr=p.get("NAME_TR") or p["NAME"],
                names=names,
                wkt=shapely.to_wkt(geometry, rounding_precision=2),
            )
        )
    countries.sort(key=lambda c: c["iso3"])
    payload = dict(
        version=1,
        crs="OGC:CRS84",
        source="Natural Earth 110m Admin 0 Countries (kamu malı, naturalearthdata.com)",
        scale="1:110 milyon; küçük adalar ve dar sınırlar sadeleştirilmiştir",
        countries=countries,
    )
    OUT.write_text(
        json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
    )
    print(len(countries), "ülke", OUT.stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main(sys.argv[1])
