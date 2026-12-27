"""Image preparation on the real screen: before/after, copies, code and the run below."""

import ast
import subprocess
import sys

import numpy as np
import pytest
from PIL import Image
from PySide6.QtCore import QObject
from test_image_edits import EVERYTHING, files, folder_of_images, pixels_of
from test_import_gui import setup, spin, teardown, visible_item

from veri_ufku.importers.images import decode
from veri_ufku.modeling.image_edits import ImageEdits, prepare

CAPTURE = None


@pytest.fixture
def screen(tmp_path, monkeypatch):
    folder = tmp_path / "görüntüler"
    folder.mkdir()
    folder_of_images(folder)
    (folder / "notlar.txt").unlink()  # İçe aktarma yalnız veri dosyası kabul eder.
    for i in range(5):
        Image.effect_noise((40, 30), 20 + i).convert("RGB").save(folder / f"e{i}.png")
    names = sorted(files(folder))
    app, window, _, projects, imports = setup(tmp_path, monkeypatch)
    try:
        engine = app._veri_ufku_resources[0]
        window.setProperty("selectedSection", 5)
        engine._workspace_resources.activate("model.vision.scan")
        window.findChild(QObject, "visionSource").setProperty("text", str(folder))
        window.findChild(QObject, "visionChoose").clicked.emit()
        spin(app, lambda: not imports.busy)
        assert imports.ready, imports.errorText
        window.findChild(QObject, "visionImport").clicked.emit()
        spin(app, lambda: not imports.busy)
        assert not imports.errorText, imports.errorText
        data = engine._vision_resources.data
        data.selectDataset(projects.draft["datasets"][-1]["dataset_id"])
        spin(app, lambda: not data.busy and not projects.busy)
        yield app, window, projects, engine, folder, names
    finally:
        teardown(app, window)


def put(window, **values):
    for name, value in values.items():
        item = window.findChild(QObject, name)
        assert item is not None, name
        key = {bool: "checked", int: "currentIndex", str: "text"}[type(value)]
        item.setProperty(key, value)


def shown(edits, name):
    """The picture on the screen as pixels."""
    image = edits.provider.requestImage(f"{name}/1", None, None)
    return np.array(
        [
            [image.pixelColor(x, y).getRgb()[:3] for x in range(image.width())]
            for y in range(image.height())
        ],
        dtype=np.uint8,
    )


def everything(window):
    put(
        window,
        visionCropLeft="10",
        visionCropTop="5",
        visionCropRight="7",
        visionCropBottom="20",
        visionGray=True,
        visionContrast=2,
        visionBlur="1,5",
        visionEdges=True,
    )


def test_before_after_copies_and_code(screen, tmp_path):
    app, window, projects, engine, folder, names = screen
    edits = engine._image_edits_resources
    original = files(folder)
    spin(app, lambda: edits.beforeImage)
    first = decode((folder / names[0]).read_bytes())[0]
    assert np.array_equal(shown(edits, "before"), first)
    assert np.array_equal(shown(edits, "after"), first)
    assert not window.findChild(QObject, "visionEditNote").property("visible")

    everything(window)
    chosen = ImageEdits.from_dict(EVERYTHING)
    spin(app, lambda: edits.edits == chosen and not edits.future and not edits.pending)
    assert np.array_equal(shown(edits, "before"), first)
    assert np.array_equal(shown(edits, "after"), prepare(first, chosen))
    for name in ("visionEditBefore", "visionEditAfter"):
        assert visible_item(window.contentItem(), name).property("ready"), name
    frame = visible_item(window.contentItem(), "visionCropFrame")
    shown_width = visible_item(window.contentItem(), "visionEditBefore").property(
        "paintedWidth"
    )
    assert frame.width() == pytest.approx(0.83 * shown_width)
    assert window.findChild(QObject, "visionEditNote").property("visible")
    if CAPTURE:
        CAPTURE(app, window, edits, "hepsi")

    put(window, visionEditImage=1)
    second = decode((folder / names[1]).read_bytes())[0]
    spin(app, lambda: edits.beforeSize == [second.shape[1], second.shape[0]])
    assert np.array_equal(shown(edits, "after"), prepare(second, chosen))

    target = tmp_path / "kopyalar"
    put(window, visionCopies=True, visionCopiesPath=str(target))
    window.findChild(QObject, "visionCopiesSave").clicked.emit()
    assert edits.busy and projects.busy
    spin(app, lambda: not edits.busy)
    assert not edits.saveError and str(target) in edits.message
    assert not projects.busy
    assert len(files(target)) == len(names)
    # Aynı klasöre ikinci kez yazılmaz.
    kept = files(target)
    window.findChild(QObject, "visionCopiesSave").clicked.emit()
    spin(app, lambda: not edits.busy)
    assert "Bu adda bir klasör var" in edits.saveError and files(target) == kept

    put(window, visionPythonShow=True)
    code = window.findChild(QObject, "visionPythonCode").property("text")
    ast.parse(code)
    script = tmp_path / "hazirlik.py"
    put(window, visionPythonPath=str(script))
    window.findChild(QObject, "visionPythonSave").clicked.emit()
    assert not edits.saveError, edits.saveError
    assert script.read_text(encoding="utf-8") == code
    subprocess.run(
        [sys.executable, "-I", "-X", "utf8", str(script)], cwd=tmp_path, check=True
    )
    assert pixels_of(tmp_path / "hazir_goruntuler") == pixels_of(target)
    assert files(folder) == original


def test_wrong_value_is_explained_and_reset(screen):
    app, window, _, engine, _, _ = screen
    edits = engine._image_edits_resources
    spin(app, lambda: edits.beforeImage)
    put(window, visionBlur="çok")
    spin(app, lambda: edits.errorText)
    assert "Bulanıklık" in edits.errorText and not edits.beforeImage
    assert not edits.canSave
    assert edits.pythonCode.startswith("# Kod hazırlanamadı:")
    assert not edits.saveCode("/tmp/olmaz.py")
    window.findChild(QObject, "visionEditReset").clicked.emit()
    spin(app, lambda: edits.beforeImage and not edits.errorText)
    put(window, visionCropLeft="60", visionCropRight="50")
    spin(app, lambda: edits.errorText)
    assert "Kırpma payları" in edits.errorText


def test_the_run_below_uses_the_same_preparation(screen):
    app, window, projects, engine, folder, _ = screen
    vision, edits = engine._vision_resources, engine._image_edits_resources
    spin(app, lambda: edits.beforeImage)
    everything(window)
    put(window, visionSize="16")
    window.findChild(QObject, "visionRun").clicked.emit()
    spin(app, lambda: not vision.busy, timeout=90000)
    assert not vision.errorText, vision.errorText
    result = vision.active
    assert {k: result["vision_spec"][k] for k in EVERYTHING} == EVERYTHING
    preview = result["transform"]["preview"][0]
    member = next(
        r["member"] for r in result["images"] if r["row_id"] == preview["row_id"]
    )
    pixels = decode((folder / member).read_bytes())[0]
    expected = Image.fromarray(
        prepare(pixels, ImageEdits.from_dict(EVERYTHING))
    ).resize((16, 16), Image.Resampling.BILINEAR)
    assert preview["transformed"] == np.asarray(expected).tolist()
    code = engine._code_resources.project_python()
    ast.parse(code)
    assert "Görüntü 1: Görüntüleri denetleme" in code and "kenarları_bul" in code

    # Proje kapanınca eski görüntü ekranda kalmaz.
    assert projects.closeProject(True)
    assert not edits.ready and not edits.beforeImage and edits.pythonCode == ""
