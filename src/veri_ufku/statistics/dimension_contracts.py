"""Explicit representation purpose and fold-local numeric selection contracts."""

import math

from veri_ufku.analytics.contracts import ViewSpec
from veri_ufku.storage.project_model import ProjectError

DIMENSION_LABELS = {
    "dimension_pca": "Sütunları birleştirip özetle (PCA)",
    "dimension_incremental_pca": "Büyük veriyi parça parça özetle (artımlı PCA)",
    "dimension_svd": "Çok sıfırlı veriyi özetle (kesilmiş SVD)",
    "dimension_nmf": "Eksi değeri olmayan veriyi parçalarına ayır (NMF)",
    "dimension_ica": "Karışmış kaynakları ayır (ICA)",
    "dimension_tsne": "Benzer kayıtları haritada göster (t-SNE)",
    "dimension_umap": "Benzer kayıtları haritada göster (UMAP, eklenti)",
    "dimension_variance": "Neredeyse hiç değişmeyen sütunları ele (varyans eşiği)",
    "dimension_model": "Modelin en çok kullandığı sütunları seç (katsayıya göre)",
    "dimension_univariate": "Hedefle tek tek ilişkisi güçlü sütunları seç (F puanı)",
    "dimension_rfe": "En zayıf sütunu ata ata ilerle (RFE)",
    "dimension_rfecv": "Sütun sayısını da veriden seç (RFECV)",
    "dimension_sequential": "Her adımda en yararlı sütunu ekle (sıralı seçim)",
}
DIMENSION_METHODS = tuple(DIMENSION_LABELS)
VISUAL = ("dimension_tsne", "dimension_umap")
SELECTORS = DIMENSION_METHODS[7:]
SUPERVISED = SELECTORS[1:]
REDUCERS = DIMENSION_METHODS[:5]
PLAN_FIELDS = {
    "purpose",
    "fit_scope",
    "target_kind",
    "scaling",
    "missing",
    "storage",
    "components",
    "variance_threshold",
    "folds",
    "inner_folds",
    "batch_size",
    "perplexity",
    "neighbors",
    "profile",
}


def validate(spec, columns, run=False):
    p = spec.dimension_plan
    if (
        spec.method not in DIMENSION_METHODS
        or not isinstance(p, dict)
        or set(p) != PLAN_FIELDS
    ):
        raise ProjectError("Yöntem seçimi eksik. Kartı yeniden açıp yöntemi seç.")
    if p["purpose"] not in ("model_input", "compression", "visual") or p[
        "fit_scope"
    ] != ("development" if p["purpose"] == "model_input" else "full"):
        raise ProjectError("Model girdisi hazırlarken yalnız eğitim kısmı kullanılır.")
    if (
        spec.method in VISUAL
        and p["purpose"] != "visual"
        or spec.method in SUPERVISED
        and p["purpose"] != "model_input"
    ):
        raise ProjectError(
            "t-SNE ve UMAP yalnız çizim içindir. Hedefe göre seçim ise model girdisi hazırlar."
        )
    if (
        not isinstance(spec.features, list)
        or not 2 <= len(spec.features) <= 20
        or any(not isinstance(v, str) for v in spec.features)
    ):
        raise ProjectError("2–20 sayısal sütun seç.")
    fields = spec.features + ([spec.y] if spec.y else [])
    ids = {c["id"] for c in columns}
    if (
        len(set(fields)) != len(fields)
        or not set(fields) <= ids
        or spec.x != spec.features[0]
    ):
        raise ProjectError("Tahmin edilecek sütun, seçtiğin sütunlar arasında olamaz.")
    if bool(spec.y) != (p["purpose"] == "model_input") or p["target_kind"] not in (
        "regression",
        "binary",
    ):
        raise ProjectError(
            "Model girdisi için tahmin edilecek sütunu seç. Keşifte hedef kullanılmaz."
        )
    if (
        p["scaling"] not in ("none", "standard", "standard_no_center")
        or p["missing"] not in ("reject", "mean")
        or p["storage"] not in ("dense", "csr")
    ):
        raise ProjectError("Ölçekleme ya da eksik değer ayarı geçersiz.")
    if p["storage"] == "csr" and (
        spec.method not in ("dimension_svd", "dimension_nmf")
        or p["scaling"] == "standard"
    ):
        raise ProjectError(
            "Seyrek tablo ayarı yalnız SVD ve NMF ile, ortalama çıkarılmadan kullanılır."
        )
    if spec.method == "dimension_nmf" and p["scaling"] == "standard":
        raise ProjectError(
            "Parçalara ayırma (NMF) negatif değerle çalışmaz. Ölçeklemede ortalamayı çıkarma."
        )
    if (
        type(p["components"]) is not int
        or not (1 if spec.method in SELECTORS else 2)
        <= p["components"]
        <= len(spec.features)
        or spec.method in VISUAL
        and p["components"] != 2
    ):
        raise ProjectError(
            "Bileşen sayısı sütun sayısından fazla olamaz; çizim yöntemlerinde 2 olmalı."
        )
    if spec.method in SELECTORS and (
        len(spec.features) > 10 or p["storage"] != "dense"
    ):
        raise ProjectError("Sütun seçme yöntemleri en fazla 10 sütunla çalışır.")
    if (
        type(p["variance_threshold"]) not in (float, int)
        or not math.isfinite(p["variance_threshold"])
        or not 0 <= p["variance_threshold"] <= 1e6
    ):
        raise ProjectError("Değişkenlik eşiği 0 ile 1.000.000 arasında olmalı.")
    for key, lo, hi in (
        ("folds", 2, 5),
        ("inner_folds", 2, 3),
        ("batch_size", 10, 1000),
    ):
        if type(p[key]) is not int or not lo <= p[key] <= hi:
            raise ProjectError("Parça ya da parti sayısı geçersiz.")
    if (
        type(spec.seed) is not int
        or not 0 <= spec.seed < 2**32
        or type(spec.max_iterations) is not int
        or not 300 <= spec.max_iterations <= 1000
    ):
        raise ProjectError("Yineleme sayısı 300–1.000 arasında olmalı.")
    if (
        type(p["perplexity"]) not in (float, int)
        or not math.isfinite(p["perplexity"])
        or not 2 <= p["perplexity"] <= 50
        or type(p["neighbors"]) is not int
        or not 3 <= p["neighbors"] <= 50
    ):
        raise ProjectError(
            "Komşu sayısı geçersiz: t-SNE için 2–50, UMAP için 3–50 yaz."
        )
    profile = p["profile"]
    if (
        not isinstance(profile, list)
        or len(profile) != len(spec.features)
        or any(
            type(v) not in (float, int) or not math.isfinite(v) or abs(v) > 1e12
            for v in profile
        )
    ):
        raise ProjectError("Yeni satır için her sütuna geçerli bir sayı yaz.")
    for key in ("question", "observation_unit"):
        v = getattr(spec, key)
        if not isinstance(v, str) or not v.strip() or len(v) > 1000:
            raise ProjectError(
                "Araştırma sorusunu ve bir satırın neyi gösterdiğini yaz."
            )
    if (
        spec.scope != "full"
        or ViewSpec.from_dict(spec.view).filters
        or spec.precision != "reject"
        or spec.missing_policy != "reject"
    ):
        raise ProjectError("Bu analiz tüm satırlarla çalışır. Tablo filtresini kaldır.")
    if spec.weight_type != "none" or any(
        (
            spec.group,
            spec.key,
            spec.weight,
            spec.strata,
            spec.psu,
            spec.offset,
            spec.cluster,
            spec.exposure,
            spec.interactions,
            spec.random_slopes,
            spec.within,
            spec.time_column,
            spec.survival_plan,
            spec.causal_plan,
            spec.bayes_plan,
            spec.experiment_plan,
        )
    ):
        raise ProjectError("Bu analizde grup, zaman ya da ağırlık sütunu kullanılamaz.")
    if (
        any(
            type(getattr(spec, k)) is not bool
            for k in ("independent", "measurement_confirmed", "assumptions_confirmed")
        )
        or not spec.independent
        or not spec.measurement_confirmed
        or run
        and not spec.assumptions_confirmed
    ):
        raise ProjectError(
            "Onay kutularını işaretle: satırlar bağımsız, ölçüm doğru, varsayımlar uygun."
        )
