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
    text = name[:1].upper() + name[1:]
    return f"{text} ({detail})" if detail else text
