"""Gerekçeli model aday listesi — fit yok; seçim kullanıcıya aittir."""

from __future__ import annotations


def suggest_candidates(
    purpose: str, *, has_group: bool = False, has_time: bool = False
):
    """Hedef/soru türüne göre aday yöntemler (status=aday; otomatik fit yok)."""
    purpose = (purpose or "").strip().lower()
    structure = (
        "group_time"
        if has_group and has_time
        else "group"
        if has_group
        else "time"
        if has_time
        else "independent"
    )
    structure_note = {
        "independent": "Bağımsız kayıt varsayımı; stratified sınıf oranını koruyabilir.",
        "group": "Aynı kişi/cihaz bütün ayrılır; grup içi sızıntı engellenir.",
        "time": "Geçmiş→gelecek ayrımı; ufuk eğitim sonunda arındırılır.",
        "group_time": "Grup ve zaman birlikte; çakışan aralıklar aynı tarafta kalır.",
    }[structure]

    if purpose == "regression":
        methods = [
            _candidate(
                "baseline",
                "Başlangıç referansı (ortalama/medyan)",
                "Ucuz merkez; her aday bunun üstüne ek değer göstermeli.",
                "Hedef ölçeği veya dağılımı değişkense tek başına yetersiz kalır.",
                "Sayısal hedef; özellik gerekmez.",
                ["mae", "rmse", "r2"],
            ),
            _candidate(
                "linear",
                "Doğrusal (OLS)",
                "Özelliklerin doğrusal katkısı yorumlanabilir; az parametre.",
                "Güçlü doğrusal olmayan ilişkide zayıf kalır; çok ortak özellikte kararsız.",
                "Sayıları ölçeklemek iyi olur; doldurma yalnız eğitim satırlarından öğrenilir.",
                ["mae", "rmse", "r2"],
            ),
            _candidate(
                "ridge",
                "Ridge (düzenlileştirilmiş doğrusal)",
                "Çok özellikte katsayıları küçültür; gürültüye daha dayanıklı.",
                "Seyrek özellik seçimi gerekirse Lasso/ElasticNet ayrı yolda.",
                "Sayılar ölçeklenir; düzenleme gücünü sen seçersin.",
                ["mae", "rmse", "r2"],
            ),
            _candidate(
                "forest",
                "RandomForest",
                "Doğrusal olmayan ve etkileşimli ilişkiler için sınırlı ağaçlar.",
                "Çok pahalı; küçük n veya yorum zorunluluğunda uygun olmayabilir.",
                "Ağaçlarda ölçekleme genelde gerekmez; doldurma yalnız eğitim satırlarından öğrenilir.",
                ["mae", "rmse", "r2"],
            ),
        ]
        starter = "baseline"
        plan = "eğitim, doğrulama ve bir kez açılan son sınav (test) kısmı"
    elif purpose == "classification":
        methods = [
            _candidate(
                "baseline",
                "Başlangıç referansı (öncül / en sık sınıf)",
                "Sınıf dengesizliğinde accuracy tuzağını gösterir.",
                "Azınlık sınıfını bulmak asıl hedefse tek başına yetersiz.",
                "Hedef kategorik; özellik gerekmez.",
                ["f1", "precision", "recall", "roc_auc"],
            ),
            _candidate(
                "logistic",
                "LogisticRegression",
                "Doğrusal karar sınırı; olasılık çıktısı; düzenlileştirme ile kararlı.",
                "Doğrusal ayrılamayan desenlerde zayıf; scaling önerilir.",
                "Kategoriler sütunlara açılır; doldurma yalnız eğitim satırlarından öğrenilir.",
                ["f1", "precision", "recall", "roc_auc"],
            ),
            _candidate(
                "forest",
                "RandomForest",
                "Doğrusal olmayan kararlar ve etkileşimler için.",
                "Olasılık kalibrasyonu bu yolda garanti değil; pahalı olabilir.",
                "Kategoriler sayıya çevrilir; bunu yalnız eğitim satırlarından öğrenir.",
                ["f1", "precision", "recall", "roc_auc"],
            ),
        ]
        starter = "baseline"
        plan = "kategori oranlarını koruyan eğitim, doğrulama ve bir kez açılan son sınav (test) kısmı"
    elif purpose in ("clustering", "anomaly"):
        methods = [
            _candidate(
                purpose,
                "Keşif / etiketsiz yol",
                "Hedef yok; benzerlik veya sıra dışı kayıt aranır.",
                "Supervised metrik ve final test bu yolda uygulanmaz.",
                "Hazırlık planı sonrası ilgili etiketsiz panele geçin.",
                ["silhouette"] if purpose == "clustering" else ["decision_score"],
            )
        ]
        starter = purpose
        plan = "tahmin edilecek sütun yok; veriyi bölmek gerekmez"
    else:
        methods = []
        starter = ""
        plan = "Önce ne yapmak istediğini seç."

    return {
        "purpose": purpose or "",
        "status": "aday",
        "applied": False,
        "auto_fit": False,
        "selected_method": None,
        "starter_model": starter,
        "split_plan": plan,
        "structure": structure,
        "structure_note": structure_note,
        "structure_preserved": True,
        "test_policy": "Final test yalnız açık kullanıcı onayıyla bir kez; ayar seçiminde kullanılmaz.",
        "leakage_policy": "Doldurma, ölçekleme ve kodlama yalnız eğitim satırlarından öğrenilir.",
        "candidates": methods,
        "disclaimer": (
            "Bunlar denenebilecek yöntemlerdir; en iyisi denenince belli olur. "
            "Sen seçmeden model eğitilmez."
        ),
    }


def _candidate(method_id, label, why, when_not, prep, metrics):
    return {
        "id": method_id,
        "label": label,
        "status": "aday",
        "why_suitable": why,
        "when_not_suitable": when_not,
        "preparation_needed": prep,
        "metrics": list(metrics),
        "selected": False,
        "fitted": False,
    }
