"""Lightweight declarative settings; no model libraries in the GUI."""

from dataclasses import asdict, dataclass
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from veri_ufku.storage.project_model import ProjectError

LABELS = dict(
    horizon="Tahmin edilecek dönem",
    test_periods="Son sınav için saklanan dönem",
    folds="Geçmişte deneme sayısı",
    seasonal_period="Mevsim uzunluğu",
    window="Hareketli ortalama uzunluğu",
)


@dataclass(frozen=True)
class TimeSeriesSpec:
    date: str
    measurement: str
    group: str = ""
    frequency: str = "D"
    timezone: str = ""
    resample: bool = False
    aggregation: str = "none"
    horizon: int = 3
    test_periods: int = 6
    folds: int = 3
    seasonal_period: int = 0
    window: int = 3
    model: str = "level"
    advanced: dict | None = None
    alpha: float = 0.2

    @classmethod
    def from_dict(cls, value):
        try:
            if not isinstance(value, dict) or set(value) - set(
                cls.__dataclass_fields__
            ):
                raise ValueError
            spec = cls(**value)
            spec.validate()
            return spec
        except ProjectError:
            raise
        except (ValueError, TypeError) as error:
            raise ProjectError("Zaman serisi ayarları okunamadı.") from error

    def data(self):
        data = asdict(self)
        if self.advanced is None:
            data.pop("advanced")
        # Saved specs older than the band setting stay equal to today's default.
        if self.alpha == 0.2:
            data.pop("alpha")
        return data

    def validate(self, columns=None):
        if self.advanced is not None:
            if (
                isinstance(self.advanced, dict)
                and self.advanced.get("family") == "signal"
            ):
                from veri_ufku.modeling.signal_contracts import SignalSpec

                SignalSpec.from_dict(self.advanced, self, columns)
                return
            from veri_ufku.modeling.temporal_contracts import TemporalSpec

            TemporalSpec.from_dict(self.advanced, self, columns)

        if self.frequency not in ("h", "D", "W-MON", "MS") or self.model not in (
            "none",
            "level",
            "trend",
            "seasonal",
        ):
            raise ProjectError("Bu sıklık ya da yöntem kullanılamıyor. Listeden seç.")
        if type(self.resample) is not bool or self.aggregation not in (
            "none",
            "sum",
            "mean",
        ):
            raise ProjectError("Satırları birleştirme seçimini denetle.")
        if self.resample != (self.aggregation != "none"):
            raise ProjectError(
                "Birleştirilen satırlar toplansın mı, ortalaması mı alınsın? Birini seç."
            )
        for key, low, high in (
            ("horizon", 1, 60),
            ("test_periods", 1, 120),
            ("folds", 2, 5),
            ("seasonal_period", 0, 366),
            ("window", 2, 60),
        ):
            v = getattr(self, key)
            if type(v) is not int or not low <= v <= high:
                raise ProjectError(
                    f"{LABELS[key]} {low} ile {high} arasında tam sayı olmalı."
                )
        if type(self.alpha) not in (int, float) or not 0.05 <= self.alpha <= 0.5:
            raise ProjectError("Tahmin aralığının güveni %50 ile %95 arasında olmalı.")
        if self.seasonal_period == 1 or self.test_periods < self.horizon:
            raise ProjectError(
                "Mevsim uzunluğu 0 ya da en az 2 olmalı. Son sınav, tahmin edilecek dönemden kısa olamaz."
            )
        if self.model == "seasonal" and self.seasonal_period < 2:
            raise ProjectError(
                "Bu yöntem için mevsim uzunluğunu yaz. Örnek: günlük veride 7, aylık veride 12."
            )
        if not all(
            isinstance(v, str)
            for v in (self.date, self.measurement, self.group, self.timezone)
        ):
            raise ProjectError(
                "Tarih, ölçüm, seri sütunu ve saat dilimi seçimlerini denetle."
            )
        if self.timezone:
            try:
                ZoneInfo(self.timezone)
            except (ZoneInfoNotFoundError, ValueError) as error:
                raise ProjectError(
                    "Saat dilimi tanınmadı. Örnek: Europe/Istanbul."
                ) from error
        if columns is not None:
            selected = [self.date, self.measurement] + (
                [self.group] if self.group else []
            )
            if len(set(selected)) != len(selected) or not set(selected) <= {
                c["id"] for c in columns
            }:
                raise ProjectError(
                    "Tarih, ölçüm ve seri sütunu birbirinden farklı olmalı."
                )

    @property
    def minimum_history(self):
        # Deliberate product floor; also exceeds estimated seasonal initialization needs.
        return max(12, 3 * self.seasonal_period, self.window + 1)
