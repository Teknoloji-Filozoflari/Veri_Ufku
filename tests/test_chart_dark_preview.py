from PySide6.QtGui import QColor, QImage

from veri_ufku.ui.charts import DARK_SURFACE, ChartImages, dark_preview


def image(*colors):
    value = QImage(len(colors), 1, QImage.Format.Format_ARGB32)
    for x, color in enumerate(colors):
        value.setPixelColor(x, 0, QColor(color))
    return value


def test_dark_preview_turns_white_ground_dark_and_keeps_hue():
    out = dark_preview(image("#FFFFFF", "#000000", "#0072B2", "#D55E00"))
    ground, text, blue, orange = (out.pixelColor(x, 0) for x in range(4))
    assert (ground.red(), ground.green(), ground.blue()) == DARK_SURFACE
    assert min(text.red(), text.green(), text.blue()) > 240
    # Renk tonu korunur: mavi yine mavi, turuncu yine turuncu kalır.
    assert blue.blue() > blue.green() > blue.red()
    assert orange.red() > orange.green() > orange.blue()
    assert abs(blue.hslHue() - QColor("#0072B2").hslHue()) <= 3
    assert all(out.pixelColor(x, 0).alpha() == 255 for x in range(4))


def test_provider_serves_dark_only_for_dark_requests():
    provider = ChartImages()
    provider.image = image("#FFFFFF")
    assert provider.requestImage("abc", None, None).pixelColor(0, 0) == QColor(
        "#FFFFFF"
    )
    dark = provider.requestImage("abc/dark", None, None).pixelColor(0, 0)
    assert (dark.red(), dark.green(), dark.blue()) == DARK_SURFACE
    # Kaydedilen (dışa aktarılan) görüntü değişmez.
    assert provider.image.pixelColor(0, 0) == QColor("#FFFFFF")
    assert dark_preview(QImage()).isNull()
