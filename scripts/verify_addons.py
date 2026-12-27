"""Prove every built add-on archive works on top of the core install.

Each archive is unpacked into a temporary data directory and activated exactly
like the app does it, then the add-on's packages are imported in a fresh
interpreter that has only the core environment plus that one archive.

That interpreter has the whole standard library and every core package; the packaged
app has only what the build put into it. So with ``--app PATH`` the packaged app must
also install each archive itself and pass the project's own tests that use it (see
frozen_addon_tests.py and frozen_addon_probe.py), and once more without any add-on.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from package_contents import (  # noqa: E402
    closure,
    core_distributions,
    core_modules,
    stdlib_modules,
)

from veri_ufku.addons import addon_spec, install  # noqa: E402

# Real work with each add-on, and with none (""), done by the packaged app.
IN_APP_TESTS = {
    "": (
        "tests/test_audio.py",
        "tests/test_charts.py",
        "tests/test_classification.py",
        "tests/test_exports.py",
        "tests/test_image_edits.py::test_copies_hold_the_prepared_pixels_and_keep_the_class_folders",
        "tests/test_image_edits.py::test_each_step_on_known_pixels",
        "tests/test_lifecycle.py",
        "tests/test_repro.py::test_profile_reference_bundle_exact_and_reopen_hash",
        "tests/test_workflow.py::test_compute_cache_and_branch_failure",
        "tests/test_workflow.py::test_headless_shared_worker",
    ),
    "neural": (
        "tests/test_neural.py",
        # The script test starts a separate Python, which the packaged app lacks.
        "tests/test_vision_network.py::test_large_network_learns_what_color_cannot_tell",
        "tests/test_vision_network.py::test_large_model_file_transfer_and_mismatch",
        "tests/test_vision_network.py::test_cancel_while_the_small_network_is_compared",
        "tests/test_recurrent.py::test_network_learns_a_pattern_the_simple_method_misses",
        "tests/test_recurrent.py::test_same_seed_same_numbers_and_threads_are_given_back",
        "tests/test_recurrent.py::test_constant_and_short_series_and_cancel",
        "tests/test_recurrent.py::test_backtest_does_not_see_later_values",
        "tests/test_recurrent.py::test_final_exam_keeps_the_chosen_network",
    ),
    "harita": ("tests/test_geo.py",),
    "bayes": ("tests/test_bayes.py",),
    "baglayicilar": (
        "tests/test_connectors.py::test_duckdb_native_readonly_external_disabled_and_source_hash",
        "tests/test_connectors.py::test_s3_object_signed_read_publish_without_an_account",
    ),
    "istatistik": (
        "tests/test_experiments.py",
        "tests/test_repro.py",
        "tests/test_statistical_models.py",
        "tests/test_survival.py",
        "tests/test_time_series.py",
        "tests/test_workflow.py",
    ),
    "ekmodeller": ("tests/test_optional_boosting.py",),
}

PROBE = """
import importlib, sys
from pathlib import Path
from veri_ufku.addons import activate, store
data = Path(sys.argv[1])
assert activate.activate_installed(data) == [sys.argv[2]], "not activated"
for name in sys.argv[3:]:
    module = importlib.import_module(name)
    print("ok", name, getattr(module, "__version__", ""))
"""


def pytest_folder(target: Path) -> Path:
    """pytest and what it needs, without anything the app should bring itself."""
    core = core_distributions()
    for name, dist in closure("pytest").items():
        if name in core:
            continue
        for file in dist.files or ():
            if ".." in file.parts or file.suffix == ".pyc":
                continue
            copy = target.joinpath(*file.parts)
            copy.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(dist.locate_file(file), copy)
    return target


def run_in_app(app: Path, script: str, *args: object) -> tuple[bool, str]:
    """Run one of the frozen_*.py scripts in the packaged app; the last arg is its report."""
    source = Path(__file__).with_name(script).read_text("utf-8")
    env = {**os.environ, "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1", "PYTEST_ADDOPTS": ""}
    env.pop("VU_TEST_HARD_EXIT", None)  # would end the app before the last checks
    command = [str(app), "-c", source, *map(str, args)]
    try:
        code = subprocess.run(command, cwd=app.parent, env=env, timeout=1200).returncode
    except subprocess.TimeoutExpired:
        code = "timeout"
    report = Path(args[-1])
    text = report.read_text("utf-8", "replace") if report.is_file() else "no report\n"
    return code == 0, f"exit {code}\n{text}"


def verify_in_app(app: Path, archive: Path | None, pytest: Path) -> bool:
    """Use the packaged app with one archive, or as it is downloaded (None)."""
    addon, digest, packages = "", "", []
    if archive is not None:
        digest = hashlib.sha256(archive.read_bytes()).hexdigest()
        with zipfile.ZipFile(archive) as z:
            addon = json.loads(z.read("addon.json"))["id"]
            names = [PurePosixPath(name) for name in z.namelist()]
        packages = sorted(
            {n.parts[0] for n in names if len(n.parts) == 2 and n.name == "__init__.py"}
            | {n.stem for n in names if len(n.parts) == 1 and n.suffix == ".py"}
        )
    package = ROOT / "src"
    # Windows cannot delete a DLL while the process that loaded it is ending.
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as scratch:
        folder = Path(scratch)
        (folder / "data").mkdir()
        plan = {
            "root": str(ROOT),
            "pytest": str(pytest),
            "tests": IN_APP_TESTS[addon],
            "scratch": str(folder / "tests"),
            "data": str(folder / "data"),
            "addon": addon,
            "archive": str(archive),
            "sha256": digest,
            "packages": packages,
            "modules": [] if addon else [*stdlib_modules(), *core_modules()],
            "imports": [] if addon else ["soundfile", "vosk"],
            "sources": []
            if addon
            else [f.relative_to(package).as_posix() for f in package.rglob("*.py")],
        }
        (folder / "plan.json").write_text(json.dumps(plan), encoding="utf-8")
        passed, text = run_in_app(
            app, "frozen_addon_tests.py", folder / "plan.json", folder / "report.txt"
        )
        if addon == "ekmodeller":
            (folder / "probe").mkdir()
            also, more = run_in_app(
                app,
                "frozen_addon_probe.py",
                archive,
                folder / "probe",
                folder / "probe.txt",
            )
            passed, text = passed and also, text + more
    print(f"== packaged app with {addon or 'no add-on'}: {text}", flush=True)
    return passed


def main(folder: str, app: Path | None = None) -> int:
    failures = 0
    archives = [path.resolve() for path in sorted(Path(folder).glob("addon-*.zip"))]
    for archive in archives:
        with zipfile.ZipFile(archive) as z:
            meta = json.loads(z.read("addon.json"))
        spec = addon_spec(meta["id"])
        with tempfile.TemporaryDirectory() as data:
            digest = hashlib.sha256(archive.read_bytes()).hexdigest()
            install.install_archive(Path(data), archive, digest, spec)
            # activate_one ran in this process; the probe starts clean.
            names = [n for n in spec.imports if n not in ("llvmlite",)]
            result = subprocess.run(
                [sys.executable, "-c", PROBE, data, spec.addon_id, *names],
                capture_output=True,
                text=True,
                env={**os.environ, "PYTHONPATH": str(ROOT / "src")},
            )
            print(f"== {spec.addon_id}\n{result.stdout}{result.stderr}", flush=True)
            failures += result.returncode != 0
    if app is not None:
        with tempfile.TemporaryDirectory() as extra, ThreadPoolExecutor(2) as pool:
            pytest = pytest_folder(Path(extra))
            jobs = [
                pool.submit(verify_in_app, app.resolve(), archive, pytest)
                for archive in (None, *archives)
            ]
            failures += sum(not job.result() for job in jobs)
    return 1 if failures else 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder")
    parser.add_argument("--app", type=Path, help="packaged Veri_Ufku executable")
    options = parser.parse_args()
    raise SystemExit(main(options.folder, options.app))
