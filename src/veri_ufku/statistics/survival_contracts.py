"""Backend-specific censoring and survival model contracts, safe declarative only."""

import math

from veri_ufku.analytics.contracts import ViewSpec
from veri_ufku.storage.project_model import ProjectError

SURVIVAL_LABELS = {
    "survival_km": "Olayın zamanla görülmeme oranı (Kaplan–Meier)",
    "survival_logrank": "Grupların olay zamanını karşılaştır (log-rank)",
    "survival_cox": "Olay riskini etkileyenler (Cox modeli)",
    "survival_aft": "Olaya kadar geçen süreyi etkileyenler (AFT modeli)",
    "survival_cif": "Birbirini engelleyen olaylar (yarışan riskler)",
}
SURVIVAL_METHODS = tuple(SURVIVAL_LABELS)
MODELS = ("survival_cox", "survival_aft")
CENSORING = {
    "survival_km": ("right", "left_truncated_right"),
    "survival_logrank": ("right", "left_truncated_right"),
    "survival_cox": ("right", "left_truncated_right"),
    "survival_aft": ("right",),
    "survival_cif": ("competing_right",),
}
TIME_UNITS = ("second", "minute", "hour", "day", "week", "year")
PLAN_FIELDS = {
    "censoring",
    "entry",
    "ties",
    "event_definition",
    "origin",
    "censoring_assumption",
    "unit_confirmation",
    "cause_labels",
    "risk_times",
    "prediction_times",
    "prediction_profile",
    "prediction_group",
}


def finite_number(value):
    return type(value) in (int, float) and math.isfinite(value)


def validate(spec, columns, run=False):
    p = spec.survival_plan
    if (
        spec.method not in SURVIVAL_METHODS
        or not isinstance(p, dict)
        or set(p) != PLAN_FIELDS
    ):
        raise ProjectError("Yöntem seçimi eksik. Kartı yeniden açıp yöntemi seç.")
    if p["censoring"] not in CENSORING[spec.method]:
        raise ProjectError(
            "Bu yöntem seçtiğin takip durumunu desteklemiyor. “Takip bitmeden ayrılanlar” seçeneğini kullan."
        )
    if not isinstance(p["entry"], str) or bool(p["entry"]) != (
        p["censoring"] == "left_truncated_right"
    ):
        raise ProjectError(
            "Takibe giriş sütunu yalnız “geç girenler” seçeneğiyle kullanılır."
        )
    if spec.unit not in TIME_UNITS or p["unit_confirmation"] is not True:
        raise ProjectError("Süre, giriş ve tahmin zamanları aynı birimde olmalı.")
    for k in ("event_definition", "origin", "censoring_assumption"):
        if not isinstance(p[k], str) or not p[k].strip() or len(p[k]) > 2000:
            raise ProjectError(
                "Olayın ne olduğunu, sürenin ne zaman başladığını ve ayrılmaların nedenini yaz."
            )
    if any(
        not isinstance(v, str) or not v.strip() or len(v) > 1000
        for v in (spec.question, spec.observation_unit)
    ):
        raise ProjectError("Araştırma sorusunu ve bir satırın neyi gösterdiğini yaz.")
    if (
        not isinstance(spec.features, list)
        or len(spec.features) > 5
        or any(not isinstance(v, str) for v in spec.features)
    ):
        raise ProjectError("En fazla 5 sayısal açıklayıcı sütun seçebilirsin.")
    if bool(spec.features) != (spec.method in MODELS):
        raise ProjectError(
            "Bu yöntem için en az bir açıklayıcı sütun gerekir. Kaplan–Meier gibi yöntemlerde sütun seçme."
        )
    if spec.method == "survival_aft" and spec.group:
        raise ProjectError("Bu yöntem gruplarla çalışmıyor. Grup seçimini kaldır.")
    if spec.method == "survival_logrank" and not spec.group:
        raise ProjectError("Grupları karşılaştırmak için bir grup sütunu seç.")
    fields = (
        [spec.x, spec.y, spec.key]
        + [v for v in (spec.group, p["entry"]) if v]
        + spec.features
    )
    ids = {c["id"] for c in columns}
    if not set(fields) <= ids or len(set(fields)) != len(fields):
        raise ProjectError(
            "Süre, olay, birim, grup ve açıklayıcı alanlar için farklı sütunlar seç."
        )
    if (
        p["ties"] not in ("breslow", "efron")
        or spec.method != "survival_cox"
        and p["ties"] != "breslow"
    ):
        raise ProjectError("Aynı anda olan olaylar ayarı yalnız Cox modelinde değişir.")
    labels = p["cause_labels"]
    if (
        not isinstance(labels, dict)
        or len(labels) > 5
        or any(
            k not in ("1", "2", "3", "4", "5")
            or not isinstance(v, str)
            or not v.strip()
            or len(v) > 200
            for k, v in labels.items()
        )
    ):
        raise ProjectError("Yarışan olaylar için 1–5 kodlarının adlarını yaz.")
    if spec.method == "survival_cif":
        if (
            len(labels) < 2
            or set(labels) != {str(i) for i in range(1, len(labels) + 1)}
            or len(set(labels.values())) != len(labels)
        ):
            raise ProjectError(
                "En az iki farklı neden yaz. Kodlar 1, 2, 3… diye ilerlemeli; 0 takibi sürenleri gösterir."
            )
    elif labels:
        raise ProjectError(
            "Bu yöntem tek tür olayla çalışır. Birden fazla neden varsa “yarışan olaylar” yöntemini seç."
        )
    for k in ("risk_times", "prediction_times"):
        v = p[k]
        if (
            not isinstance(v, list)
            or not 1 <= len(v) <= 12
            or any(not finite_number(t) or not 0 <= t <= 1e12 for t in v)
            or sorted(set(v)) != v
        ):
            raise ProjectError("1–12 arası, artan ve farklı zaman yaz.")
    profile = p["prediction_profile"]
    if (
        not isinstance(profile, list)
        or len(profile) != len(spec.features)
        or any(not finite_number(v) or abs(v) > 1e12 for v in profile)
    ):
        raise ProjectError("Tahmin için her açıklayıcı sütuna bir sayı yaz.")
    if (
        not isinstance(p["prediction_group"], str)
        or len(p["prediction_group"]) > 200
        or spec.method != "survival_cox"
        and p["prediction_group"]
    ):
        raise ProjectError("Tahmin grubu yalnız gruplu Cox modelinde seçilir.")
    if spec.method == "survival_cox" and bool(spec.group) != bool(
        p["prediction_group"]
    ):
        raise ProjectError("Gruplu Cox modelinde tahmin için bir grup seç.")
    if (
        type(spec.confidence) not in (int, float)
        or not 0.8 <= spec.confidence <= 0.99
        or type(spec.max_iterations) is not int
        or not 20 <= spec.max_iterations <= 300
    ):
        raise ProjectError(
            "Güven düzeyi %80–%99, tekrar sayısı 20–300 arasında olmalı."
        )
    if (
        spec.scope != "full"
        or ViewSpec.from_dict(spec.view).filters
        or spec.precision != "reject"
        or spec.missing_policy != "reject"
    ):
        raise ProjectError("Bu analiz tüm satırlarla ve eksiksiz sütunlarla çalışır.")
    if spec.weight_type != "none" or any(
        (
            spec.weight,
            spec.strata,
            spec.psu,
            spec.offset,
            spec.exposure,
            spec.cluster,
            spec.interactions,
            spec.random_slopes,
            spec.within,
            spec.time_column,
            spec.causal_plan,
            spec.bayes_plan,
            spec.experiment_plan,
        )
    ):
        raise ProjectError("Ağırlık ya da küme sütunu bu analizde kullanılamaz.")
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
            "Üç onay kutusunu da işaretle: birimler bağımsız, ölçüm doğru, varsayımlar uygun."
        )


def validate_time_dependent(frame, schema):
    """Validate SurvivalCountingProcess/v1 without pretending PHReg is an interval backend."""
    if (
        not isinstance(schema, dict)
        or set(schema) != {"schema", "id", "start", "stop", "event", "features", "unit"}
        or schema["schema"] != "SurvivalCountingProcess/v1"
        or schema["unit"] not in TIME_UNITS
    ):
        raise ProjectError(
            "Zamanla değişen sütunlar için ayrı bir veri düzeni gerekir."
        )
    keys = [schema[k] for k in ("id", "start", "stop", "event")]
    features = schema["features"]
    if (
        not isinstance(features, list)
        or not 1 <= len(features) <= 5
        or any(not isinstance(k, str) for k in keys + features)
        or len(set(keys + features)) != len(keys + features)
        or not set(keys + features) <= set(frame.columns)
    ):
        raise ProjectError(
            "Birim, başlangıç, bitiş, olay ve açıklayıcı alanlar için farklı sütunlar seç."
        )
    if not 1 <= frame.height <= 10000:
        raise ProjectError("En fazla 10.000 zaman aralığı kullanılabilir.")
    grouped = {}
    for row in frame.select(keys + features).iter_rows(named=True):
        person = row[keys[0]]
        start, stop, event = [row[k] for k in keys[1:]]
        if (
            person is None
            or not str(person).strip()
            or not finite_number(start)
            or not finite_number(stop)
            or not 0 <= start < stop
            or event not in (0, 1)
            or any(not finite_number(row[k]) for k in features)
        ):
            raise ProjectError(
                "Zaman aralıklarında eksik, negatif ya da geçersiz değer var."
            )
        grouped.setdefault(str(person), []).append((start, stop, event))
    for records in grouped.values():
        records.sort()
        if (
            any(a[1] != b[0] or a[2] for a, b in zip(records, records[1:]))
            or sum(r[2] for r in records) > 1
        ):
            raise ProjectError(
                "Bir birimin zaman aralıkları çakışıyor ya da olaydan sonra kayıt var."
            )
    return dict(
        schema="SurvivalCountingProcess/v1",
        subjects=len(grouped),
        intervals=frame.height,
        execution_supported=False,
        reason="Mevcut PHReg statik baseline covariate modeli; counting-process fit/prediction backend doğrulanmadı.",
    )
