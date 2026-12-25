"""Declarative bounded conditional search; no user callbacks or executable distributions."""

import hashlib
import itertools
import math
import platform
import sys
from dataclasses import asdict, dataclass, field
from importlib.metadata import PackageNotFoundError, version
from importlib.util import find_spec
from pathlib import Path

from veri_ufku.modeling.family_contracts import (
    FAMILY_METHODS,
    OPTIONAL_FAMILIES,
    REGRESSION_FAMILIES,
    FamilyOptions,
)
from veri_ufku.modeling.validation import digest
from veri_ufku.storage.project_model import ProjectError

SEARCH_METHODS = ("grid", "random", "bayesian")
LIMIT_NAMES = {
    "trials": "Deneme sayısı",
    "attempts": "En çok deneme hakkı",
    "inner_folds": "İç parça sayısı",
    "seed": "Rastgelelik numarası",
    "prune_after_folds": "Erken bırakma parçası",
    "patience": "Bekleme",
}
TUNABLE = {
    "depth": (
        "decision_tree",
        "random_forest",
        "extra_trees",
        "gradient_boosting",
        "hist_gradient",
        "bagging",
        "voting",
        "stacking",
    ),
    "trees": ("random_forest", "extra_trees", "gradient_boosting", "hist_gradient"),
    "max_features": ("random_forest",),
    "alpha": ("elasticnet", "lasso", "sgd", "multinomial_nb", "voting", "stacking"),
    "l1_ratio": ("elasticnet", "sgd", "voting", "stacking"),
    "C": ("elasticnet", "lasso", "svm", "voting", "stacking"),
    "neighbors": ("knn",),
    "kernel": ("svm",),
    "learning_rate": ("gradient_boosting", "hist_gradient"),
    "scaling": FAMILY_METHODS,
    "max_iter": ("elasticnet", "lasso", "sgd", "svm", "voting", "stacking"),
}


def environment():
    root = Path(__file__).parent
    engine = hashlib.sha256()
    for name in (
        "search.py",
        "search_contracts.py",
        "validation.py",
        "families.py",
        "preparation.py",
        "baseline.py",
        "contracts.py",
    ):
        engine.update(name.encode())
        engine.update((root / name).read_bytes())
    out = {
        "search_engine": "SearchRun/v1",
        "engine_sha256": engine.hexdigest(),
        "python": sys.version,
        "architecture": platform.machine(),
    }
    for name in ("scikit-learn", "numpy", "polars", "scipy", "optuna"):
        try:
            out[name] = version(name)
        except PackageNotFoundError:
            out[name] = "absent"
    return out


def backend_available(method):
    return method != "bayesian" or find_spec("optuna") is not None


@dataclass(frozen=True)
class SearchSpec:
    method: str = "random"
    space: dict = field(
        default_factory=lambda: {
            "methods": ["decision_tree"],
            "parameters": [{"name": "depth", "values": [2, 4]}],
        }
    )
    options: dict = field(default_factory=lambda: FamilyOptions().data())
    trials: int = 2
    attempts: int = 60
    inner_folds: int = 2
    seed: int = 49
    metric: str = "auto"
    constraints: dict = field(default_factory=dict)
    wall_seconds: float = 120
    ram_bytes: int = 2 * 1024**3
    concurrency: int = 1
    prune_after_folds: int = 0
    prune_loss_above: float = 1000000
    early_stopping: bool = False
    patience: int = 1
    curves: bool = True
    calibration: bool = False

    @classmethod
    def from_dict(cls, value, require_backend=True):
        if not isinstance(value, dict):
            raise ProjectError("Arama ayarları okunamadı.")
        try:
            result = cls(**value)
        except TypeError:
            raise ProjectError("Arama ayarlarında tanınmayan bir alan var.") from None
        result.validate(require_backend)
        return result

    def data(self):
        return asdict(self)

    def validate(self, require_backend=True):
        if self.method not in SEARCH_METHODS:
            raise ProjectError("Arama yöntemi olarak ızgara, rastgele ya da Bayes seç.")
        if require_backend and not backend_available(self.method):
            raise ProjectError(
                "Bayes yöntemi için Optuna eklentisi gerekir. Izgara ya da rastgele yöntemini seç."
            )
        for name, low, high in (
            ("trials", 1, 12),
            ("attempts", 1, 200),
            ("inner_folds", 2, 4),
            ("seed", 0, 2**32 - 1),
            ("prune_after_folds", 0, 3),
            ("patience", 1, 3),
        ):
            v = getattr(self, name)
            if type(v) is not int or not low <= v <= high:
                raise ProjectError(
                    f"{LIMIT_NAMES.get(name, name)} {low} ile {high} arasında olmalı."
                )
        if self.concurrency != 1 or type(self.concurrency) is not int:
            raise ProjectError(
                "Denemeler sırayla çalışır; aynı anda birden çok deneme desteklenmiyor."
            )
        if (
            type(self.ram_bytes) is not int
            or not 64 * 1024**2 <= self.ram_bytes <= 8 * 1024**3
        ):
            raise ProjectError("Bellek sınırı 64 MB ile 8 GB arasında olmalı.")
        if (
            type(self.wall_seconds) not in (int, float)
            or not math.isfinite(self.wall_seconds)
            or not 1 <= self.wall_seconds <= 600
        ):
            raise ProjectError("Süre sınırı 1 ile 600 saniye arasında olmalı.")
        if type(self.prune_loss_above) not in (int, float) or not math.isfinite(
            self.prune_loss_above
        ):
            raise ProjectError("Erken bırakma sınırı bir sayı olmalı.")
        if self.prune_after_folds >= self.inner_folds:
            raise ProjectError(
                "Erken bırakma, iç parça sayısından önce devreye girmeli."
            )
        if (
            any(
                type(v) is not bool
                for v in (self.early_stopping, self.curves, self.calibration)
            )
            or self.calibration
        ):
            raise ProjectError("Olasılık ayarı (kalibrasyon) aramaya katılamaz.")
        FamilyOptions.from_dict(self.options)
        if not isinstance(self.constraints, dict) or set(self.constraints) - {
            "max_rmse",
            "min_accuracy",
        }:
            raise ProjectError(
                "Ek koşul yalnız en yüksek hata ya da en düşük doğruluk olabilir."
            )
        for name, value in self.constraints.items():
            if (
                type(value) not in (int, float)
                or not math.isfinite(value)
                or value < 0
                or name == "min_accuracy"
                and value > 1
            ):
                raise ProjectError(
                    "Ek koşulun değeri geçersiz. Hata 0 ya da büyük, doğruluk 0 ile 1 arasında olmalı."
                )

    def candidates(self, purpose, require_backend=True):
        self.validate(require_backend)
        metrics = (
            ("mae", "rmse") if purpose == "regression" else ("accuracy", "f1_macro")
        )
        if self.metric != "auto" and self.metric not in metrics:
            raise ProjectError("Seçilen ölçü bu hedef türüne uymuyor.")
        if (
            purpose == "regression"
            and "min_accuracy" in self.constraints
            or purpose == "classification"
            and "max_rmse" in self.constraints
        ):
            raise ProjectError("Ek koşul bu hedef türüne uymuyor.")
        if not isinstance(self.space, dict) or set(self.space) != {
            "methods",
            "parameters",
        }:
            raise ProjectError("Denenecek modeller ve ayarlar okunamadı.")
        methods = self.space["methods"]
        allowed = REGRESSION_FAMILIES if purpose == "regression" else FAMILY_METHODS
        if (
            not isinstance(methods, list)
            or not 1 <= len(methods) <= 4
            or len(set(methods)) != len(methods)
            or any(m not in allowed or m in OPTIONAL_FAMILIES for m in methods)
        ):
            raise ProjectError(
                "En az bir, en çok dört model seç. Eklentiyle gelen modeller aramaya katılmaz."
            )
        parameters = self.space["parameters"]
        if not isinstance(parameters, list) or len(parameters) > 5:
            raise ProjectError("En çok beş ayar aranabilir.")
        seen = set()
        for p in parameters:
            if (
                not isinstance(p, dict)
                or set(p) - {"name", "values", "when"}
                or not {"name", "values"} <= set(p)
                or p["name"] not in TUNABLE
                or p["name"] in seen
            ):
                raise ProjectError("Tanınmayan ya da iki kez yazılmış bir ayar var.")
            seen.add(p["name"])
            when = p.get("when", {})
            if (
                not isinstance(when, dict)
                or set(when) - {"method", "purpose"}
                or any(not isinstance(v, list) or not v for v in when.values())
            ):
                raise ProjectError("Bir ayarın when koşulu okunamadı.")
            if (
                "method" in when
                and not set(when["method"]) <= set(methods)
                or "purpose" in when
                and not set(when["purpose"]) <= {"regression", "classification"}
            ):
                raise ProjectError(
                    "Bir ayarın when koşulunda tanınmayan bir model var."
                )
            values = p["values"]
            if (
                not isinstance(values, list)
                or not 1 <= len(values) <= 10
                or len({digest(v) for v in values}) != len(values)
                or any(type(v) not in (int, float, str) for v in values)
            ):
                raise ProjectError(
                    "Her ayar için birbirinden farklı 1 ile 10 değer yaz."
                )
        pool = []
        for method in methods:
            active = [
                p
                for p in parameters
                if method in p.get("when", {}).get("method", methods)
                and purpose in p.get("when", {}).get("purpose", [purpose])
            ]
            if any(method not in TUNABLE[p["name"]] for p in active):
                raise ProjectError(
                    "Bir ayar seçili modellerin hepsinde yok; when koşuluyla modeli belirt."
                )
            if self.early_stopping and method != "gradient_boosting":
                raise ProjectError(
                    "Erken durdurma yalnız gradyan artırma modelinde çalışır."
                )
            for p in active:
                if (
                    p["name"] == "C"
                    and purpose == "regression"
                    and method != "svm"
                    or p["name"] == "alpha"
                    and purpose == "classification"
                    and method in ("elasticnet", "lasso", "voting", "stacking")
                ):
                    raise ProjectError(
                        "Bir ayar bu hedef türünde etkisiz; when koşuluyla hedef türünü belirt."
                    )
            for values in itertools.product(*(p["values"] for p in active)):
                options = dict(
                    FamilyOptions.from_dict(self.options).data(),
                    **dict(zip([p["name"] for p in active], values)),
                )
                FamilyOptions.from_dict(options)
                if self.early_stopping and options["trees"] % 10:
                    raise ProjectError(
                        "Erken durdurmada ağaç sayısı 10'un katı olmalı."
                    )
                pool.append(dict(method=method, options=options))
                if len(pool) > 2000:
                    raise ProjectError(
                        "2.000'den çok ayar birleşimi var. Bazı değerleri çıkar."
                    )
        if not pool:
            raise ProjectError("Denenecek ayar kalmadı. En az bir model ve değer seç.")
        return pool

    def selected_metric(self, purpose):
        return (
            ("mae" if purpose == "regression" else "f1_macro")
            if self.metric == "auto"
            else self.metric
        )
