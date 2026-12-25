"""Map metadata and map operations in plain words; the raw record stays behind a checkbox."""

SHAPES = {
    "Point": "nokta",
    "MultiPoint": "nokta grubu",
    "LineString": "çizgi",
    "MultiLineString": "çizgi grubu",
    "LinearRing": "kapalı çizgi",
    "Polygon": "alan",
    "MultiPolygon": "alan grubu",
    "GeometryCollection": "karışık şekil",
}
SYSTEMS = {
    "EPSG:4326": "Enlem ve boylam (derece)",
    "OGC:CRS84": "Enlem ve boylam (derece)",
    "EPSG:3857": "İnternet haritaları (Web Mercator)",
    **{
        f"EPSG:326{zone}": f"UTM {zone}. dilim (metre)"
        for zone in ("35", "36", "37", "38")
    },
}


def number(value, digits=4):
    text = f"{float(value):,.{digits}f}".rstrip("0").rstrip(".")
    return text.replace(",", " ").replace(".", ",").replace(" ", ".")


def system_name(code):
    """“UTM 35. dilim (metre), EPSG:32635”; a long custom definition is not shown."""
    code = str(code or "")
    if code in SYSTEMS:
        return f"{SYSTEMS[code]}, {code}"
    return (
        code if code and len(code) < 40 else "Özel tanım" if code else "Belirtilmemiş"
    )


def common(meta):
    rows = [["Koordinat sistemi", system_name(meta.get("authority"))]]
    types = meta.get("geometry_types") or {}
    if types:
        rows.append(
            [
                "Şekiller",
                ", ".join(f"{n} {SHAPES.get(k, k)}" for k, n in types.items()),
            ]
        )
    extent = meta.get("extent")
    if extent:
        west, south, east, north = (number(v) for v in extent)
        rows.append(
            ["Kapladığı yer", f"yatay {west} – {east}, dikey {south} – {north}"]
        )
    return rows


def shape_notes(meta):
    notes = []
    if not meta.get("authority"):
        notes.append(
            "Dosya hangi koordinat sistemini kullandığını yazmıyor. Biliyorsan aşağıdan seç."
        )
    if meta.get("invalid_count"):
        notes.append(
            f"{meta['invalid_count']} şekil bozuk (örneğin kenarları kesişiyor). "
            "Aktardıktan sonra “Bozuk şekilleri onar” işlemini kullan."
        )
    if meta.get("empty_count"):
        notes.append(f"{meta['empty_count']} satırda şekil yok.")
    return notes


def source_report(meta):
    if not meta:
        return {}
    rows = common(meta)
    if meta.get("raster"):
        rows += [
            [
                "Görüntü",
                f"{meta['width']} × {meta['height']} hücre, {meta['bands']} katman",
            ],
            [
                "Aktarılacak bölge",
                "sütun {}, satır {}; {} × {} hücre".format(*meta["window"]),
            ],
        ]
    elif meta.get("feature_count") is not None:
        rows.append(["Satır", number(meta["feature_count"], 0)])
    return dict(headline="Harita dosyası okundu.", rows=rows, notes=shape_notes(meta))


def operation_report(result):
    d = result.get("diagnostics") or {}
    meta = d.get("geospatial")
    if not meta:
        return {}
    kind = (result.get("spec") or {}).get("kind", "")
    rows, notes = [], []
    if d.get("transformation"):
        rows.append(["İşlem", "Koordinatlar yeni sisteme çevrildi"])
    if d.get("repair"):
        rows.append(["Değişen şekil", str(d["repair"]["changed"])])
        notes.append("Onarım bir şekli ikiye bölebilir ya da türünü değiştirebilir.")
    if d.get("buffer"):
        rows.append(["Çevre uzaklığı", number(d["buffer"]["distance_m"]) + " m"])
    if kind == "geo_area":
        rows.append(["Birim", "metrekare"])
    if kind == "geo_distance":
        rows.append(["Birim", "metre, kuş uçuşu"])
    if d.get("clip"):
        rows.append(["Sınırın dışında kalıp çıkan satır", str(d["clip"]["removed"])])
    if d.get("matching"):
        m = d["matching"]
        rows += [
            ["Eşleşme", str(m["matches"])],
            ["Eşleşmeyen satır", str(m["unmatched"])],
            ["Birden çok eşi olan satır", str(m["multiple"])],
        ]
    if d.get("spatial_validation"):
        v = d["spatial_validation"]
        rows += [
            ["Bölge", str(len(v["block_to_fold"]))],
            ["Parça", str(len(v["folds"]))],
        ]
        notes.append(
            "Model sayfasında grup sütunu olarak bu yeni sütunu seç. Yan yana duran "
            "bölgeler yine birbirine benzeyebilir."
        )
    if d.get("moran"):
        rows += moran_rows(d["moran"])
        notes.append(moran_note(d["moran"]))
        notes.append("Bu ölçüm bir neden göstermez; komşuluk seçimi sonucu değiştirir.")
    return dict(
        headline="Önizleme hazır; veri henüz değişmedi.",
        rows=rows + common(meta),
        notes=notes + shape_notes(meta),
    )


def moran_rows(m):
    rows = [
        ["Moran I", number(m["I"])],
        ["Rastgele dağılımda beklenen", number(m["expected"])],
    ]
    if m.get("p_two_sided") is not None:
        rows.append(["p değeri", number(m["p_two_sided"])])
    return rows


def moran_note(m):
    p = m.get("p_two_sided")
    if p is None:
        return "Karıştırma sayısı 0 olduğu için p değeri hesaplanmadı."
    if p >= 0.05:
        return "Yakın yerlerin benzediğine ya da ayrıştığına dair yeterli kanıt yok."
    if m["I"] > m["expected"]:
        return "Yakın yerlerin değerleri birbirine benziyor."
    return "Yakın yerlerin değerleri birbirinden farklı."
