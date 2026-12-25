"""Turkish names for recorded operations, for the notebook, report and notices.

Ekranda ve raporda ham işlem kodu ("fill", "dedup") yerine okunur ad gösterilir.
"""

KIND_NAMES = {
    "fill": "boş değer doldurma",
    "ordered_fill": "sıralı doldurma",
    "outlier": "uç değer işleme",
    "missing_rows": "boş satır çıkarma",
    "missing_columns": "boş sütun çıkarma",
    "dedup": "tekrar silme",
    "trim": "metin kırpma",
    "map_categories": "kategori eşleme",
    "convert": "tür dönüştürme",
    "encode_categories": "kategoriyi sayıya çevirme",
    "rename": "sütun adlandırma",
    "drop": "sütun çıkarma",
    "filter": "satır süzme",
    "sort": "sıralama",
    "join": "tablo birleştirme",
    "geo_join": "konuma göre birleştirme",
    "append": "tablo ekleme",
    "aggregate": "gruplayıp özetleme",
    "pivot": "geniş tabloya çevirme",
    "unpivot": "uzun tabloya çevirme",
    "explode": "liste açma",
    "roles": "sütun rolleri",
    "computed": "yeni sütun",
    "date_parts": "tarih parçalama",
    "text_split": "metin bölme",
    "text_combine": "metin birleştirme",
    "window": "pencere hesabı",
    "entity_merge": "kayıt eşleştirme",
    "module.type_modules.text_normalize": "metin sadeleştirme",
}

FILL_METHODS = {
    "constant": "sabit değer",
    "mean": "ortalama",
    "median": "medyan",
    "mode": "en sık değer",
}

OUTLIER_ACTIONS = {"mark": "işaretle", "filter": "çıkar"}


def kind_name(kind):
    """Lower-case Turkish name of an operation kind; unknown kinds keep their code."""
    return KIND_NAMES.get(kind or "", kind or "hazırlama işlemi")


def operation_label(spec):
    """Capitalised name with the main choice, e.g. "Boş değer doldurma (medyan)"."""
    spec = spec or {}
    kind = spec.get("kind") or ""
    parameters = spec.get("parameters") or {}
    name = kind_name(kind)
    detail = ""
    if kind == "fill":
        detail = FILL_METHODS.get(parameters.get("method") or "", "")
    elif kind == "outlier":
        detail = OUTLIER_ACTIONS.get(parameters.get("action") or "", "")
    elif kind == "dedup":
        detail = {"first": "ilk kayıt tutuldu", "last": "son kayıt tutuldu"}.get(
            parameters.get("keep") or "", ""
        )
    elif kind == "ordered_fill":
        detail = {"forward": "ileri", "backward": "geri"}.get(
            parameters.get("direction") or "", ""
        )
    elif kind == "encode_categories":
        detail = {"indicators": "0/1 sütunları", "codes": "sıra numarası"}.get(
            parameters.get("method") or "", ""
        )
    text = name[:1].upper() + name[1:]
    return f"{text} ({detail})" if detail else text


def version_label(state, version, index):
    """ "Sürüm 2 · Boş değer doldurma (medyan)" for the version history."""
    made = next(
        (
            o
            for o in state["operations"]
            if o.get("output_version_id") == version["version_id"]
        ),
        None,
    )
    if made and (made.get("spec") or {}).get("kind"):
        name = operation_label(made["spec"])
    elif version.get("parent_version_ids"):
        name = "Veri ayarı değişikliği"
    else:
        name = "Ham veri"
    return f"Sürüm {index + 1} · {name}"
