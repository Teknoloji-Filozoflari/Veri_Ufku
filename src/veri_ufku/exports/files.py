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
            "Yeni, proje dışında ve symlink olmayan bir çıktı dosyası seçin. Mevcut kaynak/dosya korunur."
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
