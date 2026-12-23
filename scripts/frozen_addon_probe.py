"""Run INSIDE the packaged app: install the "Ek modeller" archive and train with it.

``verify_addons.py --app`` passes this file's text to ``Veri_Ufku -c`` with the
archive, an empty data directory and a result file. It uses the app's own install
code and its own worker process, so it fails when the package lacks a standard
library or SciPy module, or the OpenMP library, that the add-on needs. The result
goes to a file because a windowed Windows program has no console output.
"""

import hashlib
import multiprocessing
import os
import sys
import traceback
from pathlib import Path


def windows_runtimes():
    """The C++ and OpenMP DLLs must be the app's own, not this computer's."""
    import ctypes

    kernel = ctypes.WinDLL("kernel32")
    kernel.GetModuleHandleW.restype = ctypes.c_void_p
    kernel.GetModuleFileNameW.argtypes = (
        ctypes.c_void_p,
        ctypes.c_wchar_p,
        ctypes.c_uint32,
    )
    app = Path(sys.executable).resolve().parent
    lines = []
    for name in ("vcomp140.dll", "msvcp140.dll", "vcruntime140.dll"):
        buffer = ctypes.create_unicode_buffer(1024)
        handle = kernel.GetModuleHandleW(name)
        assert handle, name + " is not loaded"
        kernel.GetModuleFileNameW(handle, buffer, len(buffer))
        path = Path(buffer.value).resolve()
        assert app in path.parents, f"{name} came from {path}"
        lines.append(f"ok {path.relative_to(app)}")
    return lines


def probe(archive, data):
    import numpy as np
    import polars as pl

    from veri_ufku.addons import addon_spec, install
    from veri_ufku.domain.contracts import ComputeBudget
    from veri_ufku.modeling.family_contracts import (
        FAMILY_LABELS,
        FamilyOptions,
        available,
    )
    from veri_ufku.modeling.optional_families import estimator, library_version
    from veri_ufku.modeling.worker import ranking_entry
    from veri_ufku.storage.project_store import file_hash

    assert getattr(sys, "frozen", False), "not the packaged app"
    for method in FAMILY_LABELS:
        assert not available(method)[0], method + " is inside the package"
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    install.install_archive(data, archive, digest, addon_spec("ekmodeller"))
    lines = []
    rng = np.random.default_rng(3)
    X = rng.normal(size=(240, 3))
    y = 3 * X[:, 0] - X[:, 1]
    frame = pl.DataFrame(
        {
            "__vu_row_id": [f"r{i}" for i in range(240)],
            "sorgu": [f"q{i // 12:02d}" for i in range(240)],
            "ilgi": np.clip(np.floor(y / 2 + 1.5), 0, 3).astype(int),
            "a": X[:, 0],
            "b": X[:, 1],
        }
    )
    source = data / "ranking.parquet"
    frame.write_parquet(source)
    request = dict(
        path=str(source),
        fingerprint=file_hash(source),
        columns=[dict(id=n, name=n) for n in frame.columns[1:]],
        version_id="v1",
    )
    for method in FAMILY_LABELS:
        for purpose, target in (("regression", y), ("classification", y > 0)):
            model = estimator(method, purpose, FamilyOptions(), 7, [False] * 3)
            model.fit(X[:180], target[:180])
            found = np.asarray(model.predict(X[180:]))
            if purpose == "regression":
                assert np.corrcoef(found, y[180:])[0, 1] > 0.8, method
            else:
                assert (found == target[180:]).mean() > 0.8, method
        module = Path(sys.modules[method].__file__)
        assert data in module.parents, f"{method} came from {module}"
        # The app's real ranking worker: a separate process started after install.
        context = multiprocessing.get_context("spawn")
        receiver, sender = context.Pipe(duplex=False)
        cancel = context.Event()  # kept alive until the worker has opened it
        settings = dict(
            method=method, query_group="sorgu", relevance="ilgi", features=["a", "b"]
        )
        process = context.Process(
            target=ranking_entry,
            args=(request, settings, str(data), cancel, sender, ComputeBudget()),
        )
        process.start()
        sender.close()
        kind = "progress"
        while kind == "progress":
            assert receiver.poll(180), method + " worker gave no answer"
            kind, value = receiver.recv()
        process.join(60)
        assert kind == "result", f"{method} worker: {kind} {value}"
        assert value["beats_random"], method
        lines.append(f"ok {method} {library_version(method)}")
    if sys.platform == "win32":
        lines += windows_runtimes()
    return lines


if __name__ == "__main__":
    code = 1
    try:
        text = "\n".join(probe(Path(sys.argv[1]), Path(sys.argv[2]).resolve()))
        code = 0
    except BaseException:  # noqa: BLE001 - written to the result file
        text = traceback.format_exc()
    Path(sys.argv[3]).write_text(text + "\n", encoding="utf-8")
    os._exit(code)
