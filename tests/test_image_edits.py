"""Classic image preparation: known pixels, the same code outside the app, safe copies."""

import ast
import hashlib
import json
import sys
import threading
import zipfile
from subprocess import run

import numpy as np
import pytest
from PIL import Image

from veri_ufku.exports.image_copies import copy_path, read_image, save_copies
from veri_ufku.exports.image_python import image_python, step_lines
from veri_ufku.importers.delimited import Control
from veri_ufku.importers.images import decode
from veri_ufku.jobs.workers import Canceled
from veri_ufku.modeling.image_edits import ImageEdits, prepare
from veri_ufku.modeling.vision import transform
from veri_ufku.modeling.vision_contracts import VisionSpec
from veri_ufku.storage.project_model import ProjectError

EVERYTHING = dict(
    crop=[0.1, 0.05, 0.93, 0.8], gray=True, contrast="equalize", blur=1.5, edges=True
)
CASES = [
    {},
    dict(crop=[0.1, 0.05, 0.93, 0.8]),
    dict(gray=True),
    dict(contrast="stretch"),
    dict(contrast="equalize"),
    dict(blur=2),
    dict(edges=True),
    dict(EVERYTHING, gray=False, contrast="stretch"),
    EVERYTHING,
]


def edits(**value):
    return ImageEdits.from_dict(value)


def folder_of_images(folder):
    """Two classes, three file kinds, one rotated phone photo and one name clash."""
    rng = np.random.default_rng(8)
    names = ["kedi/a.png", "kedi/a.jpg", "köpek/b.webp", "köpek/c'ç.jpeg", "d.PNG"]
    for i, name in enumerate(names):
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        wave = np.linspace(40, 160, 37 + i)[None, :, None] + np.arange(3) * 20
        pixels = np.clip(wave + rng.integers(-30, 30, (29, 37 + i, 3)), 0, 255)
        image = Image.fromarray(pixels.astype(np.uint8))
        exif = Image.Exif()
        if name == "kedi/a.jpg":
            exif[274] = 6
        if name == "d.PNG":
            image = image.convert("L")
        image.save(path, exif=exif)
    (folder / "notlar.txt").write_text("görüntü değil")
    return sorted(names)


def project(tmp_path, manifest=False):
    folder = tmp_path / "görüntüler ' x"
    folder.mkdir()
    names = folder_of_images(folder)
    if manifest:
        names = names[1:3]
        (folder / "images.json").write_text(
            json.dumps(dict(images=[dict(id=n + "!", file=n) for n in names])),
            encoding="utf-8",
        )
    root = tmp_path / "proje"
    root.mkdir()
    with zipfile.ZipFile(root / "kopya.zip", "w") as bundle:
        for path in sorted(p for p in folder.rglob("*") if p.is_file()):
            bundle.write(path, path.relative_to(folder).as_posix())
    records = [
        dict(
            image_id=n,
            member=n,
            sha256=hashlib.sha256((folder / n).read_bytes()).hexdigest(),
        )
        for n in names
    ]
    state = dict(sources=[dict(id="s", path=str(folder), copy_uri="kopya.zip")])
    return folder, root, records, state, dict(source_id="s")


def files(folder):
    return {
        p.relative_to(folder).as_posix(): p.read_bytes()
        for p in folder.rglob("*")
        if p.is_file()
    }


def pixels_of(folder):
    out = {}
    for name in files(folder):
        with Image.open(folder / name) as image:
            out[name] = image.mode, np.asarray(image).tolist()
    return out


def test_each_step_on_known_pixels():
    step = np.zeros((4, 6, 3), dtype=np.uint8)
    step[:, 3:] = 200
    found = prepare(step, edits(edges=True))
    # Sobel: 4 × 200 / 4 = 200, yalnız iki rengin birleştiği iki sütunda.
    assert found[:, :, 0].tolist() == [[0, 0, 200, 200, 0, 0]] * 4
    assert not step[:, :3].any() and (step[:, 3:] == 200).all()

    color = np.full((2, 2, 3), (200, 100, 50), dtype=np.uint8)
    # ITU-R 601: 0,299 × 200 + 0,587 × 100 + 0,114 × 50 = 124,2
    assert np.unique(prepare(color, edits(gray=True))).tolist() == [124]

    tones = np.linspace(100, 150, 100).astype(np.uint8)
    faded = np.broadcast_to(tones[None, :, None], (20, 100, 3)).copy()
    for contrast in ("stretch", "equalize"):
        result = prepare(faded, edits(contrast=contrast))
        assert result.min() == 0 and result.max() == 255, contrast

    dot = np.zeros((21, 21, 3), dtype=np.uint8)
    dot[10, 10] = 255
    soft = prepare(dot, edits(blur=2))[:, :, 0]
    assert 0 < soft[10, 10] < 30 and soft[10, 10] >= soft[10, 12] > soft[10, 16]
    # Pillow'ın hızlı bulanıklığı yönler arasında en çok bir ton oynar.
    assert np.abs(soft.astype(int) - soft.T).max() <= 1

    ramp = np.arange(100 * 3, dtype=np.uint16).reshape(10, 10, 3).astype(np.uint8)
    assert np.array_equal(
        prepare(ramp, edits(crop=[0.2, 0.1, 0.9, 0.5])), ramp[1:5, 2:9]
    )


def test_order_is_fixed_and_unused_steps_change_nothing():
    rng = np.random.default_rng(3)
    pixels = rng.integers(0, 256, (30, 40, 3), dtype=np.uint8)
    before = pixels.copy()
    assert np.array_equal(prepare(pixels, edits()), pixels)
    one = prepare(pixels, edits(crop=EVERYTHING["crop"]))
    for step in (
        dict(gray=True),
        dict(contrast="equalize"),
        dict(blur=1.5),
        dict(edges=True),
    ):
        one = prepare(one, edits(**step))
    assert np.array_equal(prepare(pixels, edits(**EVERYTHING)), one)
    assert np.array_equal(pixels, before)


@pytest.mark.parametrize(
    "value",
    [
        dict(blur=-1),
        dict(blur=11),
        dict(blur=None),
        dict(blur=float("nan")),
        dict(blur=True),
        dict(contrast="much"),
        dict(gray=1),
        dict(edges="yes"),
        dict(crop=[0.6, 0, 0.5, 1]),
        dict(crop=[0, 0, 1]),
        dict(crop=[None, 0, 1, 1]),
        dict(crop=5),
        dict(sharpen=True),
    ],
)
def test_wrong_settings_are_refused(value):
    with pytest.raises(ProjectError):
        ImageEdits.from_dict(value)


def test_crop_that_leaves_nothing_is_refused():
    with pytest.raises(ProjectError, match="geriye bir şey kalmıyor"):
        prepare(np.zeros((4, 4, 3), dtype=np.uint8), edits(crop=[0.5, 0, 0.6, 1]))


def test_saved_runs_keep_their_old_form_and_training_uses_the_steps():
    old = VisionSpec().data()
    assert not {"gray", "contrast", "blur", "edges"} & set(old)
    spec = VisionSpec.from_dict(dict(old, gray=True, blur=1.5))
    assert spec.data() == dict(old, gray=True, blur=1.5)
    assert VisionSpec.from_dict(spec.data()) == spec
    rng = np.random.default_rng(4)
    pixels = rng.integers(0, 256, (30, 40, 3), dtype=np.uint8)
    rgb = transform(pixels, spec)[0]
    expected = Image.fromarray(prepare(pixels, edits(gray=True, blur=1.5))).resize(
        (spec.size, spec.size), Image.Resampling.BILINEAR
    )
    assert np.array_equal(rgb, np.asarray(expected))


@pytest.mark.parametrize("value", CASES)
@pytest.mark.parametrize("source", ["klasör", "liste", "kopya"])
def test_code_outside_the_app_writes_the_same_copies(tmp_path, value, source):
    folder, root, records, state, version = project(tmp_path, source == "liste")
    chosen = edits(**value)
    original = files(folder)
    saved, count = save_copies(
        root / "kopya.zip", records, chosen, tmp_path / "uygulama", root
    )
    assert count == len(records) and files(folder) == original
    if source == "kopya":
        folder = folder.rename(tmp_path / "taşındı")
    code = image_python(state, version, root.__truediv__, chosen)
    ast.parse(code)
    assert "veri_ufku" not in code
    # Yalnız seçilen adımların yardımcıları yazılır.
    for name, used in (
        ("kırp", "crop" in value),
        ("kontrastı_eşitle", value.get("contrast") == "equalize"),
        ("kenarları_bul", bool(value.get("edges"))),
        ("hazırla", bool(value)),
    ):
        assert (f"def {name}(" in code) == used, name
    assert ("numpy" in code) == bool(value.get("edges"))
    work = tmp_path / "dışarıda"
    work.mkdir()
    (work / "kod.py").write_text(code, encoding="utf-8")
    done = run(
        [sys.executable, "-I", "-X", "utf8", "kod.py"],
        cwd=work,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=120,
    )
    assert done.returncode == 0, done.stderr
    assert f"{count} görüntü" in done.stdout
    assert pixels_of(work / "hazir_goruntuler") == pixels_of(saved)
    assert files(folder) == original
    # İkinci çalıştırma ilk kopyalara dokunmaz.
    again = run(
        [sys.executable, "-I", "-X", "utf8", "kod.py"], cwd=work, capture_output=True
    )
    assert again.returncode and b"FileExistsError" in again.stderr


def test_copies_hold_the_prepared_pixels_and_keep_the_class_folders(tmp_path):
    _, root, records, _, _ = project(tmp_path)
    chosen = edits(**EVERYTHING)
    saved, _ = save_copies(root / "kopya.zip", records, chosen, tmp_path / "yeni", root)
    assert sorted(files(saved)) == sorted(
        ["d.png", "kedi/a.png", "kedi/a_png.png", "köpek/b.png", "köpek/c'ç.png"]
    )
    with zipfile.ZipFile(root / "kopya.zip") as bundle:
        expected = prepare(read_image(bundle, records[1]), chosen)
        turned = decode(bundle.read("kedi/a.jpg"))[1]
    assert records[1]["member"] == "kedi/a.jpg" and turned["orientation"] == 6
    with Image.open(saved / "kedi/a.png") as image:
        assert np.array_equal(np.asarray(image), expected)


def test_copies_never_touch_an_existing_folder_and_clean_up(tmp_path):
    _, root, records, _, _ = project(tmp_path)
    bundle = root / "kopya.zip"
    taken = tmp_path / "dolu"
    taken.mkdir()
    (taken / "benim.txt").write_text("dokunma")
    for target, text in (
        (taken, "Bu adda bir klasör var"),
        (root / "içeride", "Proje klasörünün içine"),
        (tmp_path / "yok/yeni", "Klasör bulunamadı"),
        ("yeni", "Kayıt yeri eksik"),
    ):
        with pytest.raises(ProjectError, match=text):
            save_copies(bundle, records, edits(), target, root)
    assert files(taken) == {"benim.txt": b"dokunma"}

    stop = threading.Event()
    control = Control(stop, progress=lambda *_: stop.set())
    with pytest.raises(Canceled):
        save_copies(bundle, records, edits(), tmp_path / "yarım", root, control)
    assert not (tmp_path / "yarım").exists()
    changed = [*records[:2], dict(records[2], sha256="0" * 64)]
    with pytest.raises(ProjectError, match="sonradan değişmiş"):
        save_copies(bundle, changed, edits(), tmp_path / "bozuk", root)
    assert not (tmp_path / "bozuk").exists()


def test_copy_names(tmp_path):
    assert copy_path(tmp_path, "x/a.jpg") == tmp_path / "x/a.png"
    (tmp_path / "x").mkdir()
    (tmp_path / "x/a.png").touch()
    assert copy_path(tmp_path, "x/a.jpg") == tmp_path / "x/a_jpg.png"


def test_code_shows_only_the_chosen_steps_in_order():
    assert step_lines(edits()) == []
    lines = step_lines(edits(**EVERYTHING))
    words = ("kırp(", '"L"', "eşitle", "GaussianBlur(1.5)", "kenarları_bul")
    assert len(lines) == 5
    assert all(w in line for w, line in zip(words, lines, strict=True))
    assert "sol=0.1, üst=0.05, sağ=0.93, alt=0.8" in lines[0]
