"""Hızlı model taraması (PyCaret tarzı) ve model açıklaması (SHAP tarzı).

Uygulamanın kendi kodudur; dış kütüphane gerekmez. Yalnız geliştirme bölümü
kullanılır: adaylar geliştirme katlarında çapraz doğrulanır, en iyi aday eğitim
bölümünde fit edilip doğrulama bölümünde açıklanır. Final test hiç okunmaz ve
sonuç projeye kaydedilmez; resmî karşılaştırma ayrı adımdır.
"""

import importlib.util
import math
import time
import warnings

import numpy as np
import polars as pl
from sklearn.dummy import DummyClassifier, DummyRegressor
from sklearn.ensemble import (
    ExtraTreesClassifier,
    ExtraTreesRegressor,
    HistGradientBoostingClassifier,
    HistGradientBoostingRegressor,
    RandomForestClassifier,
    RandomForestRegressor,
)
from sklearn.linear_model import Lasso, LinearRegression, LogisticRegression, Ridge
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    f1_score,
    mean_absolute_error,
    mean_squared_error,
    r2_score,
)
from sklearn.neighbors import KNeighborsClassifier, KNeighborsRegressor
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor

from veri_ufku.importers.delimited import Control
from veri_ufku.modeling.baseline import load_frame, pipeline
from veri_ufku.modeling.family_contracts import small_sample_leaf
from veri_ufku.modeling.preparation import calculate as prepare
from veri_ufku.modeling.validation import ValidationSpec, split_plan
from veri_ufku.storage.project_model import ProjectError

ROW_LIMIT = 50000
KNN_ROW_LIMIT = 20000
FEATURE_LIMIT = 30
EXPLAIN_RECORDS = 20
BACKGROUND_ROWS = 20
PERMUTATION_REPEATS = 3

# (anahtar, görünen ad, kısa açıklama)
CLASSIFIERS = [
    (
        "dummy",
        "En sık sınıf (taban)",
        "Her kayda en sık sınıfı söyler; karşılaştırma tabanı.",
    ),
    (
        "logistic",
        "Lojistik regresyon",
        "Doğrusal karar sınırı; hızlı ve yorumlanabilir.",
    ),
    ("knn", "En yakın komşular", "Benzer kayıtların çoğunluğuna bakar."),
    ("tree", "Karar ağacı", "Tek ağaç; kuralları okunabilir ama aşırı uyuma yatkın."),
    ("forest", "Rastgele orman", "Çok sayıda ağacın oyu; güçlü ve kararlı."),
    ("extra", "Aşırı rastgele ağaçlar", "Ormana benzer, daha rastgele bölmeler."),
    (
        "boosting",
        "Gradyan artırma",
        "Ağaçları sırayla hataya göre ekler; çoğu tabloda güçlü.",
    ),
]
REGRESSORS = [
    ("dummy", "Ortalama (taban)", "Her kayda ortalamayı söyler; karşılaştırma tabanı."),
    ("linear", "Doğrusal regresyon", "Düz çizgi ilişkisi; hızlı ve yorumlanabilir."),
    ("ridge", "Ridge", "Doğrusal, katsayıları küçülterek kararlı kılar."),
    ("lasso", "Lasso", "Doğrusal, gereksiz sütunları sıfıra çekebilir."),
    ("knn", "En yakın komşular", "Benzer kayıtların ortalamasına bakar."),
    ("tree", "Karar ağacı", "Tek ağaç; kuralları okunabilir ama aşırı uyuma yatkın."),
    ("forest", "Rastgele orman", "Çok sayıda ağacın ortalaması; güçlü ve kararlı."),
    ("extra", "Aşırı rastgele ağaçlar", "Ormana benzer, daha rastgele bölmeler."),
    (
        "boosting",
        "Gradyan artırma",
        "Ağaçları sırayla hataya göre ekler; çoğu tabloda güçlü.",
    ),
]
# Kuruluysa eklenen isteğe bağlı kütüphaneler (zorunlu değildir).
OPTIONAL = [
    ("lightgbm", "LightGBM", "lightgbm"),
    ("xgboost", "XGBoost", "xgboost"),
    ("catboost", "CatBoost", "catboost"),
]


def available_optional():
    return [key for key, _, module in OPTIONAL if importlib.util.find_spec(module)]


def candidates(classification):
    base = list(CLASSIFIERS if classification else REGRESSORS)
    for key, label, _ in OPTIONAL:
        if key in available_optional():
            base.append(
                (key, label, "İsteğe bağlı kütüphane; kurulu olduğu için eklendi.")
            )
    return base


def _scaled(model):
    return Pipeline([("scale", StandardScaler()), ("model", model)])


def estimator(key, classification, seed):
    if classification:
        if key == "dummy":
            return DummyClassifier(strategy="most_frequent")
        if key == "logistic":
            return _scaled(LogisticRegression(max_iter=1000, random_state=seed))
        if key == "knn":
            return _scaled(KNeighborsClassifier(n_neighbors=15))
        if key == "tree":
            return DecisionTreeClassifier(
                max_depth=8, min_samples_leaf=3, random_state=seed
            )
        if key == "forest":
            return RandomForestClassifier(
                n_estimators=150, min_samples_leaf=2, n_jobs=1, random_state=seed
            )
        if key == "extra":
            return ExtraTreesClassifier(
                n_estimators=150, min_samples_leaf=2, n_jobs=1, random_state=seed
            )
        if key == "boosting":
            return HistGradientBoostingClassifier(random_state=seed)
        if key == "lightgbm":
            from lightgbm import LGBMClassifier

            return LGBMClassifier(random_state=seed, verbose=-1, n_jobs=1)
        if key == "xgboost":
            from xgboost import XGBClassifier

            return XGBClassifier(random_state=seed, n_jobs=1)
        if key == "catboost":
            from catboost import CatBoostClassifier

            return CatBoostClassifier(
                random_seed=seed,
                verbose=0,
                thread_count=1,
                # Çalışma klasörüne catboost_info/ yazılmasın.
                allow_writing_files=False,
            )
    else:
        if key == "dummy":
            return DummyRegressor(strategy="mean")
        if key == "linear":
            return LinearRegression()
        if key == "ridge":
            return _scaled(Ridge(alpha=1.0))
        if key == "lasso":
            return _scaled(Lasso(alpha=0.01, max_iter=5000))
        if key == "knn":
            return _scaled(KNeighborsRegressor(n_neighbors=15))
        if key == "tree":
            return DecisionTreeRegressor(
                max_depth=8, min_samples_leaf=3, random_state=seed
            )
        if key == "forest":
            return RandomForestRegressor(
                n_estimators=150, min_samples_leaf=2, n_jobs=1, random_state=seed
            )
        if key == "extra":
            return ExtraTreesRegressor(
                n_estimators=150, min_samples_leaf=2, n_jobs=1, random_state=seed
            )
        if key == "boosting":
            return HistGradientBoostingRegressor(random_state=seed)
        if key == "lightgbm":
            from lightgbm import LGBMRegressor

            return LGBMRegressor(random_state=seed, verbose=-1, n_jobs=1)
        if key == "xgboost":
            from xgboost import XGBRegressor

            return XGBRegressor(random_state=seed, n_jobs=1)
        if key == "catboost":
            from catboost import CatBoostRegressor

            return CatBoostRegressor(
                random_seed=seed,
                verbose=0,
                thread_count=1,
                # Çalışma klasörüne catboost_info/ yazılmasın.
                allow_writing_files=False,
            )
    raise ProjectError(f"Bilinmeyen aday: {key}")


class _Encoded:
    """Sınıf etiketlerini 0..k-1 tamsayılarına çevirir (XGBoost metin etiket almaz)."""

    def __init__(self, labels):
        self.labels = list(labels)
        self.index = {v: i for i, v in enumerate(self.labels)}

    def encode(self, y):
        return np.array([self.index[v] for v in y])

    def decode(self, values):
        return np.array([self.labels[int(v)] for v in values])


def _model(p, seed, max_cells, key, classification):
    model = pipeline(p, "most_frequent" if classification else "mean", seed, max_cells)
    model.steps[-1] = ("baseline", estimator(key, classification, seed))
    return model


def metrics(y, pred, classification):
    if classification:
        return dict(
            accuracy=float(accuracy_score(y, pred)),
            balanced_accuracy=float(balanced_accuracy_score(y, pred)),
            f1_macro=float(f1_score(y, pred, average="macro", zero_division=0)),
        )
    return dict(
        mae=float(mean_absolute_error(y, pred)),
        rmse=float(math.sqrt(mean_squared_error(y, pred))),
        r2=float(r2_score(y, pred)) if len(set(np.round(y, 12))) > 1 else None,
    )


PRIMARY = {True: ("f1_macro", "maximize"), False: ("mae", "minimize")}
METRIC_LABELS = dict(
    accuracy="Doğruluk",
    balanced_accuracy="Dengeli doğruluk",
    f1_macro="F1 (makro)",
    mae="Ortalama mutlak hata",
    rmse="Kök ortalama kare hata",
    r2="R²",
)


def _fit_predict(p, seed, max_cells, key, classification, encoder, frame, y, a, b):
    model = _model(p, seed, max_cells, key, classification)
    # LightGBM ve sklearn HistGradientBoosting varsayılanı küçük katta hiç bölmez.
    if key == "lightgbm":
        model.steps[-1][1].set_params(min_child_samples=small_sample_leaf(len(a)))
    elif key == "boosting":
        model.steps[-1][1].set_params(min_samples_leaf=small_sample_leaf(len(a)))
    target = encoder.encode(y[a]) if encoder else y[a]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        model.fit(frame[a.tolist()], target)
        pred = model.predict(frame[b.tolist()])
    if encoder:
        pred = encoder.decode(np.asarray(pred).ravel())
    return model, np.asarray(pred).ravel()


def _score(model, X, classification, focus_index):
    """Tek kayıt açıklaması için sayısal çıktı: odak sınıf olasılığı ya da tahmin."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        if classification:
            if hasattr(model, "predict_proba"):
                return np.asarray(model.predict_proba(X), dtype=float)[:, focus_index]
            return None
        return np.asarray(model.predict(X), dtype=float).ravel()


def screen(request, parameters, workspace, control=None):
    started = time.monotonic()
    control = control or Control()
    control.check()
    p = request["preparation"]
    protocol = parameters.get("protocol") or {}
    spec = ValidationSpec.from_dict(protocol)
    method, _strategy, _reason = spec.resolved(p)
    fresh = prepare(request, p["spec"], workspace, control)
    if fresh["blockers"]:
        raise ProjectError(
            "Hazırlık engellerini çözün: "
            + "; ".join(
                r["reason"] for r in fresh["risks"] if r["severity"] == "blocker"
            )
        )
    if fresh["spec"] != p["spec"] or {
        k: v for k, v in fresh["plan"].items() if k != "version_id"
    } != {k: v for k, v in p["plan"].items() if k != "version_id"}:
        raise ProjectError("Hazırlama pipeline tarifi güncel kaynakla uyuşmuyor.")
    p = dict(fresh, plan=p["plan"], columns=request["columns"])
    if p["spec"].get("text"):
        raise ProjectError(
            "Hızlı tarama metin hazırlığını desteklemiyor; resmî karşılaştırmayı kullanın."
        )
    frame, y, groups, times, _excluded, names, classification = load_frame(request, p)
    if len(frame) > ROW_LIMIT:
        raise ProjectError(
            f"Hızlı tarama en fazla {ROW_LIMIT:,} uygun kayıtla çalışır; daha küçük bir veri sürümü seçin.".replace(
                ",", "."
            )
        )
    plan, (train, val, development, _test, folds) = split_plan(
        frame["__vu_row_id"].to_list(),
        y,
        groups,
        times,
        spec,
        method,
        classification,
        request["version_id"],
        request["fingerprint"],
        allow_missing_test_class=True,
    )
    seed = spec.seed
    max_cells = min(4000000, control.budget.ram_bytes // 64)
    labels = sorted(set(y)) if classification else []
    encoder = _Encoded(labels) if classification else None
    primary, direction = PRIMARY[classification]
    requested = parameters.get("candidates") or []
    pool = [c for c in candidates(classification) if not requested or c[0] in requested]
    rows, skipped = [], []
    total = len(pool) * len(folds)
    for position, (key, label, note) in enumerate(pool):
        done = position * len(folds)
        if key == "knn" and len(development) > KNN_ROW_LIMIT:
            skipped.append(
                dict(
                    key=key,
                    label=label,
                    reason="Çok kayıt var; en yakın komşular yavaş kalır.",
                )
            )
            continue
        fold_metrics, seconds = [], 0.0
        try:
            for a, b in folds:
                control.check()
                control.progress(f"Hızlı tarama: {label}", done, total)
                t0 = time.monotonic()
                _, pred = _fit_predict(
                    p, seed, max_cells, key, classification, encoder, frame, y, a, b
                )
                seconds += time.monotonic() - t0
                fold_metrics.append(metrics(y[b], pred, classification))
                done += 1
        except ProjectError:
            raise
        except (ValueError, TypeError, MemoryError) as error:
            skipped.append(
                dict(
                    key=key,
                    label=label,
                    reason=f"Bu veriyle eğitilemedi ({type(error).__name__}).",
                )
            )
            continue
        summary = {}
        for name in fold_metrics[0]:
            values = [m[name] for m in fold_metrics if m[name] is not None]
            summary[name] = dict(
                mean=float(np.mean(values)) if values else None,
                std=float(np.std(values)) if len(values) > 1 else 0.0,
            )
        rows.append(
            dict(
                key=key,
                label=label,
                note=note,
                metrics=summary,
                fit_seconds=seconds / len(folds),
                folds=len(fold_metrics),
            )
        )
    if not rows:
        raise ProjectError("Hiçbir aday bu veriyle eğitilemedi.")

    def order(row):
        value = row["metrics"][primary]["mean"]
        if value is None:
            return (math.inf, row["fit_seconds"])
        return (-value if direction == "maximize" else value, row["fit_seconds"])

    rows.sort(key=order)
    for rank, row in enumerate(rows, start=1):
        row["rank"] = rank
    baseline = next((r for r in rows if r["key"] == "dummy"), None)
    best = rows[0]
    explanation = explain(
        p,
        seed,
        max_cells,
        best["key"],
        classification,
        encoder,
        frame,
        y,
        train,
        val,
        names,
        labels,
        parameters.get("focus_class") or "",
        control,
    )
    return dict(
        schema="ModelScreening/v1",
        dataset_version=request["version_id"],
        preparation_version=p["plan"]["version_id"],
        purpose="classification" if classification else "regression",
        target=names[p["spec"]["target"]],
        primary_metric=primary,
        primary_label=METRIC_LABELS[primary],
        direction=direction,
        metric_labels={
            k: METRIC_LABELS[k]
            for k in (
                ("accuracy", "balanced_accuracy", "f1_macro")
                if classification
                else ("mae", "rmse", "r2")
            )
        },
        split=dict(
            method=plan.get("method", method),
            development_n=len(development),
            train_n=len(train),
            validation_n=len(val),
            folds=len(folds),
            test_used=False,
        ),
        models=rows,
        skipped=skipped,
        best=best["key"],
        best_label=best["label"],
        beats_baseline=bool(
            baseline
            and best["key"] != "dummy"
            and best["metrics"][primary]["mean"] is not None
            and baseline["metrics"][primary]["mean"] is not None
            and (
                best["metrics"][primary]["mean"] > baseline["metrics"][primary]["mean"]
                if direction == "maximize"
                else best["metrics"][primary]["mean"]
                < baseline["metrics"][primary]["mean"]
            )
        ),
        optional_libraries=[
            label for key, label, _ in OPTIONAL if key in available_optional()
        ],
        explanation=explanation,
        notes=[
            "Bu hızlı tarama keşif içindir: yalnız geliştirme bölümü kullanılır, final test okunmaz ve sonuç projeye kaydedilmez.",
            "Seçtiğin modeli resmî olarak karşılaştırıp kaydetmek için aşağıdaki «Modelleri karşılaştır ve kaydet» adımını kullan.",
            "Sütun önemi ve tek kayıt açıklaması neden-sonuç göstermez; modelin bu veride neye dayandığını özetler.",
        ],
        elapsed_seconds=time.monotonic() - started,
    )


def explain(
    p,
    seed,
    max_cells,
    key,
    classification,
    encoder,
    frame,
    y,
    train,
    val,
    names,
    labels,
    focus_class,
    control,
):
    """En iyi adayı eğitim bölümünde fit eder, doğrulama bölümünde açıklar.

    - Sütun önemi: bir sütunun değerleri karıştırılınca doğrulama skoru ne kadar kötüleşir
      (permütasyon önemi, 3 tekrar ortalaması).
    - Tek kayıt açıklaması: kaydın her sütunu, eğitimden alınan tipik değerlerle
      değiştirilince tahmin ne kadar değişir (sütun başına ortalama etki).
    """
    control.check()
    control.progress("Model açıklaması", 0, 1)
    model, pred = _fit_predict(
        p, seed, max_cells, key, classification, encoder, frame, y, train, val
    )
    primary, direction = PRIMARY[classification]
    base_score = metrics(y[val], pred, classification)[primary]
    feature_names = [names[c] for c in p["spec"]["features"]][:FEATURE_LIMIT]
    rng = np.random.default_rng(seed)
    held = frame[val.tolist()]

    def predict(X):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            out = np.asarray(model.predict(X)).ravel()
        return encoder.decode(out) if encoder else out

    importance = []
    for name in feature_names:
        control.check()
        drops = []
        for _ in range(PERMUTATION_REPEATS):
            shuffled = held.with_columns(
                held[name].gather(rng.permutation(len(held))).alias(name)
            )
            score = metrics(y[val], predict(shuffled), classification)[primary]
            drops.append(
                base_score - score if direction == "maximize" else score - base_score
            )
        importance.append(
            dict(name=name, drop=float(np.mean(drops)), spread=float(np.std(drops)))
        )
    importance.sort(key=lambda r: -r["drop"])
    top = max((abs(r["drop"]) for r in importance), default=0.0) or 1.0
    for r in importance:
        r["share"] = r["drop"] / top

    focus = None
    focus_index = 0
    if classification:
        counts = {v: int((y[train] == v).sum()) for v in labels}
        focus = (
            focus_class
            if focus_class in labels
            else min(labels, key=lambda v: (counts[v], v))
        )
        focus_index = labels.index(focus)
    can_score = _score(model, held[:1], classification, focus_index) is not None
    records = []
    if can_score:
        background = frame[train.tolist()]
        if len(background) > BACKGROUND_ROWS:
            background = background[
                np.sort(
                    rng.choice(len(background), BACKGROUND_ROWS, replace=False)
                ).tolist()
            ]
        k = len(background)
        picks = list(range(min(EXPLAIN_RECORDS, len(held))))
        for i in picks:
            control.check()
            record = held[i : i + 1]
            blocks = []
            for name in feature_names:
                repeated = pl.concat([record] * k)
                blocks.append(repeated.with_columns(background[name].alias(name)))
            values = _score(model, pl.concat(blocks), classification, focus_index)
            own = float(_score(model, record, classification, focus_index)[0])
            contributions = []
            for j, name in enumerate(feature_names):
                effect = own - float(np.mean(values[j * k : (j + 1) * k]))
                raw = record[name][0]
                contributions.append(
                    dict(
                        name=name,
                        value=None if raw is None else str(raw),
                        effect=effect,
                    )
                )
            contributions.sort(key=lambda r: -abs(r["effect"]))
            records.append(
                dict(
                    row_id=str(record["__vu_row_id"][0]),
                    actual=str(y[val][i]),
                    predicted=str(pred[i]),
                    score=own,
                    contributions=contributions[:8],
                )
            )
    return dict(
        model=key,
        fitted_on="train",
        explained_on="validation",
        validation_score=float(base_score),
        importance=importance,
        focus_class=focus,
        score_label=(f"«{focus}» olasılığı" if classification else "tahmin"),
        records=records,
        records_note=(
            "Bu model olasılık vermediği için tek kayıt açıklaması yapılamadı."
            if not can_score
            else f"Doğrulama bölümünden ilk {len(records)} kayıt; her sütun eğitimden {BACKGROUND_ROWS} tipik değerle değiştirilerek etkisi ölçüldü."
        ),
        features_shown=len(feature_names),
        features_total=len(p["spec"]["features"]),
    )
