"""Exclusive atomic export: an existing file, source or project artifact is never replaced."""

from pathlib import Path

from veri_ufku.compat import publish_exclusive
from veri_ufku.importers.delimited import Control, hash_artifact
from veri_ufku.storage.project_model import ProjectError


def export(result, destination, fmt, project_root, control=None):
    control = control or Control()
    path = Path(destination).absolute()
    if fmt not in ("png", "svg", "pdf") or path.suffix.lower() != "." + fmt:
        raise ProjectError("PNG/SVG/PDF için aynı uzantılı yeni hedef seç.")
    if (
        path.parent.resolve() != path.parent
        or path.is_symlink()
        or path.exists()
        or path.is_relative_to(Path(project_root).resolve())
    ):
        raise ProjectError("Proje klasörünün dışında yeni bir dosya adı seç.")
    source = Path(result["paths"][fmt])
    if hash_artifact(source, control) != result["fingerprints"][fmt]:
        raise ProjectError("Çizimin dosyası değişmiş. Grafiği yeniden çiz.")

    def write(out):
        with source.open("rb") as inp:
            while chunk := inp.read(1024**2):
                control.check()
                out.write(chunk)
        control.check()
        return dict(
            exported=str(path), format=fmt, dataset_version=result["dataset_version"]
        )

    return publish_exclusive(path.parent, path.name, write)
