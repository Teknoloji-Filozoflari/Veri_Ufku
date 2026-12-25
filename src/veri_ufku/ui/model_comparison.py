"""Aday model karşılaştırma tablosu: sıralama, referansa göre fark ve gerekçe.

Yeni hesap yapmaz; baseline koşusunun kayıtlı geliştirme CV ortalamalarını sıralar
ve düz Türkçe bir gerekçe yazar. Test verisi seçimde kullanılmaz.
"""

from veri_ufku.modeling.family_contracts import FAMILY_NAMES

LABELS = {
    "baseline": "Başlangıç referansı",
    "linear": "Doğrusal model",
    "ridge": "Ridge (düzenlenmiş doğrusal)",
    "forest": "Rastgele orman",
    "logistic": "Lojistik regresyon",
    "tree": "Karar ağacı",
}
SMALL_GAIN = 0.05


def comparison_card(report):
    report = report or {}
    rows = report.get("comparison") or []
    if not rows or report.get("mode") == "final":
        return {}
    regression = "cv_mae" in rows[0]
    key = "cv_mae" if regression else "cv_f1"
    metric = (
        "ortalama mutlak hata (MAE), küçük olması iyi"
        if regression
        else "denge puanı (F1), büyük olması iyi"
    )
    lower_better = regression
    ordered = sorted(rows, key=lambda r: r[key], reverse=not lower_better)
    best_value, worst_value = ordered[0][key], ordered[-1][key]
    span = abs(worst_value - best_value) or 1.0
    selected = report.get("selected_model") or ordered[0]["model"]
    base = next((r[key] for r in rows if r["model"] == "baseline"), None)
    table = []
    for rank, row in enumerate(ordered, 1):
        gain = None
        if base not in (None, 0) and row["model"] != "baseline":
            gain = (
                (base - row[key]) / abs(base)
                if lower_better
                else (row[key] - base) / abs(base)
            )
        table.append(
            dict(
                model=row["model"],
                label=LABELS.get(row["model"])
                or FAMILY_NAMES.get(row["model"], row["model"]),
                value=row[key],
                rank=rank,
                selected=row["model"] == selected,
                is_baseline=row["model"] == "baseline",
                gain_vs_baseline=gain,
                bar=1.0 - abs(row[key] - best_value) / span * 0.8,
            )
        )
    return dict(
        metric=metric,
        unit=((report.get("regression") or {}).get("unit") or "") if regression else "",
        rows=table,
        verdict=_verdict(table, selected),
        rule="Seçim çapraz doğrulama ortalamasına göre yapılır; son test verisi kullanılmaz.",
    )


def _verdict(table, selected):
    chosen = next((r for r in table if r["selected"]), table[0])
    if len(table) == 1:
        return "Tek model var. Karşılaştırmak için başka modeller ekle."
    if chosen["is_baseline"]:
        return (
            "Hiçbir model basit referansı geçemedi. Model kurmadan önce veriyi ve sütunları "
            "gözden geçir."
        )
    gain = chosen["gain_vs_baseline"]
    if gain is None:
        return f"{chosen['label']} seçildi. Referans olmadığı için fark söylenemez."
    if gain <= 0:
        return (
            f"{chosen['label']} basit referansı geçemedi. Başka bir model dene ya da "
            "veriyi ve sütunları gözden geçir."
        )
    if gain < SMALL_GAIN:
        percent = f"{gain * 100:.1f}".replace(".", ",")
        return (
            f"{chosen['label']} referanstan yalnız %{percent} daha iyi. Fark küçük; "
            "daha basit bir modeli seçmek de mantıklı."
        )
    return f"{chosen['label']}, başlangıç referansından %{gain * 100:.0f} daha iyi."
