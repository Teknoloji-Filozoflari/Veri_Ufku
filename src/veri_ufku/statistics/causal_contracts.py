"""Fixed causal templates and user-justified graph/identification contracts."""

import math

from veri_ufku.analytics.contracts import ViewSpec
from veri_ufku.storage.project_model import ProjectError

CAUSAL_LABELS = {
    "causal_randomized": "Rastgele atanmış iki grup",
    "causal_adjustment": "Karıştırıcıları sonuç modeliyle düzelt",
    "causal_ipw": "Karıştırıcıları ağırlıkla dengele (IPW)",
    "causal_aipw": "Sonuç modeli ve ağırlık birlikte (AIPW)",
    "causal_matching": "Benzer kişileri eşleştir",
    "causal_did": "Önce–sonra farkını karşılaştır (farkların farkı)",
    "causal_iv": "Dış etkenden yararlan (araç değişken)",
}
CAUSAL_METHODS = tuple(CAUSAL_LABELS)
OBSERVATIONAL = CAUSAL_METHODS[1:5]
PLAN_FIELDS = {
    "dag",
    "assumptions",
    "randomization_evidence",
    "allocation",
    "alternatives",
    "folds",
    "overlap_epsilon",
    "extreme_weight",
    "caliper",
    "post_time",
    "instrument",
    "placebo",
    "placebo_reason",
    "bias_deltas",
}
ASSUMPTIONS = (
    "consistency",
    "exchangeability",
    "positivity",
    "no_interference",
    "time_order",
    "parallel_trends",
    "no_anticipation",
    "exclusion",
    "instrument_independence",
    "monotonicity",
)
ROLES = ("treatment", "outcome", "confounder", "mediator", "collider", "other")


def validate(spec, columns, run=False):
    def reject(s):
        raise ProjectError(s)

    p = spec.causal_plan
    if (
        spec.method not in CAUSAL_METHODS
        or not isinstance(p, dict)
        or set(p) != PLAN_FIELDS
    ):
        reject("Yöntem seçimi eksik. Kartı yeniden açıp yöntemi seç.")
    for name in ("question", "unit", "observation_unit"):
        v = getattr(spec, name)
        if not isinstance(v, str) or not v.strip() or len(v) > 1000:
            reject("Soruyu, sonucun birimini ve her satırın neyi anlattığını yaz.")
    if (
        not isinstance(spec.features, list)
        or len(spec.features) > 5
        or any(not isinstance(v, str) for v in spec.features)
    ):
        reject("En fazla 5 sayısal karıştırıcı sütun seçebilirsin.")
    if any(
        not isinstance(v, str)
        for v in (spec.time_column, p["instrument"], p["placebo"])
    ):
        reject(
            "Zaman, araç değişken ya da kontrol sonucu seçimi geçersiz. Yeniden seç."
        )
    ids = {c["id"] for c in columns}
    fields = [spec.x, spec.y, spec.key, spec.time_column] + spec.features
    fields += [v for v in (p["instrument"], p["placebo"]) if v]
    if not set(fields) <= ids or len(set(fields)) != len(fields):
        reject("Sonuç, uygulama, kişi ve zaman için birbirinden farklı sütunlar seç.")
    if spec.method in OBSERVATIONAL and not spec.features:
        reject("Bu yöntem en az bir karıştırıcı sütun ister. Sütunu ekle.")
    if spec.method not in OBSERVATIONAL and spec.features:
        reject("Bu yöntem karıştırıcı sütun kullanmaz. Eklediğin sütunları çıkar.")
    if bool(p["instrument"]) != (spec.method == "causal_iv"):
        reject("Araç değişken yalnız “Dış etkenden yararlan” yönteminde seçilir.")
    if (
        type(p["folds"]) is not int
        or not 2 <= p["folds"] <= 5
        or type(spec.seed) is not int
        or not 0 <= spec.seed < 2**32
    ):
        reject(
            "Parça sayısı 2 ile 5 arasında olmalı; rastgelelik numarasını da kontrol et."
        )
    for name, lo, hi in (
        ("allocation", 0.1, 0.9),
        ("overlap_epsilon", 0.01, 0.2),
        ("extreme_weight", 5, 100),
        ("caliper", 0.001, 0.5),
    ):
        v = p[name]
        if type(v) not in (int, float) or not math.isfinite(v) or not lo <= v <= hi:
            reject(
                "Ayrıntılı ayarlardaki oran ve eşiklerden biri izin verilen aralığın dışında."
            )
    for name in (
        "alternatives",
        "randomization_evidence",
        "placebo_reason",
        "post_time",
    ):
        if not isinstance(p[name], str) or len(p[name]) > 2000:
            reject("Yazdığın bir açıklama çok uzun. En fazla 2.000 karakter yaz.")
    if not p["alternatives"].strip():
        reject("Farkı başka ne açıklayabilir? En az bir olasılık yaz.")
    if p["placebo"] and not p["placebo_reason"].strip():
        reject("Kontrol sonucunun uygulamadan neden etkilenemeyeceğini yaz.")
    if spec.method == "causal_randomized" and not p["randomization_evidence"].strip():
        reject("Kişilerin gruplara nasıl rastgele dağıtıldığını yaz.")
    if spec.method == "causal_did" and not p["post_time"].strip():
        reject("Uygulamadan sonraki dönemin numarasını yaz.")
    if (
        not isinstance(p["bias_deltas"], list)
        or not 1 <= len(p["bias_deltas"]) <= 5
        or any(
            type(x) not in (int, float) or not math.isfinite(x) or abs(x) > 1e6
            for x in p["bias_deltas"]
        )
    ):
        reject("Yanlılık denemesi için 1–5 sayı yaz.")
    a = p["assumptions"]
    if (
        not isinstance(a, dict)
        or set(a) != set(ASSUMPTIONS)
        or any(not isinstance(v, str) or len(v) > 2000 for v in a.values())
    ):
        reject("Varsayım açıklamalarından biri çok uzun. En fazla 2.000 karakter yaz.")
    # Blank explanations are allowed to yield a durable non-identification result.
    if type(spec.confidence) not in (int, float) or not 0.8 <= spec.confidence <= 0.99:
        reject("Güven düzeyi 0,80 ile 0,99 arasında olmalı.")
    if spec.scope != "full" or ViewSpec.from_dict(spec.view).filters:
        reject("Bu analiz tüm satırlarla çalışır. Tablo filtresini kaldır.")
    if (
        spec.weight_type != "none"
        or any(
            (
                spec.weight,
                spec.strata,
                spec.psu,
                spec.group,
                spec.cluster,
                spec.offset,
                spec.exposure,
                spec.interactions,
                spec.random_slopes,
                spec.within,
                spec.experiment_plan,
                spec.bayes_plan,
            )
        )
        or spec.precision != "reject"
        or spec.missing_policy != "reject"
    ):
        reject("Bu analizde ağırlık, küme ya da eksik veri doldurma kullanılamaz.")
    if (
        any(
            type(getattr(spec, n)) is not bool
            for n in ("independent", "measurement_confirmed", "assumptions_confirmed")
        )
        or not spec.independent
        or not spec.measurement_confirmed
        or run
        and not spec.assumptions_confirmed
    ):
        reject(
            "Onay kutularını işaretle: ölçüm sırası, bağımsız kişiler ve ön kontrol."
        )
    validate_dag(p["dag"], spec, ids)


def validate_dag(dag, spec, ids):
    if (
        not isinstance(dag, dict)
        or set(dag) != {"nodes", "edges"}
        or not isinstance(dag["nodes"], list)
        or not 2 <= len(dag["nodes"]) <= 12
        or not isinstance(dag["edges"], list)
        or len(dag["edges"]) > 30
    ):
        raise ProjectError(
            "Neden-sonuç haritası 2–12 kutu ve en fazla 30 ok içerebilir."
        )
    nodes = dag["nodes"]
    names = []
    for node in nodes:
        if not isinstance(node, dict) or set(node) != {
            "id",
            "role",
            "reason",
            "x",
            "y",
        }:
            raise ProjectError("Haritadaki bir kutunun bilgileri eksik.")
        cid = node["id"]
        if (
            not isinstance(cid, str)
            or len(cid) > 120
            or cid not in ids
            and not cid.startswith("latent:")
            or node["role"] not in ROLES
            or not isinstance(node["reason"], str)
            or not node["reason"].strip()
            or len(node["reason"]) > 2000
        ):
            raise ProjectError("Haritadaki her kutunun bir rolü ve gerekçesi olmalı.")
        if any(
            type(node[k]) not in (int, float)
            or not math.isfinite(node[k])
            or not 0 <= node[k] <= 1
            for k in ("x", "y")
        ):
            raise ProjectError("Haritadaki bir kutunun konumu geçersiz.")
        names.append(cid)
    if len(set(names)) != len(names):
        raise ProjectError("Haritada aynı kutu iki kez var.")
    byid = {n["id"]: n for n in nodes}
    if (
        spec.y not in byid
        or spec.x not in byid
        or byid[spec.y]["role"] != "treatment"
        or byid[spec.x]["role"] != "outcome"
        or any(
            n["role"] == "treatment"
            and n["id"] != spec.y
            or n["role"] == "outcome"
            and n["id"] != spec.x
            for n in nodes
        )
    ):
        raise ProjectError(
            "Haritadaki uygulama ve sonuç kutuları, seçtiğin sütunlarla aynı olmalı."
        )
    edges = set()
    for edge in dag["edges"]:
        if (
            not isinstance(edge, dict)
            or set(edge) != {"from", "to", "reason"}
            or not isinstance(edge["from"], str)
            or not isinstance(edge["to"], str)
            or edge["from"] not in byid
            or edge["to"] not in byid
            or edge["from"] == edge["to"]
            or not isinstance(edge["reason"], str)
            or not edge["reason"].strip()
            or len(edge["reason"]) > 2000
        ):
            raise ProjectError("Haritadaki her okun yönü ve gerekçesi olmalı.")
        pair = (edge["from"], edge["to"])
        if pair in edges:
            raise ProjectError("Haritada aynı ok iki kez var.")
        edges.add(pair)
    pending = set(names)
    while pending:
        roots = {
            n for n in pending if not any(b == n and a in pending for a, b in edges)
        }
        if not roots:
            raise ProjectError(
                "Haritada döngü var: oklar başladığı kutuya geri dönüyor. Bir oku kaldır."
            )
        pending -= roots
