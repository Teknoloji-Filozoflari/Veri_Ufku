"""Bounded matrix recipes; identifiers are never executable formula text."""

import math

from veri_ufku.analytics.contracts import ViewSpec
from veri_ufku.storage.project_model import ProjectError

MODEL_LABELS = {
    "ols": "Doğrusal regresyon (OLS)",
    "wls": "Ağırlıklı doğrusal regresyon (WLS)",
    "glm_binomial": "Evet/hayır sonucu (lojistik regresyon)",
    "glm_poisson": "Sayım sonucu (Poisson regresyonu)",
    "glm_negative_binomial": "Çok dağınık sayım sonucu (negatif binom)",
    "quantile": "Ortanca ya da başka bir yüzdelik (kantil regresyonu)",
    "mixed": "Gruplu ya da tekrarlı ölçüm (karma etkili model)",
    "repeated": "Aynı kişilerin tekrarlı ölçümleri (tekrarlı ANOVA)",
}
MODEL_METHODS = tuple(MODEL_LABELS)
COVARIANCE = {
    "ols": ("nonrobust", "HC3", "cluster"),
    "wls": ("nonrobust", "HC3", "cluster"),
    "glm_binomial": ("nonrobust", "HC0", "cluster"),
    "glm_poisson": ("nonrobust", "HC0", "cluster"),
    "glm_negative_binomial": ("nonrobust", "HC0", "cluster"),
    "quantile": ("robust", "iid"),
    "mixed": ("nonrobust",),
    "repeated": ("nonrobust",),
}


def validate(spec, columns, run=False):
    def reject(message):
        raise ProjectError(message)

    if (
        spec.method not in MODEL_METHODS
        or spec.covariance not in COVARIANCE[spec.method]
    ):
        reject("Bu yöntemde seçtiğin hata payı türü kullanılamaz.")
    ids = {c["id"] for c in columns}
    if (
        not isinstance(spec.features, list)
        or not 0 <= len(spec.features) <= 12
        or len(set(spec.features)) != len(spec.features)
        or not set(spec.features) <= ids
    ):
        reject("En fazla 12 açıklayıcı sütun seçebilirsin.")
    if spec.x not in ids or spec.x in spec.features:
        reject("Sonuç sütunu açıklayıcı sütunlar arasında olamaz.")
    if (
        not isinstance(spec.references, dict)
        or not set(spec.references) <= set(spec.features)
        or any(not isinstance(v, str) or len(v) > 256 for v in spec.references.values())
    ):
        reject("Metin sütunları için bir karşılaştırma kategorisi seç.")
    if (
        not isinstance(spec.interactions, list)
        or len(spec.interactions) > 12
        or any(
            not isinstance(p, list)
            or len(p) != 2
            or p[0] == p[1]
            or not set(p) <= set(spec.features)
            for p in spec.interactions
        )
    ):
        reject("Ortak etki yalnız seçtiğin iki açıklayıcı sütun arasında kurulur.")
    if len({tuple(sorted(p)) for p in spec.interactions}) != len(spec.interactions):
        reject("Aynı ortak etkiyi iki kez ekleyemezsin.")
    if (
        not isinstance(spec.random_slopes, list)
        or len(spec.random_slopes) > 3
        or len(set(spec.random_slopes)) != len(spec.random_slopes)
        or not set(spec.random_slopes) <= set(spec.features)
        or set(spec.random_slopes) & set(spec.references)
    ):
        reject("Gruba göre değişen etki için en fazla 3 sayısal sütun seç.")
    if (
        not isinstance(spec.within, list)
        or len(spec.within) > 2
        or len(set(spec.within)) != len(spec.within)
        or not set(spec.within) <= ids
    ):
        reject("En fazla 2 koşul sütunu seçebilirsin.")
    for name in ("weight", "offset", "exposure", "cluster", "group"):
        value = getattr(spec, name)
        if (
            not isinstance(value, str)
            or value
            and (value not in ids or value == spec.x or value in spec.features)
        ):
            reject("Ağırlık, takip süresi, grup ve küme için farklı sütunlar seç.")
    if bool(spec.weight) != (spec.method == "wls") or spec.weight_type != "none":
        reject("Ağırlık sütunu yalnız ağırlıklı regresyonda kullanılır.")
    count = spec.method in ("glm_poisson", "glm_negative_binomial")
    if (spec.offset or spec.exposure) and not count or spec.offset and spec.exposure:
        reject(
            "Takip süresi ve sabit katkı yalnız sayım modellerinde, ayrı ayrı kullanılır."
        )
    if bool(spec.cluster) != (spec.covariance == "cluster"):
        reject(
            "Kümeye göre hata payı için küme sütunu seç; diğerlerinde seçimi kaldır."
        )
    if (
        bool(spec.group) != (spec.method in ("mixed", "repeated"))
        or spec.random_slopes
        and spec.method != "mixed"
    ):
        reject("Grup sütunu yalnız gruplu ve tekrarlı modellerde kullanılır.")
    if spec.method == "repeated":
        if not spec.within or spec.features or spec.interactions or spec.references:
            reject(
                "Kişi ve koşul sütunlarını seç; açıklayıcı sütun bu yöntemde kullanılmaz."
            )
        if spec.x in spec.within or spec.group in spec.within:
            reject("Sonuç, kişi ve koşul için farklı sütunlar seç.")
    elif spec.within:
        reject("Koşul sütunları yalnız tekrarlı ölçüm yönteminde kullanılır.")
    for name, low, high in (
        ("confidence", 0.8, 0.99),
        ("quantile", 0.05, 0.95),
        ("nb_alpha", 0.000001, 100),
    ):
        value = getattr(spec, name)
        if (
            type(value) not in (float, int)
            or not math.isfinite(value)
            or not low <= value <= high
        ):
            reject("Güven düzeyi, yüzdelik ya da dağınıklık değeri geçersiz.")
    if (
        type(spec.max_iterations) is not int
        or not 1 <= spec.max_iterations <= 2000
        or type(spec.reml) is not bool
    ):
        reject("Yineleme sayısı geçersiz.")
    if (
        spec.missing_policy not in ("reject", "complete")
        or spec.scope not in ("view", "full")
        or spec.posthoc != "none"
        or spec.alternative != "two-sided"
    ):
        reject("Kapsam ya da eksik veri ayarı bu yöntemde kullanılamaz.")
    for name in ("question", "hypothesis", "unit", "observation_unit"):
        v = getattr(spec, name)
        if not isinstance(v, str) or not v.strip() or len(v) > 1000:
            reject(
                "Araştırma sorusunu, hipotezi, ölçüm birimini ve bir satırın neyi gösterdiğini yaz."
            )
    if (
        any(
            type(getattr(spec, n)) is not bool
            for n in ("measurement_confirmed", "independent", "assumptions_confirmed")
        )
        or not spec.measurement_confirmed
        or not spec.independent
        or run
        and not spec.assumptions_confirmed
    ):
        reject(
            "Onay kutularını işaretle: satırlar bağımsız, ölçüm doğru, varsayımlar uygun."
        )
    ViewSpec.from_dict(spec.view).validate(columns)
