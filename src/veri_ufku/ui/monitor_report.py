"""Readable monitoring results and the usual recipe built from two chosen tables."""

import json
from datetime import UTC, date, datetime, time, timedelta

from veri_ufku.storage.project_model import ProjectError
from veri_ufku.ui.explanations import brief, ratio

NUMBER_TYPES = ("int", "uint", "float", "decimal")
TEXT_TYPES = ("string", "utf8", "bool")
STATUS = {
    "insufficient_n": "satır sayısı yetmedi",
    "type_mismatch": "iki tabloda türü farklı",
    "unsupported_categorical_type": "bu tür karşılaştırılamıyor",
    "missing_mapped_column": "tablolardan birinde yok",
    "column_unavailable": "tablolardan birinde yok",
}
METRICS = {
    "mae": "Ortalama hata (MAE)",
    "rmse": "Tipik hata (RMSE)",
    "accuracy": "Doğruluk",
    "log_loss": "Log kaybı",
    "brier_multiclass_sum": "Brier puanı",
}
ROLES = {"champion": "Kullandığın model", "challenger": "Aday model"}


def kind(column):
    dtype = str(column.get("type") or column.get("dtype") or "").lower()
    if dtype.startswith(NUMBER_TYPES):
        return "numeric"
    if dtype.startswith(TEXT_TYPES):
        return "categorical"
    return ""


def day(text, name):
    try:
        return date.fromisoformat(text.strip())
    except ValueError:
        raise ProjectError(
            f"“{name}” okunamadı. Yıl-ay-gün yaz, örneğin 2026-03-31."
        ) from None


def recipe(reference, window, start, end, model=None, limit=32):
    """The usual comparison: every column that both tables hold under the same name."""
    if reference["version_id"] == window["version_id"]:
        raise ProjectError("Eski ve yeni veri için iki ayrı tablo seç.")
    first, last = (
        day(start, "Yeni veri ne zaman başlıyor?"),
        day(end, "Yeni veri ne zaman bitiyor?"),
    )
    if last < first:
        raise ProjectError("Bitiş tarihi başlangıçtan önce olamaz.")
    begin = datetime.combine(first, time(), UTC)
    finish = datetime.combine(last, time(), UTC) + timedelta(days=1)
    old = {c["name"]: c for c in reference["import_metadata"]["columns"]}
    new = {c["name"]: c for c in window["import_metadata"]["columns"]}
    shared = [
        n for n in old if n in new and kind(old[n]) and kind(old[n]) == kind(new[n])
    ]
    if not shared:
        raise ProjectError(
            "İki tabloda aynı adı ve türü taşıyan sütun yok. Sütun adlarını eşitle."
        )
    value = dict(
        reference=reference["version_id"],
        window=window["version_id"],
        features=[
            dict(
                reference=old[n]["id"],
                window=new[n]["id"],
                kind=kind(old[n]),
                continuous=False,
            )
            for n in shared[:limit]
        ],
        window_start=begin.isoformat(),
        window_end=finish.isoformat(),
        as_of=finish.isoformat(),
        # The default limit is one unit of the source; it says nothing for prices or ages.
        wasserstein_threshold=1e12,
    )
    if model:
        names = [f["name"] for f in model["card"]["features"]]
        absent = [n for n in names if n not in old or n not in new]
        if absent:
            raise ProjectError(
                "Modelin kullandığı sütunlar iki tabloda da olmalı. Eksik: "
                + ", ".join(absent[:5])
                + "."
            )
        value["champion"] = model["record_id"]
        for key, table in (("reference_mapping", old), ("window_mapping", new)):
            value[key] = {
                f["id"]: table[f["name"]]["id"] for f in model["card"]["features"]
            }
    return json.dumps(value, ensure_ascii=False, indent=2)


def change(entry):
    """What one distribution comparison says about one column."""
    if entry.get("status") != "measured":
        return STATUS.get(entry.get("status"), "birimi ya da ölçüm türü farklı")
    psi = entry["psi"]
    if entry["alarm"]:
        return "belirgin değişti"
    return "az değişti" if psi >= 0.1 else "benzer"


def table(report, names):
    """Column by column: what changed, how strongly, how much is missing."""
    rows = []
    for feature in report.get("features", []):
        entry, quality = feature["distribution"], feature["quality"]
        lost = "—"
        if "window_missing_rate" in quality:
            lost = (
                f"{ratio(quality['reference_missing_rate'])} → "
                f"{ratio(quality['window_missing_rate'])}"
            )
        rows.append(
            [
                names.get(feature["window"], names.get(feature["reference"], "Sütun")),
                change(entry),
                brief(entry["psi"]) if "psi" in entry else "—",
                lost,
            ]
        )
    return rows


def model_rows(report, labels):
    rows, notes = [], []
    if not report["models"]:
        notes.append(
            "Model seçilmedi: yalnız veri karşılaştırıldı. Başarı ve kalibrasyon ölçülmedi."
        )
    drift = {d["role"]: d["distribution"] for d in report["prediction_drift"]}
    for item in report["models"]:
        role = ROLES.get(item["role"], "Model")
        rows.append([role, labels.get(item["record_id"], "Kayıtlı model")])
        if item["role"] in drift:
            rows.append([f"{role}: tahminler", change(drift[item["role"]])])
        seen = item["window_evaluation"]
        if seen.get("metrics"):
            for key, value in seen["metrics"].items():
                rows.append([f"{role}: {METRICS.get(key, key)}", brief(value)])
        else:
            rows.append([f"{role}: başarı", "ölçülemedi, gerçek sonuç yok ya da az"])
        delay = seen.get("label_delay")
        if delay:
            rows.append(
                [
                    f"{role}: sonucu bilinen satır",
                    f"{delay['matched']} / {delay['total']}",
                ]
            )
        for moved in item["performance_changes"]:
            name = METRICS.get(moved["metric"], moved["metric"])
            note = " (uyarı)" if moved["alarm"] else ""
            rows.append([f"{role}: {name} farkı", brief(moved["delta"]) + note])
        if item["calibration_change"]:
            moved = item["calibration_change"]
            note = " (uyarı)" if moved["alarm"] else ""
            rows.append([f"{role}: olasılık kayması", brief(moved["delta"]) + note])
    shadow = report["shadow"]
    if shadow.get("n"):
        rows.append(
            [
                "İki modelin tahmin farkı",
                brief(shadow["mean_absolute_prediction_difference"]),
            ]
        )
    return rows, notes


def summary(report, names, labels):
    if not report.get("run_id"):
        return {}
    features = report["features"]
    moved = [f for f in features if f["distribution"].get("alarm")]
    empty = [f for f in features if f["quality"].get("alarm")]
    spec = report["spec"]
    rows = [
        ["Eski veri", f"{report['reference']['n']} satır"],
        ["Yeni veri", f"{report['window']['n']} satır"],
        ["Belirgin değişen sütun", f"{len(moved)} / {len(features)}"],
        ["Boş hücresi çok sütun", str(len(empty))],
    ]
    if report["window"]["excluded_by_window"]:
        rows.append(
            [
                "Tarih aralığı dışında kalan",
                f"{report['window']['excluded_by_window']} satır",
            ]
        )
    for side, title in (("reference", "Eski veri"), ("window", "Yeni veri")):
        broken = report["data_quality"][side].get("error_violations")
        if broken is not None:
            rows.append([f"{title}: veri kuralına uymayan", str(broken)])
    extra, notes = model_rows(report, labels)
    inventory = report.get("schema_inventory", {})
    for key, text in (
        ("added_names", "Yalnız yeni tabloda olan sütunlar"),
        ("missing_names", "Yalnız eski tabloda olan sütunlar"),
    ):
        if inventory.get(key):
            rows.append([text, ", ".join(inventory[key][:8])])
    notes += [
        f"Değişim puanı (PSI) {brief(spec['psi_threshold'])} ve üstündeyse sütun belirgin değişmiş sayılır.",
        "Değişen veri, modelin kötüleştiğini tek başına göstermez; gerçek sonuçlarla kontrol et.",
        "Model kendiliğinden yeniden eğitilmez ve değiştirilmez.",
    ]
    return dict(
        headline="Yeni veri eskisine benziyor."
        if not moved
        else f"{len(moved)} sütun eskisine göre belirgin değişti.",
        rows=rows + extra,
        notes=notes,
    )
