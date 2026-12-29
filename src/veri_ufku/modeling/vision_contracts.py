"""Closed local vision tasks; original annotations and transforms are explicit."""

from dataclasses import asdict, dataclass

from veri_ufku.modeling.image_edits import DEFAULTS, check, check_crop
from veri_ufku.storage.project_model import ProjectError

# Sınıf tahminindeki iki ağ. `kind` kayıtta ve model dosyasında yazan addır.
NETWORKS = {
    "small": dict(kind="tiny_rgb_cnn/v1", sizes=(4, 16), learning_rate=0.01),
    "large": dict(kind="deep_rgb_cnn/v1", sizes=(16, 64), learning_rate=0.003),
}
# Büyük ağın bloklarındaki filtre sayısı; her blok kenarı yarıya indirir.
FILTERS = (16, 32, 64)
# Kayıtlı modelden devam ederken hazır alınan ve değişmeyen ilk parçalar.
FROZEN = dict(
    small=dict(head=1, last=0, all=0),
    large=dict(head=4 * len(FILTERS), last=4 * (len(FILTERS) - 1), all=0),
)
# Kayıtlı modelden devam ederken ağın hangi bölümü yeniden öğrenir.
RELEARN = ("head", "last", "all")
KINDS = {v["kind"]: k for k, v in NETWORKS.items()}


@dataclass(frozen=True)
class VisionSpec:
    task: str = "classification"
    size: int = 8
    crop: tuple = (0.0, 0.0, 1.0, 1.0)
    flip: bool = False
    epochs: int = 6
    seed: int = 57
    learning_rate: float = 0.01
    model_folder: str = ""
    score_threshold: float = 0.5
    iou_thresholds: tuple = (0.5, 0.75, 0.95)
    gray: bool = False
    contrast: str = "none"
    blur: float = 0
    edges: bool = False
    network: str = "small"
    relearn: str = "head"

    @classmethod
    def from_dict(cls, value):
        try:
            spec = cls(**value)
            spec = cls(
                **dict(
                    asdict(spec),
                    crop=tuple(spec.crop),
                    iou_thresholds=tuple(spec.iou_thresholds),
                )
            )
        except (TypeError, ValueError):
            raise ProjectError(
                "Görüntü ayarları okunamadı. Kutulara yalnız sayı yaz."
            ) from None
        if (
            spec.task
            not in ("scan", "classification", "transfer", "detection", "segmentation")
            or type(spec.size) is not int
            or type(spec.network) is not str
            or spec.network not in NETWORKS
            or spec.relearn not in RELEARN
            or type(spec.epochs) is not int
            or not 1 <= spec.epochs <= 50
            or type(spec.seed) is not int
            or not 0 <= spec.seed < 2**32
            or type(spec.flip) is not bool
        ):
            raise ProjectError(
                "Sınırları aşan bir ayar var: görüntü kenarı tam sayı, tur 1–50 olmalı."
            )
        if spec.network != "small" and spec.task not in ("classification", "transfer"):
            raise ProjectError("Büyük ağ yalnız sınıf tahmininde kullanılır.")
        if spec.relearn != "head" and spec.task != "transfer":
            raise ProjectError(
                "Yeniden öğrenecek bölüm yalnız kayıtlı modelden devam ederken seçilir."
            )
        low, high = NETWORKS[spec.network]["sizes"]
        if not low <= spec.size <= high:
            raise ProjectError(f"Bu seçimde görüntü kenarı {low}–{high} piksel olmalı.")
        check_crop(spec.crop)
        check(spec)
        if (
            type(spec.learning_rate) not in (int, float)
            or not 1e-6 <= spec.learning_rate <= 0.1
            or type(spec.score_threshold) not in (int, float)
            or not 0 <= spec.score_threshold <= 1
            or not 1 <= len(spec.iou_thresholds) <= 10
            or any(
                type(v) not in (int, float) or not 0 < v <= 1
                for v in spec.iou_thresholds
            )
            or len(set(spec.iou_thresholds)) != len(spec.iou_thresholds)
        ):
            raise ProjectError(
                "Kabul eşiği 0–1 arasında, örtüşme eşikleri 0–1 arasında ve birbirinden farklı olmalı."
            )
        if (
            not isinstance(spec.model_folder, str)
            or len(spec.model_folder) > 4096
            or spec.task == "transfer"
            and not spec.model_folder
        ):
            raise ProjectError(
                "Aktarım için önce bu uygulamada kaydedilmiş bir görüntü modelinin klasörünü seç."
            )
        if spec.task in ("detection", "segmentation") and spec.flip:
            raise ProjectError("Sağa sola çevirme yalnız sınıf tahmininde kullanılır.")
        return spec

    def data(self):
        """Unused choices are left out, so older records keep their digests."""
        value = dict(
            asdict(self), crop=list(self.crop), iou_thresholds=list(self.iou_thresholds)
        )
        unused = dict(DEFAULTS, network="small", relearn="head")
        return {k: v for k, v in value.items() if k not in unused or v != unused[k]}
