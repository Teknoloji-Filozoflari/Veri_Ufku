"""Classic image preparation: crop, gray, contrast, blur and edges, in one fixed order.

Kaynak görüntü değişmez; her işlem yeni bir görüntü döndürür. Aynı adımların uygulama
dışında çalışan karşılığı `exports/image_python.py` içindedir ve testlerle piksel piksel
karşılaştırılır.
"""

from dataclasses import dataclass

import numpy as np
from PIL import Image, ImageFilter, ImageOps

from veri_ufku.storage.project_model import ProjectError

CONTRASTS = ("none", "stretch", "equalize")
MAX_BLUR = 10
DEFAULTS = dict(gray=False, contrast="none", blur=0, edges=False)


def check(value):
    """The four new settings of anything that carries them (spec or edits)."""
    if (
        type(value.gray) is not bool
        or type(value.edges) is not bool
        or value.contrast not in CONTRASTS
    ):
        raise ProjectError("Görüntü ayarları okunamadı. Listeden bir seçenek seç.")
    if type(value.blur) not in (int, float) or not 0 <= value.blur <= MAX_BLUR:
        raise ProjectError(
            f"Bulanıklık 0 ile {MAX_BLUR} piksel arasında bir sayı olmalı."
        )


def check_crop(crop):
    if (
        len(crop) != 4
        or any(type(v) not in (int, float) or not 0 <= v <= 1 for v in crop)
        or not (crop[0] < crop[2] and crop[1] < crop[3])
    ):
        raise ProjectError(
            "Kırpma payları görüntüden bir alan bırakmalı; karşılıklı iki kenarın toplamı %100'den az olmalı."
        )


@dataclass(frozen=True)
class ImageEdits:
    crop: tuple = (0.0, 0.0, 1.0, 1.0)
    gray: bool = False
    contrast: str = "none"
    blur: float = 0
    edges: bool = False

    @classmethod
    def from_dict(cls, value):
        try:
            edits = cls(**dict(value, crop=tuple(value.get("crop", cls.crop))))
        except (AttributeError, TypeError, ValueError):
            raise ProjectError(
                "Görüntü ayarları okunamadı. Kutulara yalnız sayı yaz."
            ) from None
        check_crop(edits.crop)
        check(edits)
        return edits


def crop_box(crop, width, height):
    """Kept pixels as (left, top, right, bottom)."""
    x1, y1, x2, y2 = [
        int(v * s) for v, s in zip(crop, (width, height, width, height), strict=True)
    ]
    if x1 >= x2 or y1 >= y2:
        raise ProjectError(
            "Kırpma sonrası görüntüden geriye bir şey kalmıyor. Kırpma paylarını küçült."
        )
    return x1, y1, x2, y2


def equalize(image):
    """Spread the brightness levels evenly; colors keep their hue."""
    light, blue, red = image.convert("YCbCr").split()
    return Image.merge("YCbCr", (ImageOps.equalize(light), blue, red)).convert("RGB")


def find_edges(image):
    """Sobel: white where brightness changes quickly, black where it is flat."""
    gray = np.pad(np.asarray(image.convert("L"), dtype=np.int32), 1, mode="edge")
    across = gray[:-2] + 2 * gray[1:-1] + gray[2:]
    down = gray[:, :-2] + 2 * gray[:, 1:-1] + gray[:, 2:]
    strength = np.hypot(across[:, 2:] - across[:, :-2], down[2:] - down[:-2]) / 4
    pixels = np.clip(np.rint(strength), 0, 255).astype(np.uint8)
    return Image.fromarray(pixels).convert("RGB")


def apply(pixels, edits):
    """gray → contrast → blur → edges on RGB pixels that are already cropped."""
    if all(getattr(edits, k) == v for k, v in DEFAULTS.items()):
        return pixels
    image = Image.fromarray(pixels)
    if edits.gray:
        image = image.convert("L").convert("RGB")
    if edits.contrast == "stretch":
        image = ImageOps.autocontrast(image, cutoff=1, preserve_tone=True)
    elif edits.contrast == "equalize":
        image = equalize(image)
    if edits.blur:
        image = image.filter(ImageFilter.GaussianBlur(edits.blur))
    if edits.edges:
        image = find_edges(image)
    return np.asarray(image, dtype=np.uint8)


def prepare(pixels, edits):
    """Crop and every chosen step; the input array is never written to."""
    height, width = pixels.shape[:2]
    x1, y1, x2, y2 = crop_box(edits.crop, width, height)
    return apply(pixels[y1:y2, x1:x2], edits)
