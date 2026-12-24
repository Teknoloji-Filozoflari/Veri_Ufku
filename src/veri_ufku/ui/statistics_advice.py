"""Recommendation card from a finished preflight or analysis. No invented counts."""

from veri_ufku.statistics.recommendation import build

FIELDS = (
    "ready",
    "question",
    "structure",
    "suggestion",
    "rationale",
    "assumption",
    "selection",
    "violations",
    "recommended_methods",
    "dependence",
    "selection_record",
    "schema",
)


# Seçilen testin ne sorduğu, tek cümleyle.
TESTS = {
    "welch_t": "Welch t-testi. İki grubun ortalamasını karşılaştırır.",
    "mann_whitney": "Mann-Whitney U. Ortalamayı değil, değerlerin sırasını karşılaştırır; uç değerlerden az etkilenir.",
    "paired_t": "Eşleştirilmiş t-testi. Aynı kişilerin önce ve sonra değerlerinin ortalama farkına bakar.",
    "wilcoxon": "Wilcoxon testi. Aynı kişilerin önce ve sonra değerlerini sıralayarak karşılaştırır.",
    "anova": "ANOVA. Grupların ortalamasını karşılaştırır; gruplarda yayılımın benzer olmasını bekler.",
    "welch_anova": "Welch ANOVA. Grupların ortalamasını karşılaştırır; yayılımların eşit olması gerekmez.",
    "kruskal": "Kruskal-Wallis. Ortalamayı değil, değerlerin sırasını karşılaştırır; uç değerlerden az etkilenir.",
    "chi2": "Ki-kare testi. İki kategorinin birbirinden bağımsız olup olmadığına bakar.",
    "fisher": "Fisher kesin testi. İki satırlı ve iki sütunlu küçük tablolar için uygundur.",
    "pearson": "Pearson korelasyonu. İki ölçümün düz bir çizgi boyunca birlikte değişip değişmediğine bakar.",
    "spearman": "Spearman korelasyonu. Biri artarken öteki de artıyor mu diye sıralamaya bakar; uç değerlerden az etkilenir.",
}
WATCH = {
    "independence_not_confirmed": "Her satırın ayrı bir kayıt olduğunu onaylamadın. Aynı kişi birden çok kez ölçüldüyse sonuç yanıltır.",
    "dependence_unclear": "Aynı kişinin birden çok kez ölçülüp ölçülmediği bilinmiyor. Uygulama bunu veriden anlayamaz.",
    "dependence_claimed_independent_path": "Aynı kayıtların tekrar ölçüldüğünü söyledin. Önce ve sonra karşılaştırması seç.",
    "small_sample": "Gruplardan birinde 30'dan az satır var. Sonuç birkaç satırla değişebilir.",
    "sparse_expected_cells": "Tablonun bazı hücrelerinde çok az satır var. Az satıra uygun hesap kullanılır.",
    "multiple_comparisons_uncorrected": "Birden çok grup çifti karşılaştırıldı ama düzeltme seçilmedi. Rastlantıyla fark bulma olasılığı artar.",
    "skewed_center_choice": "Değerler bir uca yığılmış. Ortalama, birkaç büyük değerden etkilenir; sıraya bakan test daha güvenli olabilir.",
}


def _rows(count):
    return f"{count:,}".replace(",", ".")


def _structure(result, spec):
    path = spec.get("path")
    groups = [
        (str(g.get("label")), g.get("n"))
        for g in (result.get("normality") or {}).get("groups") or []
        if isinstance(g, dict) and isinstance(g.get("n"), int)
    ]
    if path in ("independent", "groups") and len(groups) > 1:
        head = "İki grup" if len(groups) == 2 else f"{len(groups)} grup"
        if len(groups) > 6:
            return f"{head} var."
        parts = ", ".join(f"{label}: {_rows(n)} satır" for label, n in groups)
        return f"{head} var. {parts}."
    if path == "categorical":
        expected = result.get("expected")
        if isinstance(expected, list) and expected and isinstance(expected[0], list):
            return f"İki kategori {len(expected)} satırlı, {len(expected[0])} sütunlu bir tablo oluşturuyor."
    if path == "numeric":
        return "İki sayı sütunu birlikte inceleniyor."
    if path == "paired":
        return "Aynı kayıtların iki ölçümü karşılaştırılıyor."
    return ""


def _plain(result, record):
    """Ekranda görünen kısa anlatım. Kaydın kendisi değişmez."""
    if not isinstance(result, dict) or not record.get("ready"):
        return {"structure": "", "suggestion": "", "watch": []}
    spec = result.get("spec") or {}
    watch = []
    for item in record.get("violations") or []:
        code = item.get("code")
        if code == "dependence_unclear" and spec.get("independent"):
            continue  # "Her satır ayrı bir kayıt" anahtarı bu soruyu zaten yanıtlar.
        text = WATCH.get(code)
        if text and text not in watch:
            watch.append(text)
    skewed = [
        str(g.get("label"))
        for g in (result.get("normality") or {}).get("groups") or []
        if isinstance(g, dict)
        and isinstance((g.get("shapiro") or {}).get("p_value"), float)
        and g["shapiro"]["p_value"] < 0.05
    ]
    if skewed:
        names = ", ".join(skewed[:4]) + ("…" if len(skewed) > 4 else "")
        watch.append(f"Değerler çan eğrisine (normal dağılım) uymuyor: {names}.")
    return {
        "structure": _structure(result, spec),
        "suggestion": TESTS.get(spec.get("method"), ""),
        "watch": watch,
    }


def statistics_advice(result):
    """Plain-language card. Independence is recorded, never tested here."""
    record = result.get("recommendation") if isinstance(result, dict) else None
    if not isinstance(record, dict) or not record.get("ready"):
        record = build(result)
    return {field: record.get(field) for field in FIELDS} | {
        "plain": _plain(result, record)
    }
