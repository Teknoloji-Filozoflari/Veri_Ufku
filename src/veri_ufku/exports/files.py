"""Exclusive artifact publication outside the project; never replace a source."""

import hashlib
from pathlib import Path

from veri_ufku.compat import publish_exclusive
from veri_ufku.importers.delimited import Control
from veri_ufku.storage.project_model import ProjectError


def publish(source, destination, project_root, control=None):
    control = control or Control()
    path = Path(destination).absolute()
    if (
        path.parent.resolve() != path.parent
        or path.exists()
        or path.is_symlink()
        or path.is_relative_to(Path(project_root).resolve())
    ):
        raise ProjectError(
            "Yeni, proje dışında ve symlink olmayan bir çıktı dosyası seç. Mevcut kaynak/dosya korunur."
        )

    def write(out):
        digest = hashlib.sha256()
        size = 0
        with Path(source).open("rb") as inp:
            while chunk := inp.read(1024**2):
                control.check()
                out.write(chunk)
                digest.update(chunk)
                size += len(chunk)
        control.check()
        return dict(path=str(path), size=size, sha256=digest.hexdigest())

    return publish_exclusive(path.parent, path.name, write)


def publish_text(text, destination, project_root, suffix):
    """Write shown code to a new file; an existing file is never replaced."""
    path = Path(destination)
    if not path.is_absolute():
        raise ProjectError("Kayıt yeri eksik. Konum seç düğmesiyle bir klasör seç.")
    if path.suffix != suffix:
        path = path.with_name(path.name + suffix)
    path = path.parent.resolve() / path.name
    if path.is_relative_to(Path(project_root).resolve()):
        raise ProjectError("Proje klasörünün içine kaydedilemez. Başka bir klasör seç.")
    if path.exists() or path.is_symlink():
        raise ProjectError("Bu adda bir dosya var. Başka bir ad yaz.")
    if not path.parent.is_dir():
        raise ProjectError("Klasör bulunamadı. Başka bir klasör seç.")
    publish_exclusive(path.parent, path.name, lambda out: out.write(text.encode()))
    return path
