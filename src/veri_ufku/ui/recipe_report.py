"""Recipe steps and table comparison in plain words; ids stay in the saved report."""

from veri_ufku.operations.labels import operation_label
from veri_ufku.operations.types import dtype_of

STATUS = {
    "succeeded": "Tamam",
    "failed": "Durdu",
    "blocked": "Çalışmadı",
}
CHANGES = {
    "same": "Değişmedi",
    "renamed": "Adı değişti",
    "type_changed": "Türü değişti",
    "removed/unmapped": "Yeni tabloda yok",
    "added/unmapped": "Yeni sütun",
}
METRICS = {
    "mae": "Ortalama hata (MAE)",
    "rmse": "Büyük hataları öne çıkaran ortalama hata (RMSE)",
    "accuracy": "Doğru tahmin oranı",
}


def type_name(value):
    try:
        t = dtype_of(value)
    except (ValueError, TypeError, KeyError, AttributeError):
        return "başka tür"
    if t.is_numeric():
        return "sayı"
    if t.is_temporal():
        return "tarih"
    return {"String": "metin", "Boolean": "evet/hayır"}.get(str(t), "başka tür")


def number(value):
    if value is None:
        return "yok"
    try:
        return f"{float(value):.6g}".replace(".", ",")
    except (TypeError, ValueError):
        return str(value)


def share(value):
    return "%" + number(round(100 * value, 1)) if value is not None else "yok"


def step_name(position, spec):
    return f"{position}. {operation_label(spec)}"


def steps(items):
    rows = []
    for s in items:
        i, name = s.get("impact") or {}, operation_label(dict(kind=s["kind"]))
        if s["status"] == "blocked":
            text = ""  # The reason is shown once, above the list.
        elif s.get("error"):
            text = s["error"]
        elif i:
            parts = [f"{i['before_rows']} satırdan {i['after_rows']} satır kaldı"]
            if i.get("before_rows") == i.get("after_rows"):
                parts = [f"{i['after_rows']} satır"]
            if i.get("changed_cells"):
                parts.append(f"{i['changed_cells']} hücre değişti")
            if i.get("new_nulls"):
                parts.append(f"{i['new_nulls']} yeni boş değer")
            text = ", ".join(parts)
        else:
            text = ""
        state = STATUS.get(s["status"], "")
        rows.append([f"{s['index']}. {name}", state + (": " + text if text else "")])
    return rows


def describe(value):
    """One line for a column: gaps first, then the middle or the commonest values."""
    if not value:
        return "Bu tabloda yok"
    text = f"{share(value.get('missing_rate'))} boş"
    if value.get("mean") is not None:
        return (
            text
            + f", ortalama {number(value['mean'])}, ortanca {number(value['median'])}, "
            + f"{number(value['min'])} ile {number(value['max'])} arası"
        )
    if value.get("categories"):
        top = ", ".join(
            f"{c['value']} {share(c['rate'])}" for c in value["categories"][:3]
        )
        return text + f", {value['distinct']} farklı değer; en sık: {top}"
    return text


def change(value, tables):
    if value.get("schema") == "DatasetChange/v1":
        rows = []
        for c in value["columns"]:
            name = c["name"]
            if c.get("new_name") and c["new_name"] != name:
                name += " → " + c["new_name"]
            rows.append(
                [
                    name,
                    CHANGES.get(c["schema_change"], ""),
                    describe(c["before"]),
                    describe(c["after"]),
                ]
            )
        changed = sum(c["schema_change"] != "same" for c in value["columns"])
        return dict(
            headline=f"{len(rows)} sütun karşılaştırıldı; {changed} sütunun adı, türü ya da varlığı değişti."
            if changed
            else f"{len(rows)} sütun karşılaştırıldı; sütunların adı ve türü aynı.",
            table=rows,
            headers=["Sütun", "Durum", "Eski tabloda", "Yeni tabloda"],
            rows=[
                ["Eski tablo", tables.get(value["old_version"], "Projedeki tablo")],
                ["Yeni tablo", tables.get(value["new_version"], "Projedeki tablo")],
            ],
            notes=[
                "Bu yalnız bir betimleme; farkın rastlantı olup olmadığını söylemez. "
                "Dağılımın değişmesi modelin bozulduğu anlamına gelmez."
            ],
        )
    if value.get("schema") == "DelayedPerformance/v1":
        metrics = value["metrics"] or {}
        rows = [
            [METRICS.get(k, k), share(v) if k == "accuracy" else number(v)]
            for k, v in metrics.items()
        ] + [
            ["Karşılaştırılan satır", str(value["scored"])],
            ["Değeri eksik olduğu için atlanan", str(value["invalid"])],
            ["Gerçek sonucu bulunamayan tahmin", str(value["unmatched_predictions"])],
            ["Tahmini olmayan satır", str(value["unmatched_targets"])],
        ]
        return dict(
            headline=f"{value['scored']} tahmin gerçek sonuçla karşılaştırıldı."
            if metrics
            else "Karşılaştırılacak gerçek sonuç bulunamadı.",
            table=[],
            headers=[],
            rows=rows,
            notes=[
                "Bu, yeni gelen veriyle yapılmış bir ölçümdür; son sınav puanı değildir."
            ],
        )
    return {}
