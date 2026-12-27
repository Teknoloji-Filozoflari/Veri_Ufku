"""PNG copies of prepared images in a brand-new folder; the originals are only read."""

import hashlib
import shutil
import zipfile
from pathlib import Path, PurePosixPath

from PIL import Image

from veri_ufku.importers.delimited import Control
from veri_ufku.importers.images import decode
from veri_ufku.importers.sources import safe_member
from veri_ufku.modeling.image_edits import prepare
from veri_ufku.storage.project_model import ProjectError


def read_image(bundle, record):
    """RGB pixels of one imported image, checked against its import record."""
    safe_member(record["member"])
    raw = bundle.read(record["member"])
    if hashlib.sha256(raw).hexdigest() != record["sha256"]:
        raise ProjectError(
            "Aktarılan bir görüntü sonradan değişmiş. Klasörü yeniden aktar."
        )
    return decode(raw)[0]


def new_folder(destination, project_root):
    path = Path(destination)
    if not path.is_absolute():
        raise ProjectError("Kayıt yeri eksik. Konum seç düğmesiyle bir klasör seç.")
    if not path.parent.is_dir():
        raise ProjectError("Klasör bulunamadı. Başka bir klasör seç.")
    path = path.parent.resolve() / path.name
    if path.is_relative_to(Path(project_root).resolve()):
        raise ProjectError("Proje klasörünün içine kaydedilemez. Başka bir klasör seç.")
    try:
        path.mkdir()
    except FileExistsError:
        raise ProjectError(
            "Bu adda bir klasör var. Kopyalar için yeni bir ad yaz."
        ) from None
    return path


def copy_path(folder, member):
    """a.jpg → a.png; when that name is taken, a_jpg.png."""
    name = PurePosixPath(member)
    target = folder / name.with_suffix(".png")
    if target.exists():
        target = target.with_name(f"{name.stem}_{name.suffix[1:]}.png")
    return target


def save_copies(bundle_path, records, edits, destination, project_root, control=None):
    """(folder, count); a stopped or failed job leaves nothing behind."""
    control = control or Control()
    folder = new_folder(destination, project_root)
    try:
        with zipfile.ZipFile(bundle_path) as bundle:
            for number, record in enumerate(records, 1):
                control.check()
                pixels = prepare(read_image(bundle, record), edits)
                target = copy_path(folder, record["member"])
                target.parent.mkdir(parents=True, exist_ok=True)
                with target.open("xb") as out:
                    Image.fromarray(pixels).save(out, format="PNG")
                control.progress("Kopyalar kaydediliyor", number, len(records))
        return folder, len(records)
    except BaseException:
        # Klasörü yukarıda biz açtık; içinde yalnız bu işin yazdıkları var.
        shutil.rmtree(folder, ignore_errors=True)
        raise
