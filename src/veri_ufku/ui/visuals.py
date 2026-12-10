"""Gömülü yazı tipleri (IBM Plex) ve simgeler (Lucide), Qt Quick'e açılır.

Yazı tipleri ve simge dosyaları paketle gelir; sistem yazı tipine ve ağa bağlı değildir.
Simgeler `image://icons/<ad>/<RRGGBB>[/<çizgi kalınlığı x100>]` adresiyle istenir; renk ve
kalınlık adreste olduğundan tema değişince Qt yeni görüntüyü ister.
"""

from __future__ import annotations

import re
from pathlib import Path

ASSETS = Path(__file__).resolve().parent.parent / "assets"
FONT_FILES = (
    "IBMPlexSans-Regular.ttf",
    "IBMPlexSans-Medium.ttf",
    "IBMPlexSans-SemiBold.ttf",
    "IBMPlexSans-Bold.ttf",
    "IBMPlexMono-Regular.ttf",
    "IBMPlexMono-Medium.ttf",
    "IBMPlexMono-SemiBold.ttf",
)
SANS_FAMILY = "IBM Plex Sans"
MONO_FAMILY = "IBM Plex Mono"
ICON_DIR = ASSETS / "icons"
_NAME = re.compile(r"^[a-z0-9-]+$")
_COLOR = re.compile(r"^[0-9a-fA-F]{6}$")


def register_fonts() -> list[str]:
    """Paketlenmiş IBM Plex ailelerini Qt'ye tanıtır; bulunan aile adlarını döndürür."""
    from PySide6.QtGui import QFontDatabase

    families: list[str] = []
    for name in FONT_FILES:
        font_id = QFontDatabase.addApplicationFont(str(ASSETS / "fonts" / name))
        if font_id < 0:
            raise RuntimeError(f"Bundled font is missing: {name}")
        for family in QFontDatabase.applicationFontFamilies(font_id):
            if family not in families:
                families.append(family)
    return families


def icon_names() -> list[str]:
    return sorted(path.stem for path in ICON_DIR.glob("*.svg"))


def render_svg(name: str, color: str, width: int, height: int, stroke: float = 1.75):
    """Simgeyi istenen renk ve boyutta QImage olarak çizer (başsız yazılım çiziminde de çalışır)."""
    from PySide6.QtCore import QByteArray
    from PySide6.QtGui import QImage, QPainter
    from PySide6.QtSvg import QSvgRenderer

    if not _NAME.match(name) or not _COLOR.match(color):
        return QImage()
    path = ICON_DIR / f"{name}.svg"
    if not path.is_file():
        return QImage()
    text = path.read_text(encoding="utf8")
    text = text.replace("currentColor", f"#{color}")
    text = re.sub(
        r'stroke-width="[0-9.]+"', f'stroke-width="{stroke:g}"', text, count=1
    )
    renderer = QSvgRenderer(QByteArray(text.encode("utf8")))
    image = QImage(
        max(width, 1), max(height, 1), QImage.Format.Format_ARGB32_Premultiplied
    )
    image.fill(0)
    painter = QPainter(image)
    renderer.render(painter)
    painter.end()
    return image


def make_icon_provider():
    from PySide6.QtCore import QSize
    from PySide6.QtQuick import QQuickImageProvider

    class IconProvider(QQuickImageProvider):
        def __init__(self):
            super().__init__(QQuickImageProvider.ImageType.Image)

        def requestImage(self, identifier, size, requestedSize):
            parts = str(identifier).split("?")[0].split("/")
            name = parts[0] if parts else ""
            color = parts[1] if len(parts) > 1 else "000000"
            try:
                stroke = int(parts[2]) / 100 if len(parts) > 2 else 1.75
            except ValueError:
                stroke = 1.75
            asked = requestedSize if isinstance(requestedSize, QSize) else QSize(0, 0)
            width = asked.width() if asked.width() > 0 else 24
            height = asked.height() if asked.height() > 0 else 24
            if size is not None:
                size.setWidth(width)
                size.setHeight(height)
            return render_svg(name, color, width, height, stroke)

    return IconProvider()
