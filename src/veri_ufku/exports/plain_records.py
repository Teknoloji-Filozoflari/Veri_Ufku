"""Kayıtlardaki kısa kodların düz Türkçe karşılıkları.

Ekran, Defterim taslağı ve dışa aktarılan rapor aynı sözlüğü kullanır. Bu modül
arayüze bağlı değildir; rapor işçisi de içe aktarabilir.
"""

import re

NOTE_METHOD = "Not"

# --- Düz Türkçe gösterim ---------------------------------------------------
# Kayıtlar yöntem ve sonucu kısa kodlarla saklar ("box", "kapsam full", "n=891/891",
# "welch_t"). Ekranda ve Markdown taslağında bunlar düz Türkçe yazılır; saklanan kayıt
# değişmez.
CHART_KINDS = {
    "histogram": "histogram",
    "box": "kutu grafiği",
    "bar": "sütun grafiği",
    "line": "çizgi grafiği",
    "step": "basamaklı çizgi grafiği",
    "scatter": "dağılım grafiği",
    "correlation": "korelasyon ısı haritası",
    "missing": "eksik değer grafiği",
    "violin": "keman grafiği",
    "kde": "yoğunluk grafiği",
    "ecdf": "birikimli dağılım grafiği",
    "qq": "normallik grafiği",
    "pp": "normallik grafiği",
    "error-bar": "ortalama ve hata çubuğu",
    "ci-band": "ortalama ve güven bandı",
    "missing-pattern": "eksiklik deseni",
    "array-heatmap": "ısı haritası",
    "array-profile": "profil grafiği",
}
TEST_NAMES = {
    "welch_t": "Welch t testi",
    "paired_t": "eşleştirilmiş t testi",
    "mann_whitney": "Mann–Whitney U testi",
    "wilcoxon": "Wilcoxon işaretli sıra testi",
    "anova": "tek yönlü varyans analizi",
    "welch_anova": "Welch varyans analizi",
    "kruskal": "Kruskal–Wallis testi",
    "chi2": "ki-kare testi",
    "fisher": "Fisher kesin testi",
    "pearson": "Pearson korelasyonu",
    "spearman": "Spearman korelasyonu",
}
MODEL_NAMES = {
    "linear": "doğrusal model",
    "ridge": "Ridge modeli",
    "lasso": "Lasso modeli",
    "random_forest": "rastgele orman",
    "decision_tree": "karar ağacı",
    "logistic": "lojistik regresyon",
    "baseline": "basit karşılaştırma modeli",
    "naive_bayes": "Naive Bayes",
    "knn": "en yakın komşu",
    "svm": "destek vektör makinesi",
}
METRIC_NAMES = {
    "mae": "ortalama mutlak hata",
    "rmse": "kök ortalama kare hata",
    "mse": "ortalama kare hata",
    "r2": "R²",
    "f1": "F1",
    "accuracy": "doğruluk",
    "roc_auc": "AUC",
    "auc": "AUC",
}


def _decimal(value):
    return f"{value:.3g}".replace(".", ",")


def plain_method(method):
    """ "Grafik · box" → "Grafik · kutu grafiği"."""
    text = str(method or "")
    prefix = "Grafik · "
    if text.startswith(prefix):
        kind = text[len(prefix) :].strip()
        return prefix + CHART_KINDS.get(kind, "grafik") if kind else "Grafik"
    return text


def plain_result(stage, result):
    """Kısa kodlu sonuç satırını düz Türkçe cümleye çevirir."""
    text = str(result or "")
    if not text:
        return text
    parts = [part.strip() for part in text.split(" · ")]
    out = []
    for index, part in enumerate(parts):
        match = re.fullmatch(r"n=(\d+)/(\d+)", part)
        if match:
            used, total = int(match.group(1)), int(match.group(2))
            out.append(
                f"{used} gözlem" if used == total else f"{total} satırdan {used}'i"
            )
            continue
        match = re.fullmatch(r"n=(\d+)", part)
        if match:
            out.append(f"{match.group(1)} gözlem")
            continue
        match = re.fullmatch(r"kapsam (\w+)", part)
        if match:
            scope = {"full": "tüm veri", "filtered": "süzülmüş veri", "sample": "örnek"}
            out.append(scope.get(match.group(1), match.group(1)))
            continue
        match = re.fullmatch(r"p=([0-9.eE+-]+)", part)
        if match:
            value = float(match.group(1))
            out.append("p < 0,0001" if value < 0.0001 else f"p = {_decimal(value)}")
            continue
        match = re.fullmatch(r"etki=([0-9.eE+-]+)", part)
        if match:
            out.append(f"etki {_decimal(float(match.group(1)))}")
            continue
        match = re.fullmatch(r"ort_fark=([0-9.eE+-]+)", part)
        if match:
            out.append(f"ortalama farkı {_decimal(float(match.group(1)))}")
            continue
        match = re.fullmatch(r"cohen_d=([0-9.eE+-]+)", part)
        if match:
            out.append(f"Cohen d {_decimal(float(match.group(1)))}")
            continue
        match = re.fullmatch(r"([a-z0-9_]+)=([0-9.eE+-]+)", part)
        if match and stage == "model":
            name = METRIC_NAMES.get(match.group(1), match.group(1).replace("_", " "))
            out.append(f"{name} {_decimal(float(match.group(2)))}")
            continue
        if index == 0 and stage == "gorsellestir":
            out.append(CHART_KINDS.get(part, part))
            continue
        if index == 0 and stage == "istatistik":
            out.append(TEST_NAMES.get(part, part.replace("_", " ")))
            continue
        if index == 0 and stage == "model":
            out.append(MODEL_NAMES.get(part, part.replace("_", " ")))
            continue
        out.append(part)
    return " · ".join(out)
