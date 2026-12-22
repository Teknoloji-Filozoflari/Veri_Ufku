"""Sıralama modu: sorgu gruplarında kayıtları ilgililiğe göre sıralamayı öğrenir.

LightGBM, XGBoost ya da CatBoost'un sıralama (learning-to-rank) hedefleriyle çalışır.
Sorgu grupları tohumlu olarak eğitim ve değerlendirme diye bütün halinde ayrılır; aynı
grup iki tarafa düşmez. Değerlendirme gruplarında NDCG@5 ve NDCG@10, rastgele sıra ve
eğitim gruplarında seçilen en iyi tek sütun sırasıyla karşılaştırılır.

Bu ekran keşif amaçlıdır: projeye hiçbir şey yazılmaz, model kaydedilmez ve kaynak
dosya değişmez. Sıradan sınıflandırma yoluna girmez; şema RankingSpec/v1'dir.
"""

import time
from pathlib import Path

import numpy as np
import polars as pl

from veri_ufku.importers.delimited import Control
from veri_ufku.modeling.family_contracts import (
    FAMILY_LABELS,
    OPTIONAL_FAMILIES,
    FamilyOptions,
    RankingSpec,
    available,
    small_sample_leaf,
)
from veri_ufku.modeling.optional_families import (
    library_version,
    ranking_estimator,
    ranking_schema,
)
from veri_ufku.storage.project_model import ProjectError
from veri_ufku.storage.project_store import file_hash

ROW_LIMIT = 50_000
FEATURE_LIMIT = 64
MIN_GROUPS = 8
EVALUATION_SHARE = 0.25
MAX_RELEVANCE = 30
KS = (5, 10)
RANDOM_REPEATS = 50
EXAMPLE_ROWS = 10
ROW = "__vu_row_id"


def methods():
    """Arayüzdeki seçenekler: kurulu olmayan kütüphane nedeniyle birlikte döner."""
    out = []
    for method in OPTIONAL_FAMILIES:
        ready, reason = available(method)
        out.append(
            dict(id=method, label=FAMILY_LABELS[method], available=ready, reason=reason)
        )
    return out


def numeric_type(physical):
    text = str(physical or "").lower()
    return any(t in text for t in ("int", "float", "decimal")) or text == "boolean"


def ndcg(relevance_in_order, ideal_order, k):
    """Üstel kazançlı NDCG@k (2^r − 1); ideal sıra sıfırsa None."""
    discounts = 1 / np.log2(np.arange(2, k + 2))
    gains = (2.0 ** np.asarray(relevance_in_order[:k], dtype=float)) - 1
    ideal = (2.0 ** np.asarray(ideal_order[:k], dtype=float)) - 1
    best = float(np.sum(ideal * discounts[: len(ideal)]))
    if best <= 0:
        return None
    return float(np.sum(gains * discounts[: len(gains)])) / best


def order_by(scores):
    """Büyük puan önce; eşit puanlarda kayıt sırası korunur (tekrarlanabilir)."""
    return np.argsort(-np.asarray(scores, dtype=float), kind="stable")


def group_scores(relevance, positions, scores):
    """Tek grubun NDCG@5/@10 değerleri."""
    rel = relevance[positions]
    ideal = np.sort(rel)[::-1]
    ordered = rel[order_by(scores)]
    return {k: ndcg(ordered, ideal, k) for k in KS}


def mean_scores(per_group):
    out = {}
    for k in KS:
        values = [g[k] for g in per_group if g[k] is not None]
        out[f"ndcg{k}"] = float(np.mean(values)) if values else None
    return out


def random_scores(relevance, groups, seed):
    """Rastgele sıranın beklenen NDCG'si: grup başına tohumlu permütasyon ortalaması."""
    rng = np.random.default_rng(seed)
    per_group = []
    for positions in groups:
        rel = relevance[positions]
        ideal = np.sort(rel)[::-1]
        draws = {k: [] for k in KS}
        for _ in range(RANDOM_REPEATS):
            ordered = rel[rng.permutation(len(rel))]
            for k in KS:
                draws[k].append(ndcg(ordered, ideal, k))
        per_group.append(
            {k: None if draws[k][0] is None else float(np.mean(draws[k])) for k in KS}
        )
    return mean_scores(per_group)


def single_column(values, relevance, train_groups, names):
    """Eğitim gruplarında NDCG@10'u en yüksek tek sütun ve yön (eksik en sona)."""
    best = None
    for j, name in enumerate(names):
        column = values[:, j]
        for direction in (1, -1):
            scores = np.where(np.isnan(column), -np.inf, direction * column)
            per_group = [group_scores(relevance, g, scores[g]) for g in train_groups]
            value = mean_scores(per_group)["ndcg10"]
            if value is not None and (best is None or value > best[0] + 1e-12):
                best = (value, j, direction)
    if best is None:
        raise ProjectError("Eğitim gruplarında ilgili kayıt yok; sıralama öğrenilemez.")
    return best[1], best[2]


def _split(query_values, seed):
    unique = sorted(set(query_values), key=lambda v: (str(type(v)), str(v)))
    if len(unique) < MIN_GROUPS:
        raise ProjectError(
            f"Sıralama modu en az {MIN_GROUPS} sorgu grubu ister; bu veride {len(unique)} var."
        )
    rng = np.random.default_rng(seed)
    shuffled = [unique[i] for i in rng.permutation(len(unique))]
    count = max(2, int(round(len(unique) * EVALUATION_SHARE)))
    return shuffled[count:], shuffled[:count]


def _fit(model, method, values, relevance, codes):
    """Grup sırasına dizilmiş eğitim kayıtlarıyla kütüphanenin kendi grup biçimi."""
    if method == "xgboost":
        model.fit(values, relevance, qid=codes)
    elif method == "lightgbm":
        _, sizes = np.unique(codes, return_counts=True)
        model.set_params(min_child_samples=small_sample_leaf(len(codes)))
        model.fit(values, relevance, group=sizes)
    else:
        model.fit(values, relevance, group_id=codes)
    return model


def run(request, parameters, workspace=None, control=None):
    started = time.monotonic()
    control = control or Control()
    control.check()
    path = Path(request["path"])
    if file_hash(path) != request["fingerprint"]:
        raise ProjectError("Veri kopyası değişmiş; sıralama çalıştırılmadı.")
    seed = int(parameters.get("seed", 59))
    spec = RankingSpec(
        features=tuple(parameters.get("features") or ()),
        relevance=parameters.get("relevance") or "",
        query_group=parameters.get("query_group") or "",
        method=parameters.get("method") or "",
    )
    columns = request["columns"]
    names = {c["id"]: c["name"] for c in columns}
    if spec.method not in OPTIONAL_FAMILIES:
        raise ProjectError("Sıralama için LightGBM, XGBoost ya da CatBoost seçin.")
    ready, reason = available(spec.method)
    if not ready:
        raise ProjectError(reason)
    if not spec.query_group or not spec.relevance:
        raise ProjectError("Sorgu grubu ve ilgililik sütunlarını seçin.")
    if not spec.features:
        raise ProjectError("En az bir sıralama sütunu seçin.")
    if len(spec.features) > FEATURE_LIMIT:
        raise ProjectError(f"En fazla {FEATURE_LIMIT} sıralama sütunu seçilebilir.")
    if spec.relevance == spec.query_group or {spec.relevance, spec.query_group} & set(
        spec.features
    ):
        raise ProjectError(
            "Sorgu grubu, ilgililik ve sıralama sütunları birbirinden farklı olmalı."
        )
    spec.validate(columns)
    feature_names = [names[f] for f in spec.features]
    query_name, relevance_name = names[spec.query_group], names[spec.relevance]
    frame = pl.read_parquet(
        path,
        columns=list(dict.fromkeys([ROW, query_name, relevance_name, *feature_names])),
    )
    if ROW not in frame.columns:
        raise ProjectError("Kalıcı kayıt kimliği sütunu bulunamadı.")
    if len(frame) > ROW_LIMIT:
        raise ProjectError(
            f"Sıralama modu en fazla {ROW_LIMIT:,} kayıtla çalışır; daha küçük bir veri sürümü seçin.".replace(
                ",", "."
            )
        )
    text_like = [n for n in feature_names if not numeric_type(frame.schema[n])]
    if text_like:
        raise ProjectError(
            "Sıralama sütunları sayı olmalı; şunlar sayı değil: " + ", ".join(text_like)
        )
    if frame[query_name].null_count():
        raise ProjectError("Sorgu grubu sütununda boş değer var; önce temizleyin.")
    relevance_column = frame[relevance_name]
    if not relevance_column.dtype.is_numeric() or relevance_column.null_count():
        raise ProjectError("İlgililik sütunu boşluksuz bir sayı sütunu olmalı.")
    relevance = relevance_column.cast(pl.Float64).to_numpy()
    if (
        not np.isfinite(relevance).all()
        or np.any(relevance < 0)
        or np.any(relevance > MAX_RELEVANCE)
        or np.any(relevance != np.floor(relevance))
    ):
        raise ProjectError(
            f"İlgililik 0 ile {MAX_RELEVANCE} arasında tam sayı olmalı (ör. 0 ilgisiz, 3 çok ilgili)."
        )
    relevance = relevance.astype(int)
    control.progress("Sorgu grupları ayrılıyor", 0, 3)
    query_values = frame[query_name].to_list()
    train_ids, evaluation_ids = _split(query_values, seed)
    contract = ranking_schema(spec, frame, columns, train_ids, evaluation_ids)
    values = np.column_stack(
        [frame[n].cast(pl.Float64).fill_nan(None).to_numpy() for n in feature_names]
    ).astype(float)
    positions_by_query = {}
    for i, value in enumerate(query_values):
        positions_by_query.setdefault(value, []).append(i)
    train_groups = [np.array(positions_by_query[q]) for q in train_ids]
    evaluation_groups = [np.array(positions_by_query[q]) for q in evaluation_ids]
    if not any(relevance[g].max() > 0 for g in evaluation_groups):
        raise ProjectError(
            "Değerlendirme gruplarında ilgili kayıt yok; ilgililik sütununu kontrol edin."
        )
    train_order = np.concatenate(train_groups)
    codes = np.concatenate([np.full(len(g), i) for i, g in enumerate(train_groups)])
    control.check()
    control.progress(f"{FAMILY_LABELS[spec.method]} sıralamayı öğreniyor", 1, 3)
    options = FamilyOptions(trees=50, depth=4)
    fit_started = time.monotonic()
    model = _fit(
        ranking_estimator(spec, options, seed),
        spec.method,
        values[train_order],
        relevance[train_order],
        codes,
    )
    fit_seconds = time.monotonic() - fit_started
    control.check()
    control.progress("Değerlendirme gruplarında ölçülüyor", 2, 3)
    scores = np.asarray(model.predict(values), dtype=float)
    model_metrics = mean_scores(
        [group_scores(relevance, g, scores[g]) for g in evaluation_groups]
    )
    random_metrics = random_scores(relevance, evaluation_groups, seed)
    j, direction = single_column(values, relevance, train_groups, feature_names)
    column_scores = np.where(np.isnan(values[:, j]), -np.inf, direction * values[:, j])
    single_metrics = mean_scores(
        [group_scores(relevance, g, column_scores[g]) for g in evaluation_groups]
    )
    raw = (
        model.get_feature_importance(type="PredictionValuesChange")
        if spec.method == "catboost"
        else model.feature_importances_
    )
    raw = np.nan_to_num(np.asarray(raw, dtype=float))
    total = float(np.sum(np.abs(raw)))
    importance = sorted(
        (
            dict(name=n, share=float(abs(v)) / total if total > 0 else 0.0)
            for n, v in zip(feature_names, raw, strict=True)
        ),
        key=lambda r: -r["share"],
    )
    candidates = [
        (len(g), -i, q, g)
        for i, (q, g) in enumerate(zip(evaluation_ids, evaluation_groups, strict=True))
        if relevance[g].max() > 0
    ]
    _, _, example_query, example_group = max(candidates, key=lambda c: (c[0], c[1]))
    ideal_rank = {
        int(p): r + 1
        for r, p in enumerate(example_group[order_by(relevance[example_group])])
    }
    row_ids = frame[ROW].to_list()
    example = [
        dict(
            rank=r + 1,
            row_id=row_ids[int(p)],
            relevance=int(relevance[p]),
            score=float(scores[p]),
            ideal_rank=ideal_rank[int(p)],
        )
        for r, p in enumerate(
            example_group[order_by(scores[example_group])][:EXAMPLE_ROWS]
        )
    ]
    skipped = sum(1 for g in evaluation_groups if relevance[g].max() == 0)
    direction_text = "büyükten küçüğe" if direction > 0 else "küçükten büyüğe"
    rows = [
        dict(
            key="model",
            label=f"{FAMILY_LABELS[spec.method]} sıralaması",
            **model_metrics,
        ),
        dict(
            key="single",
            label=f"En iyi tek sütun: {feature_names[j]} ({direction_text})",
            **single_metrics,
        ),
        dict(key="random", label="Rastgele sıra", **random_metrics),
    ]

    def ahead(a, b):
        return (
            a["ndcg10"] is not None
            and b["ndcg10"] is not None
            and a["ndcg10"] > b["ndcg10"]
        )

    control.progress("Hazır", 3, 3)
    return dict(
        schema="RankingRun/v1",
        method=spec.method,
        method_label=FAMILY_LABELS[spec.method],
        library_version=library_version(spec.method),
        query_group=query_name,
        relevance=relevance_name,
        features=feature_names,
        split=dict(
            train_groups=len(train_ids),
            evaluation_groups=len(evaluation_ids),
            train_rows=int(len(train_order)),
            evaluation_rows=int(sum(len(g) for g in evaluation_groups)),
            evaluation_groups_without_relevant=skipped,
            seed=seed,
            share=EVALUATION_SHARE,
        ),
        metrics=rows,
        beats_random=ahead(rows[0], rows[2]),
        beats_single=ahead(rows[0], rows[1]),
        importance=importance,
        example=dict(query=str(example_query), rows=example),
        contract=dict(
            schema=contract["schema"],
            objective=contract["objective"],
            fit_policy=contract["fit_policy"],
        ),
        options=dict(trees=options.trees, depth=options.depth),
        fit_seconds=fit_seconds,
        seconds=time.monotonic() - started,
        version_id=request["version_id"],
        saved=False,
        notes=[
            "Sorgu grupları bütün halinde ayrıldı; aynı grup hem eğitimde hem değerlendirmede yok.",
            "NDCG 1'e ne kadar yakınsa sıralama o kadar iyi; ilgili kayıtlar üste geldikçe artar.",
            "Tek sütun karşılaştırması yalnız eğitim gruplarında seçildi, değerlendirmede ölçüldü.",
            "Sonuç ve model projeye kaydedilmedi; kaynak dosya değişmedi.",
        ],
    )
