"""Lazy CPU optional adapters. No downloads, GPU, implicit encoding or unsafe save.

Kayıt: kütüphane nesnesi skops'a hiç verilmez. Eğitilmiş model her kütüphanenin
kendi veri biçimine (LightGBM metin, XGBoost JSON, CatBoost JSON) çevrilir ve
paketin içinde düz bayt olarak durur. Açılışta önce Python tarafında biçim,
boyut ve sürüm denetlenir; kütüphanenin okuyucusu ancak paket şeması
(validate_estimator) geçtikten sonra çalışır. pickle/joblib yolu yoktur.
"""

import json
import os
import tempfile

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator

from veri_ufku.modeling.family_contracts import (
    OPTIONAL_FAMILIES,
    FamilyOptions,
    available,
    small_sample_leaf,
)
from veri_ufku.storage.project_model import ProjectError

NATIVE_FORMATS = dict(
    lightgbm="lightgbm-text", xgboost="xgboost-json", catboost="catboost-json"
)
MAX_NATIVE_BYTES = 96 * 1024**2


def library_version(method):
    module = __import__(method)
    return str(module.__version__)


class _LightGBMBooster:
    """Kaydedilmiş LightGBM metninden açılan Booster için sklearn benzeri yüz."""

    def __init__(self, booster, classes):
        self.booster, self.classes = booster, classes

    def predict_proba(self, frame):
        p = np.asarray(self.booster.predict(frame))
        return np.column_stack([1 - p, p]) if p.ndim == 1 else p

    def predict(self, frame):
        if self.classes is None:
            return np.asarray(self.booster.predict(frame))
        return np.asarray(self.classes)[np.argmax(self.predict_proba(frame), axis=1)]


def lightgbm_min_child_samples(rows):
    """LightGBM varsayılanı (20) 40 kaydın altında hiç bölme yapmaz; bkz. small_sample_leaf."""
    return small_sample_leaf(rows)


class OptionalNative(BaseEstimator):
    def __init__(self, method, purpose, options, seed, categorical_mask):
        self.method, self.purpose, self.options, self.seed, self.categorical_mask = (
            method,
            purpose,
            options,
            seed,
            categorical_mask,
        )

    def _frame(self, X, fitting=False):
        if hasattr(X, "toarray"):
            raise ProjectError(
                "Optional native categorical adapter dense-only; implicit densification yok."
            )
        values = np.asarray(X, dtype=float)
        frame = pd.DataFrame(values, columns=[f"f_{i}" for i in range(values.shape[1])])
        if fitting:
            self.category_ranges_ = {}
        for i, is_cat in enumerate(self.categorical_mask):
            if not is_cat:
                continue
            if fitting:
                self.category_ranges_[i] = list(range(int(np.nanmax(values[:, i])) + 1))
            if self.method == "catboost":
                frame[frame.columns[i]] = (
                    frame.iloc[:, i]
                    .map(
                        lambda v: (
                            "__native_missing__"
                            if pd.isna(v)
                            else "category_" + str(int(v))
                        )
                    )
                    .astype(object)
                )
            else:
                frame[frame.columns[i]] = pd.Categorical(
                    frame.iloc[:, i], categories=self.category_ranges_[i]
                )
        return frame

    def fit(self, X, y, sample_weight=None):
        ready, reason = available(self.method)
        if not ready:
            raise ProjectError(reason)
        o = self.options
        classification = self.purpose == "classification"
        if self.method == "xgboost":
            from xgboost import XGBClassifier, XGBRegressor

            self.model_ = (XGBClassifier if classification else XGBRegressor)(
                n_estimators=o.trees,
                max_depth=o.depth,
                learning_rate=o.learning_rate,
                random_state=self.seed,
                n_jobs=1,
                tree_method="hist",
                device="cpu",
                enable_categorical=True,
                verbosity=0,
            )
        elif self.method == "lightgbm":
            from lightgbm import LGBMClassifier, LGBMRegressor

            self.model_ = (LGBMClassifier if classification else LGBMRegressor)(
                n_estimators=o.trees,
                max_depth=o.depth,
                learning_rate=o.learning_rate,
                random_state=self.seed,
                n_jobs=1,
                device_type="cpu",
                verbosity=-1,
                min_child_samples=lightgbm_min_child_samples(len(X)),
            )
        elif self.method == "catboost":
            from catboost import CatBoostClassifier, CatBoostRegressor

            self.model_ = (CatBoostClassifier if classification else CatBoostRegressor)(
                iterations=o.trees,
                depth=o.depth,
                learning_rate=o.learning_rate,
                random_seed=self.seed,
                thread_count=1,
                task_type="CPU",
                verbose=False,
                allow_writing_files=False,
                cat_features=[i for i, c in enumerate(self.categorical_mask) if c],
            )
        else:
            raise ProjectError("Optional model bilinmiyor.")
        self.model_.fit(
            self._frame(X, True),
            y,
            **({"sample_weight": sample_weight} if sample_weight is not None else {}),
        )
        return self

    def _live(self):
        if getattr(self, "model_", None) is None:
            raise ProjectError(
                "İsteğe bağlı model paketi doğrulanmadan tahmin yapılamaz."
            )
        return self.model_

    def predict(self, X):
        return np.asarray(self._live().predict(self._frame(X))).reshape(-1)

    def predict_proba(self, X):
        return self._live().predict_proba(self._frame(X))

    # --- Güvenli kayıt: yalnız kütüphanenin kendi veri biçimi -----------------

    def _export(self):
        if self.method == "lightgbm":
            return self.model_.booster_.model_to_string().encode("utf-8")
        if self.method == "xgboost":
            return bytes(self.model_.get_booster().save_raw("json"))
        if self.method == "catboost":
            with tempfile.TemporaryDirectory() as folder:
                path = os.path.join(folder, "model.json")
                self.model_.save_model(path, format="json")
                with open(path, "rb") as f:
                    return f.read()
        raise ProjectError("Optional model bilinmiyor.")

    def __getstate__(self):
        state = super().__getstate__()
        state = dict(state)
        live = state.pop("model_", None)
        native = getattr(self, "native_model_", None)
        if live is not None:
            native = self._export()
            state["native_classes_"] = (
                [int(v) for v in np.asarray(live.classes_)]
                if self.purpose == "classification"
                else None
            )
            state["native_version_"] = library_version(self.method)
        if native is None:
            raise ProjectError("Eğitilmemiş isteğe bağlı model kaydedilemez.")
        state["native_model_"] = bytes(native)
        state["native_format_"] = NATIVE_FORMATS[self.method]
        if isinstance(state.get("options"), FamilyOptions):
            state["options"] = state["options"].data()
        state["category_ranges_"] = {
            str(k): [int(v) for v in values]
            for k, values in state.get("category_ranges_", {}).items()
        }
        return state

    def __setstate__(self, state):
        state = dict(state)
        if "native_model_" in state:
            # Paketten açılış: kütüphane okuyucusu burada ÇALIŞMAZ; restore()
            # yalnız validate_estimator şemayı kabul ettikten sonra çağrılır.
            if not isinstance(state.get("options"), dict):
                raise ProjectError("İsteğe bağlı model seçenekleri geçersiz.")
            state["options"] = FamilyOptions.from_dict(state["options"])
            ranges = state.get("category_ranges_")
            if not isinstance(ranges, dict):
                raise ProjectError("İsteğe bağlı model kategori aralığı geçersiz.")
            state["category_ranges_"] = {int(k): v for k, v in ranges.items()}
            state["model_"] = None
        super().__setstate__(state)

    def restore(self):
        """Doğrulanmış paketteki yerel model verisini kütüphaneyle açar."""
        if getattr(self, "model_", None) is not None:
            return self
        native = getattr(self, "native_model_", None)
        classification = self.purpose == "classification"
        classes = getattr(self, "native_classes_", None)
        if (
            self.method not in OPTIONAL_FAMILIES
            or self.purpose not in ("classification", "regression")
            or type(native) is not bytes
            or not 0 < len(native) <= MAX_NATIVE_BYTES
            or getattr(self, "native_format_", None) != NATIVE_FORMATS[self.method]
            or (classes is None) == classification
            or classes is not None
            and (
                type(classes) is not list
                or classes != list(range(len(classes)))
                or len(classes) < 2
            )
        ):
            raise ProjectError("İsteğe bağlı model paketi şeması geçersiz.")
        ready, reason = available(self.method)
        if not ready:
            raise ProjectError(reason)
        if getattr(self, "native_version_", None) != library_version(self.method):
            raise ProjectError(
                "Model paketi sürüm uyumsuzluğu; otomatik migrasyon/refit yok."
            )
        width = len(self.categorical_mask)
        if self.method == "lightgbm":
            text = native.decode("utf-8")
            if not text.startswith("tree\nversion=") or "\x00" in text:
                raise ProjectError("LightGBM model metni geçersiz.")
            from lightgbm import Booster

            booster = Booster(model_str=text)
            if booster.num_feature() != width:
                raise ProjectError("LightGBM özellik sayısı uyuşmuyor.")
            model = _LightGBMBooster(booster, classes)
        elif self.method == "xgboost":
            document = json.loads(native)
            objective = document["learner"]["objective"]["name"]
            if classification != (
                objective.startswith("binary:") or objective.startswith("multi:")
            ):
                raise ProjectError("XGBoost amaç fonksiyonu uyuşmuyor.")
            from xgboost import XGBClassifier, XGBRegressor

            model = (XGBClassifier if classification else XGBRegressor)()
            model.load_model(bytearray(native))
            if model.get_booster().num_features() != width:
                raise ProjectError("XGBoost özellik sayısı uyuşmuyor.")
        else:
            document = json.loads(native)
            if not isinstance(document, dict) or "oblivious_trees" not in document:
                raise ProjectError("CatBoost model belgesi geçersiz.")
            from catboost import CatBoostClassifier, CatBoostRegressor

            model = (CatBoostClassifier if classification else CatBoostRegressor)()
            with tempfile.TemporaryDirectory() as folder:
                path = os.path.join(folder, "model.json")
                with open(path, "wb") as f:
                    f.write(native)
                model.load_model(path, format="json")
            if len(model.feature_names_) != width:
                raise ProjectError("CatBoost özellik sayısı uyuşmuyor.")
        if classification:
            found = [int(v) for v in np.asarray(getattr(model, "classes_", classes))]
            if found != classes:
                raise ProjectError("İsteğe bağlı model sınıf sırası uyuşmuyor.")
        self.model_ = model
        return self


def estimator(method, purpose, options, seed, categorical_mask):
    return OptionalNative(method, purpose, options, seed, categorical_mask)


def ranking_estimator(spec, options, seed):
    """Only reachable with validated RankingSpec; ordinary classifier objective rejected."""
    if spec.method not in OPTIONAL_FAMILIES:
        raise ProjectError("Ranking optional backend gerektirir.")
    ready, reason = available(spec.method)
    if not ready:
        raise ProjectError(reason)
    if spec.method == "xgboost":
        from xgboost import XGBRanker

        return XGBRanker(
            objective="rank:ndcg",
            n_estimators=options.trees,
            max_depth=options.depth,
            random_state=seed,
            n_jobs=1,
            device="cpu",
            tree_method="hist",
        )
    if spec.method == "lightgbm":
        from lightgbm import LGBMRanker

        return LGBMRanker(
            objective="lambdarank",
            n_estimators=options.trees,
            max_depth=options.depth,
            random_state=seed,
            n_jobs=1,
            device_type="cpu",
            verbosity=-1,
        )
    from catboost import CatBoostRanker

    return CatBoostRanker(
        loss_function="YetiRank:mode=NDCG",
        iterations=options.trees,
        depth=options.depth,
        random_seed=seed,
        thread_count=1,
        task_type="CPU",
        verbose=False,
        allow_writing_files=False,
    )


def ranking_schema(spec, frame, columns, train_query_ids, evaluation_query_ids):
    spec.validate(columns)
    names = {c["id"]: c["name"] for c in columns}
    relevance = frame[names[spec.relevance]]
    query = frame[names[spec.query_group]]
    if (
        relevance.null_count()
        or not relevance.dtype.is_numeric()
        or query.null_count()
        or frame["__vu_row_id"].n_unique() != len(frame)
    ):
        raise ProjectError("Ranking relevance/query/RowId şeması geçersiz.")
    values = relevance.to_numpy()
    if (
        not np.isfinite(values).all()
        or np.any(values < 0)
        or np.any(values != np.floor(values))
    ):
        raise ProjectError("NDCG relevance non-negative integer olmalı.")
    if set(train_query_ids) & set(evaluation_query_ids) or not set(
        train_query_ids
    ) | set(evaluation_query_ids) <= set(query.to_list()):
        raise ProjectError("Ranking query grupları ayrık ve kaynakta mevcut olmalı.")
    return dict(
        schema="RankingSpec/v1",
        objective=spec.objective,
        query_group=spec.query_group,
        relevance=spec.relevance,
        train_query_ids=list(train_query_ids),
        evaluation_query_ids=list(evaluation_query_ids),
        row_ids=frame["__vu_row_id"].to_list(),
        fit_policy="whole query groups; separate NDCG evaluator, no ordinary classification",
    )
