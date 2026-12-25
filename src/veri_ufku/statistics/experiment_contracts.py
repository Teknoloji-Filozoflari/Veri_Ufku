"""Declared fixed-horizon, independently randomized two-arm experiments."""

import math

from veri_ufku.analytics.contracts import ViewSpec
from veri_ufku.storage.project_model import ProjectError

EXPERIMENT_LABELS = {
    "power_mean": "Ortalama için kaç kişi gerekir? (güç analizi)",
    "power_proportion": "Oran için kaç kişi gerekir? (güç analizi)",
    "random_assignment": "Katılımcıları gruplara rastgele dağıt",
    "experiment_mean": "Deney sonucu: iki grubun ortalaması",
    "experiment_proportion": "Deney sonucu: iki grubun oranı",
}
EXPERIMENT_METHODS = tuple(EXPERIMENT_LABELS)
PLAN_FIELDS = {
    "design",
    "randomization_unit",
    "analysis_unit",
    "primary_metric",
    "measurement_window",
    "eligibility",
    "stop_rule",
    "monitoring",
    "alpha",
    "power",
    "mde",
    "baseline_value",
    "sd",
    "allocation",
    "expected_attrition",
    "design_effect",
    "planned_total",
    "randomized_confirmed",
    "randomization_evidence",
    "horizon_complete",
    "analysis_population",
    "protocol_column",
    "baseline_columns",
    "guardrails",
}


def validate(spec, columns, run=False):
    def reject(s):
        raise ProjectError(s)

    ids = {c["id"] for c in columns}
    if spec.method not in EXPERIMENT_METHODS or not isinstance(
        spec.experiment_plan, dict
    ):
        reject("Yöntem seçimi eksik. Kartı yeniden açıp yöntemi seç.")
    p = spec.experiment_plan
    if set(p) != PLAN_FIELDS:
        reject("Deney planında eksik alan var. Boş alanları doldur.")
    for name in ("question", "hypothesis", "unit", "observation_unit"):
        v = getattr(spec, name)
        if not isinstance(v, str) or not v.strip() or len(v) > 1000:
            reject(
                "Araştırma sorusunu, sıfır hipotezini, ölçüm birimini ve bir satırın neyi gösterdiğini yaz."
            )
    for name in (
        "randomization_unit",
        "analysis_unit",
        "primary_metric",
        "measurement_window",
        "eligibility",
        "stop_rule",
    ):
        if not isinstance(p[name], str) or not p[name].strip() or len(p[name]) > 1000:
            reject(
                "Ölçünün adını, dağıtım birimini, katılım koşulunu, ölçüm süresini ve durma kuralını yaz."
            )
    if p["design"] != "two_group_independent" or p["monitoring"] != "fixed_horizon":
        reject(
            "Bu analiz iki bağımsız grubu, deney bittikten sonra karşılaştırır. Diğer düzenler desteklenmiyor."
        )
    if p["randomization_unit"] != p["analysis_unit"] or p["design_effect"] != 1:
        reject("Dağıtım ve analiz birimi aynı olmalı; tasarım etkisi 1 olmalı.")
    for name, low, high in (
        ("alpha", 0.01, 0.2),
        ("power", 0.8, 0.99),
        ("allocation", 0.1, 0.9),
        ("expected_attrition", 0, 0.8),
        ("sd", 1e-12, 1e12),
        ("baseline_value", -1e12, 1e12),
        ("mde", -1e12, 1e12),
    ):
        v = p[name]
        if type(v) not in (int, float) or not math.isfinite(v) or not low <= v <= high:
            reject(
                "Sayısal ayarlardan biri geçersiz. Anlamlılık, güç, fark ve kayıp oranını kontrol et."
            )
    if p["mde"] == 0 or (
        "proportion" in spec.method and not 0 < p["baseline_value"] < 1
    ):
        reject("Aradığın fark sıfır olamaz. Başlangıç oranı 0 ile 1 arasında olmalı.")
    if "proportion" in spec.method and not 0 < p["baseline_value"] + p["mde"] < 1:
        reject("Başlangıç oranı ile farkın toplamı 0 ile 1 arasında kalmalı.")
    if type(p["planned_total"]) is not int or not 4 <= p["planned_total"] <= 100000:
        reject("Planlanan kişi sayısı 4–100.000 arasında olmalı.")
    for name in ("randomized_confirmed", "horizon_complete"):
        if type(p[name]) is not bool:
            reject("Dağıtım ve bitiş onaylarını kontrol et.")
    if (
        not isinstance(p["randomization_evidence"], str)
        or len(p["randomization_evidence"]) > 1000
    ):
        reject("Dağıtım kanıtını yazıyla anlat.")
    if spec.method.startswith("experiment_") and (
        not p["randomized_confirmed"] or not p["randomization_evidence"].strip()
    ):
        reject(
            "Kişiler gruplara gerçekten rastgele dağıtıldıysa randomize onayını işaretle ve nasıl yapıldığını yaz."
        )
    if spec.method.startswith("experiment_") and run and not p["horizon_complete"]:
        reject(
            "Deneyin planlanan ufuk (bitiş) noktasına ulaştığını onayla. Erken bakmak sonucu yanıltır."
        )
    if (
        p["analysis_population"] not in ("ITT", "PP")
        or p["protocol_column"]
        and p["protocol_column"] not in ids
    ):
        reject("Hangi kişilerin analiz edileceğini seç.")
    if p["analysis_population"] == "PP" and not p["protocol_column"]:
        reject("“Plana uyanlar” için 0 ve 1 içeren bir uyum sütunu seç.")
    if p["analysis_population"] == "ITT" and p["protocol_column"]:
        reject("“Herkes” seçiliyken uyum sütunu kullanılmaz. Sütun seçimini kaldır.")
    if (
        not isinstance(p["baseline_columns"], list)
        or len(p["baseline_columns"]) > 5
        or len(set(p["baseline_columns"])) != len(p["baseline_columns"])
        or any(c not in ids for c in p["baseline_columns"])
    ):
        reject("En fazla 5 başlangıç sütunu seçebilirsin.")
    if not isinstance(p["guardrails"], list) or len(p["guardrails"]) > 5:
        reject("En fazla 5 koruma ölçüsü ekleyebilirsin.")
    for g in p["guardrails"]:
        if (
            not isinstance(g, dict)
            or set(g) != {"column_id", "name", "metric", "limit", "direction"}
            or g["column_id"] not in ids
            or g["metric"] not in ("mean", "proportion")
            or g["direction"] not in ("increase", "decrease")
            or not isinstance(g["name"], str)
            or not g["name"].strip()
            or len(g["name"]) > 200
            or type(g["limit"]) not in (int, float)
            or not math.isfinite(g["limit"])
            or g["limit"] < 0
        ):
            reject("Koruma ölçüsü için sütun, ad, ölçü türü, yön ve sınır yaz.")
    if p["baseline_columns"] and any(
        c in (spec.x, spec.key, spec.group, p["protocol_column"])
        for c in p["baseline_columns"]
    ):
        reject("Başlangıç sütunu; sonuç, grup ya da kişi sütunuyla aynı olamaz.")
    if len({g["column_id"] for g in p["guardrails"]}) != len(p["guardrails"]) or any(
        g["column_id"] in (spec.x, spec.key, spec.group, p["protocol_column"])
        for g in p["guardrails"]
    ):
        reject("Koruma ölçüsü için sonuç, grup ve kişi dışında farklı bir sütun seç.")
    if spec.method == "random_assignment" and (
        spec.x
        or spec.group
        or p["analysis_population"] != "ITT"
        or p["baseline_columns"]
        or p["guardrails"]
    ):
        reject(
            "Dağıtım listesi yalnız kişi sütununu kullanır. Diğer sütun seçimlerini kaldır."
        )
    if spec.scope != "full" or ViewSpec.from_dict(spec.view).filters:
        reject("Bu analiz tüm satırlarla çalışır. Tablo filtresini kaldır.")
    if (
        spec.alternative != "two-sided"
        or abs(spec.confidence - (1 - p["alpha"])) > 1e-12
    ):
        reject("Bu analiz iki yönlü sınama kullanır.")
    if spec.before == spec.after or not spec.before or not spec.after:
        reject("Kontrol ve uygulama grubunun adlarını yaz; adlar farklı olmalı.")
    if type(spec.seed) is not int or not 0 <= spec.seed < 2**32:
        reject("Rastgelelik numarası sıfır ya da daha büyük bir tam sayı olmalı.")
    if (
        any(
            type(getattr(spec, f)) is not bool
            for f in ("measurement_confirmed", "independent", "assumptions_confirmed")
        )
        or not spec.independent
        or not spec.measurement_confirmed
        or run
        and not spec.assumptions_confirmed
    ):
        reject(
            "Onay kutularını işaretle: satırlar bağımsız, ölçüm doğru, varsayımlar uygun."
        )
    if spec.method.startswith("power_"):
        if (
            spec.x
            or spec.key
            or spec.group
            or p["baseline_columns"]
            or p["guardrails"]
            or p["protocol_column"]
        ):
            reject(
                "Kişi sayısı hesabı veri sütunu kullanmaz. Sütun seçimlerini kaldır."
            )
    else:
        if (
            spec.key not in ids
            or spec.method.startswith("experiment_")
            and (spec.x not in ids or spec.group not in ids)
        ):
            reject("Kişi, sonuç ve grup sütunlarını seç.")
        roles = [v for v in (spec.x, spec.key, spec.group, p["protocol_column"]) if v]
        if len(set(roles)) != len(roles):
            reject("Sonuç, grup, kişi ve uyum için farklı sütunlar seç.")
    if (
        spec.y
        or spec.dependence != "independent"
        or spec.resampling_unit != "observation"
        or spec.covariance != "nonrobust"
        or spec.null_value != 0
        or spec.cluster
        or spec.weight
        or spec.weight_type != "none"
        or spec.strata
        or spec.psu
        or spec.offset
        or spec.exposure
        or spec.features
        or spec.interactions
        or spec.scenarios
        or spec.posthoc != "none"
    ):
        reject("Bu analizde ağırlık ya da küme sütunu kullanılamaz.")
