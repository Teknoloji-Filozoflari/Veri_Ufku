"""Run INSIDE an installed package: what depends on this system, not on the build.

``check_installed.sh`` passes this file's text to ``veri-ufku -c``.
"""

import os
import platform
import sys
import tempfile
from pathlib import Path

from veri_ufku.addons import install
from veri_ufku.compat import user_dirs
from veri_ufku.storage.project_store import ProjectStore

index = install.fetch_index()
print("ok add-on list", len(index["addons"]), "archives", flush=True)
for folder in user_dirs():
    folder.mkdir(parents=True, exist_ok=True)
    assert os.access(folder, os.W_OK), folder
with tempfile.TemporaryDirectory(dir=user_dirs()[3]) as scratch:
    ProjectStore.create(Path(scratch) / "deneme").close()
print("ok project in", user_dirs()[3], flush=True)
print("system", platform.platform(), sys.executable, flush=True)
