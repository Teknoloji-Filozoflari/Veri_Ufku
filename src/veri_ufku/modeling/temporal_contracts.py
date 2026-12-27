"""Phase53 bounded data-only extensions of TimeSeriesSpec, no second registry."""

from dataclasses import asdict, dataclass, field
from math import isfinite

from veri_ufku.storage.project_model import ProjectError

DIAGNOSTICS = ("decomposition", "stl", "acf", "pacf", "stationarity", "change-point")
FORECASTERS = (
    "naive",
    "seasonal-naive",
    "arima",
    "sarima",
    "sarimax",
    "var",
    "global-ridge",
    "croston",
    "rnn",
    "lstm",
)
NETWORKS = ("rnn", "lstm")
# name: (start value, lowest, highest, text on screen)
NETWORK = dict(
    lookback=(12, 2, 60, "Ağın geriye baktığı dönem"),
    hidden=(16, 4, 64, "Ağın bellek boyutu"),
    layers=(1, 1, 2, "Katman sayısı"),
    epochs=(150, 10, 500, "En çok eğitim turu"),
    learning_rate=(0.01, 0.001, 0.1, "Öğrenme hızı"),
)

LABELS = dict(
    gap="Geçmişle tahmin arasındaki boşluk",
    embargo="Ek güvenlik boşluğu",
    lags="Bakılan geçmiş dönem sayısı",
    difference="Fark alma",
    clusters="Grup sayısı",
    seed="Rastgelelik numarası",
)


@dataclass(frozen=True)
class TemporalSpec:
    task: str = "forecast"
    method: str = "arima"
    diagnostics: list[str] = field(default_factory=lambda: ["acf", "stationarity"])
    order: list[int] = field(default_factory=lambda: [1, 0, 0])
    seasonal_order: list[int] = field(default_factory=lambda: [1, 0, 0])
    gap: int = 0
    embargo: int = 0
    lags: int = 4
    difference: int = 0
    known_future: list[str] = field(default_factory=list)
    past_covariates: list[str] = field(default_factory=list)
    availability: dict[str, str] = field(default_factory=dict)
    var_columns: list[str] = field(default_factory=list)
    var_assumption: str = ""
    hierarchy: list[list[str]] = field(default_factory=list)
    training_series: list[str] = field(default_factory=list)
    validation_series: list[str] = field(default_factory=list)
    label: str = ""
    clusters: int = 2
    seed: int = 53
    alpha: float = 0.2
    croston_alpha: float = 0.1
    change_penalty: float = 3.0
    # Known factors after the end of the data: column id -> one number per period.
    future_values: dict[str, list[float]] = field(default_factory=dict)
    # RNN and LSTM settings that differ from NETWORK's start values.
    network: dict[str, float] = field(default_factory=dict)

    def data(self):
        data = asdict(self)
        for name in ("future_values", "network"):
            if not data[name]:
                data.pop(name)
        return data

    def network_options(self):
        return {name: v[0] for name, v in NETWORK.items()} | self.network

    @classmethod
    def from_dict(cls, data, base=None, columns=None):
        if not isinstance(data, dict) or set(data) - set(cls.__dataclass_fields__):
            raise ProjectError("Zaman serisi ayarları okunamadı.")
        try:
            result = cls(**data)
            result.validate(base, columns)
            return result
        except ProjectError:
            raise
        except (TypeError, ValueError, KeyError) as error:
            raise ProjectError("Zaman serisi ayarları okunamadı.") from error

    def validate(self, base=None, columns=None):
        if (
            self.task not in ("forecast", "diagnostics", "classification", "clustering")
            or self.method not in FORECASTERS
        ):
            raise ProjectError("Bu amaç ya da yöntem kullanılamıyor. Listeden seç.")
        for name, low, high in (
            ("gap", 0, 30),
            ("embargo", 0, 30),
            ("lags", 1, 12),
            ("difference", 0, 1),
            ("clusters", 2, 4),
            ("seed", 0, 2**32 - 1),
        ):
            v = getattr(self, name)
            if type(v) is not int or not low <= v <= high:
                raise ProjectError(
                    f"{LABELS[name]} {low} ile {high} arasında tam sayı olmalı."
                )
        for values in (self.order, self.seasonal_order):
            if (
                not isinstance(values, list)
                or len(values) != 3
                or any(type(v) is not int or not 0 <= v <= 2 for v in values)
                or values[1] > 1
            ):
                raise ProjectError("p, q, P ve Q en çok 2; d ve D en çok 1 olabilir.")
        for name in ("alpha", "croston_alpha", "change_penalty"):
            value = getattr(self, name)
            bounds = (
                (0.05, 0.5)
                if name == "alpha"
                else (0.01, 0.5)
                if name == "croston_alpha"
                else (1.0, 20.0)
            )
            if type(value) not in (int, float) or not bounds[0] <= value <= bounds[1]:
                raise ProjectError(
                    "Tahmin aralığının güveni %50 ile %95 arasında olmalı."
                )
        for name in (
            "known_future",
            "past_covariates",
            "var_columns",
            "training_series",
            "validation_series",
            "diagnostics",
        ):
            v = getattr(self, name)
            if (
                not isinstance(v, list)
                or len(v) > 20
                or any(not isinstance(i, str) or not 0 < len(i) <= 200 for i in v)
                or len(set(v)) != len(v)
            ):
                raise ProjectError(
                    "Aynı sütun ya da seri iki kez seçilemez; en çok 20 seçim yapılabilir."
                )
        if not set(self.diagnostics) <= set(DIAGNOSTICS):
            raise ProjectError("Bu inceleme kullanılamıyor. Listeden seç.")
        if (
            set(self.known_future) & set(self.past_covariates)
            or len(self.known_future + self.past_covariates) > 4
        ):
            raise ProjectError(
                "En çok 4 dış etken eklenebilir ve bir sütun iki listede birden olamaz."
            )
        if (
            not isinstance(self.availability, dict)
            or set(self.availability) != set(self.known_future + self.past_covariates)
            or any(
                not isinstance(v, str) or not 3 <= len(v) <= 500
                for v in self.availability.values()
            )
        ):
            raise ProjectError(
                "Dış etkenin değerini tahmin anında nereden bildiğini yaz (3–500 harf)."
            )
        if not isinstance(self.future_values, dict) or any(
            not isinstance(v, list)
            or any(type(n) not in (int, float) or not isfinite(n) for n in v)
            for v in self.future_values.values()
        ):
            raise ProjectError("Etkenin gelecek değerleri sayı olmalı.")
        if self.future_values and (
            set(self.future_values) != set(self.known_future)
            or base
            and any(len(v) != base.horizon for v in self.future_values.values())
        ):
            raise ProjectError(
                "Her etken için, tahmin edilecek dönem sayısı kadar gelecek değer yaz."
            )
        if not isinstance(self.network, dict) or set(self.network) - set(NETWORK):
            raise ProjectError("Ağ ayarları okunamadı.")
        if self.network and self.method not in NETWORKS:
            raise ProjectError("Ağ ayarları yalnız RNN ve LSTM yöntemleri içindir.")
        for name, value in self.network.items():
            _, low, high, label = NETWORK[name]
            whole = name != "learning_rate"
            if (
                type(value) not in ((int,) if whole else (int, float))
                or not low <= value <= high
            ):
                raise ProjectError(
                    f"{label} {low} ile {high} arasında tam sayı olmalı."
                    if whole
                    else f"{label} 0,001 ile 0,1 arasında olmalı."
                )
        if self.method != "sarimax" and (self.known_future or self.past_covariates):
            raise ProjectError(
                "Dış etken yalnız “Dış etkenlerle (SARIMAX)” yönteminde kullanılır."
            )
        if self.method == "sarimax" and not self.known_future + self.past_covariates:
            raise ProjectError("Dış etken olarak en az bir sütun ekle.")
        if self.method == "var" and (
            not 1 <= len(self.var_columns) <= 3
            or not isinstance(self.var_assumption, str)
            or len(self.var_assumption.strip()) < 5
        ):
            raise ProjectError(
                "Birlikte tahmin için 1–3 sütun daha ekle ve serilerin düzeyinin neden sabit kaldığını yaz."
            )
        if self.method != "var" and self.difference:
            raise ProjectError(
                "Değişimi kullanma seçimi yalnız “Birlikte değişen seriler (VAR)” içindir."
            )
        if self.method != "var" and self.var_columns:
            raise ProjectError(
                "Birlikte tahmin edilecek sütunlar yalnız “Birlikte değişen seriler (VAR)” içindir."
            )
        if self.task != "forecast" and self.hierarchy:
            raise ProjectError(
                "Serilerin toplamı yalnız geleceği tahmin ederken hesaplanır."
            )
        if (
            not isinstance(self.hierarchy, list)
            or len(self.hierarchy) > 32
            or any(
                not isinstance(e, list)
                or len(e) != 2
                or any(not isinstance(i, str) or not 0 < len(i) <= 200 for i in e)
                for e in self.hierarchy
            )
        ):
            raise ProjectError("Serilerin toplam düzeni okunamadı.")
        if not isinstance(self.label, str) or not isinstance(self.var_assumption, str):
            raise ProjectError("Sınıf sütunu seçimini denetle.")
        if self.task == "classification" and (
            not self.label
            or not self.training_series
            or not self.validation_series
            or set(self.training_series) & set(self.validation_series)
        ):
            raise ProjectError(
                "Sınıf sütununu seç; serilerin bir kısmını doğrulama için işaretle, en az birini öğrenmeye bırak."
            )
        if base:
            if base.resample:
                raise ProjectError(
                    "Bu yöntem satırları birleştirmez. Önce Temizle adımında döneme göre özetle."
                )
            if (
                self.method in ("sarima", "sarimax", "seasonal-naive")
                or set(self.diagnostics) & {"decomposition", "stl"}
            ) and not 2 <= base.seasonal_period <= 24:
                raise ProjectError(
                    "Bu seçim için mevsim uzunluğu 2 ile 24 arasında olmalı."
                )
            if (
                self.past_covariates
                and self.lags
                < max(base.horizon, base.test_periods) + self.gap + self.embargo
            ):
                raise ProjectError(
                    "Yalnız geçmişi bilinen etken için “Bakılan geçmiş dönem sayısı” son sınavdan ve boşluklardan kısa olamaz. Sayıyı artır ya da son sınavı kısalt."
                )
        if columns and base:
            selected = (
                self.known_future
                + self.past_covariates
                + self.var_columns
                + ([self.label] if self.label else [])
            )
            ids = {c["id"] for c in columns}
            if not set(selected) <= ids or set(selected) & {
                base.date,
                base.measurement,
                base.group,
            }:
                raise ProjectError(
                    "Eklediğin sütunlar tarih, ölçüm ve seri sütunundan farklı olmalı."
                )
