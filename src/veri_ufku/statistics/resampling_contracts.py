"""Explicit independent sampling units and exchangeability contracts."""

import math

from veri_ufku.analytics.contracts import ViewSpec
from veri_ufku.storage.project_model import ProjectError

RESAMPLING_LABELS = {
    "bootstrap_percentile": "Yeniden örnekleyerek güven aralığı (önyükleme)",
    "bootstrap_bca": "Yeniden örnekleyerek düzeltilmiş güven aralığı (BCa)",
    "permutation": "Grup adlarını karıştırarak farkı sına (permütasyon)",
    "paired_sign_flip": "Eşli farkların işaretini karıştırarak sına",
    "robust_summary": "Uç değerlerden az etkilenen özet",
    "adjust_holm": "Çok sayıda testi düzelt (Holm)",
    "adjust_bonferroni": "Çok sayıda testi düzelt (Bonferroni)",
    "adjust_bh": "Yanlış bulgu oranını sınırla (Benjamini–Hochberg)",
    "sensitivity": "Kararlar değişirse sonuç değişir mi? (duyarlılık)",
}
RESAMPLING_METHODS = tuple(RESAMPLING_LABELS)
STATISTICS = ("mean", "median", "trimmed_mean")


def validate(spec, columns, run=False):
    def reject(message):
        raise ProjectError(message)

    ids = {c["id"] for c in columns}
    if spec.method not in RESAMPLING_METHODS or spec.x not in ids:
        reject("Bir ölçüm sütunu ve yöntem seç.")
    for name in ("y", "group", "key", "cluster", "time_column"):
        v = getattr(spec, name)
        if not isinstance(v, str) or v and (v not in ids or v == spec.x):
            reject("Ölçüm, grup, kişi, küme ve zaman için farklı sütunlar seç.")
    if spec.resampling_unit not in (
        "observation",
        "cluster",
        "time_block",
    ) or spec.dependence not in ("independent", "grouped", "temporal"):
        reject(
            "Satırların nasıl bağlı olduğunu seç: bağımsız, kümeli ya da zaman sıralı."
        )
    if (
        spec.resampling_unit
        != {
            "independent": "observation",
            "grouped": "cluster",
            "temporal": "time_block",
        }[spec.dependence]
    ):
        reject(
            "Seçtiğin bağımlılık ile yeniden örnekleme birimi uyuşmuyor. İkisini aynı yap."
        )
    if bool(spec.cluster) != (spec.resampling_unit == "cluster") or bool(
        spec.time_column
    ) != (spec.resampling_unit == "time_block"):
        reject("Kümeli veri için küme, zaman sıralı veri için zaman sütunu seç.")
    if (
        spec.cluster
        and spec.cluster in (spec.group, spec.y, spec.key)
        or spec.time_column
        and spec.time_column in (spec.group, spec.y, spec.key)
    ):
        reject("Küme ya da zaman sütunu; grup ve kişi sütunundan farklı olmalı.")
    if (
        type(spec.seed) is not int
        or not 0 <= spec.seed < 2**32
        or type(spec.resamples) is not int
        or not 100 <= spec.resamples <= 10000
    ):
        reject("Tekrar sayısı 100–10.000 arasında olmalı.")
    if type(spec.block_length) is not int or not 2 <= spec.block_length <= 500:
        reject("Zaman bloğu uzunluğu 2–500 arasında olmalı.")
    if (
        spec.statistic not in STATISTICS
        or spec.alternative not in ("two-sided", "less", "greater")
        or spec.scope not in ("view", "full")
    ):
        reject("İstatistik, yön ya da kapsam seçimi geçersiz.")
    for name, lo, hi in (
        ("confidence", 0.8, 0.99),
        ("trim_fraction", 0.0, 0.4),
        ("null_value", -1e100, 1e100),
    ):
        v = getattr(spec, name)
        if type(v) not in (int, float) or not math.isfinite(v) or not lo <= v <= hi:
            reject("Güven düzeyi, kırpma oranı ya da sıfır değeri geçersiz.")
    for name in (
        "measurement_confirmed",
        "independent",
        "assumptions_confirmed",
        "exchangeability_confirmed",
        "symmetry_confirmed",
    ):
        if type(getattr(spec, name)) is not bool:
            reject("Varsayım onaylarını kontrol et.")
    if (
        not spec.measurement_confirmed
        or not spec.independent
        or run
        and not spec.assumptions_confirmed
    ):
        reject(
            "Onay kutularını işaretle: satırlar bağımsız, ölçüm doğru, varsayımlar uygun."
        )
    if spec.method in ("permutation", "paired_sign_flip"):
        if not spec.exchangeability_confirmed or spec.resampling_unit == "time_block":
            reject(
                "Grupların karıştırılabilir olduğunu onayla. Zaman sıralı veride bu yöntem çalışmaz."
            )
    if spec.method == "permutation":
        if (
            not spec.group
            or spec.before == spec.after
            or not spec.before
            or not spec.after
            or spec.y
            or spec.key
            or spec.null_value != 0
        ):
            reject(
                "Bu yöntem için grup sütunu ve iki grup adı gerekir; sıfır değeri 0 olmalı."
            )
    elif spec.method == "paired_sign_flip":
        if (
            not spec.y
            or not spec.key
            or spec.group
            or spec.y == spec.key
            or not spec.symmetry_confirmed
        ):
            reject(
                "Önce ve sonra sütunlarını, kişi sütununu seç ve simetri onayını işaretle."
            )
    elif spec.group or spec.y:
        reject("Grup ya da ikinci ölçüm sütunu bu yöntemde kullanılmaz. Seçimi kaldır.")
    if spec.method == "bootstrap_bca" and (
        spec.resampling_unit == "time_block" or spec.statistic != "mean"
    ):
        reject(
            "Düzeltilmiş aralık (BCa) yalnız ortalama ile ve bağımsız ya da kümeli veriyle çalışır."
        )
    if (
        spec.missing_policy not in ("reject", "complete")
        or spec.missing_assumption not in ("MCAR", "MAR", "MNAR")
        or spec.outlier_policy not in ("keep", "mad_exclude", "winsorize")
    ):
        reject("Eksik değerler için varsayım ve uç değer ayarı seç.")
    if (
        spec.method not in ("robust_summary", "sensitivity")
        and spec.outlier_policy != "keep"
    ):
        reject("Uç değer ayarı bu yöntemde kullanılmaz. “Olduğu gibi bırak”ı seç.")
    if spec.family_dependence not in ("arbitrary", "independent", "positive"):
        reject("Testler arasındaki ilişkiyi seç.")
    if spec.method.startswith("adjust_"):
        if (
            spec.resampling_unit != "observation"
            or not spec.key
            or not spec.family_name.strip()
            or not isinstance(spec.family_ids, list)
            or not 1 <= len(spec.family_ids) <= 200
            or len(set(spec.family_ids)) != len(spec.family_ids)
            or any(
                not isinstance(v, str) or not v or len(v) > 256 for v in spec.family_ids
            )
        ):
            reject(
                "p-değeri ve test adı sütunlarını seç, aile adını yaz, 1–200 test belirt."
            )
        if spec.method == "adjust_bh" and spec.family_dependence not in (
            "independent",
            "positive",
        ):
            reject(
                "Testler bağımsız ya da aynı yönde bağlı değilse Holm ya da Bonferroni yöntemini seç."
            )
    elif (
        spec.family_ids
        or spec.family_name
        or spec.key
        and spec.method != "paired_sign_flip"
    ):
        reject(
            "Test ailesi alanları yalnız “çok sayıda testi düzelt” yöntemlerinde kullanılır."
        )
    if (
        not isinstance(spec.scenarios, list)
        or len(spec.scenarios) > 8
        or spec.scenarios
        and spec.method != "sensitivity"
    ):
        reject("Senaryolar yalnız duyarlılık yönteminde kullanılır; en fazla 8 tane.")
    if spec.method == "sensitivity" and not spec.scenarios:
        reject("En az bir senaryo ekle.")
    scenario_names = set()
    for scenario in spec.scenarios:
        if not isinstance(scenario, dict) or set(scenario) != {
            "name",
            "view",
            "statistic",
            "outlier_policy",
            "missing_policy",
            "missing_assumption",
            "missing_delta",
        }:
            reject("Bir senaryonun bilgileri eksik.")
        if (
            not isinstance(scenario["name"], str)
            or not scenario["name"].strip()
            or scenario["name"] == "baseline"
            or len(scenario["name"]) > 100
            or scenario["name"] in scenario_names
        ):
            reject("Her senaryoya farklı bir ad ver.")
        scenario_names.add(scenario["name"])
        if (
            scenario["statistic"] not in STATISTICS
            or scenario["outlier_policy"] not in ("keep", "mad_exclude", "winsorize")
            or scenario["missing_policy"] not in ("reject", "complete", "delta")
            or scenario["missing_assumption"] not in ("MCAR", "MAR", "MNAR")
            or type(scenario["missing_delta"]) not in (int, float)
            or not math.isfinite(scenario["missing_delta"])
        ):
            reject("Bir senaryonun ayarları geçersiz.")
        ViewSpec.from_dict(scenario["view"]).validate(columns)
    for name in ("question", "hypothesis", "unit", "observation_unit"):
        v = getattr(spec, name)
        if not isinstance(v, str) or not v.strip() or len(v) > 1000:
            reject(
                "Araştırma sorusunu, sıfır hipotezini, ölçüm birimini ve bir satırın neyi gösterdiğini yaz."
            )
    if (
        spec.features
        or spec.references
        or spec.interactions
        or spec.within
        or spec.random_slopes
        or any((spec.weight, spec.offset, spec.exposure, spec.strata, spec.psu))
        or spec.weight_type != "none"
        or spec.posthoc != "none"
    ):
        reject("Bu analizde ağırlık ya da ek model ayarı kullanılamaz.")
    ViewSpec.from_dict(spec.view).validate(columns)
