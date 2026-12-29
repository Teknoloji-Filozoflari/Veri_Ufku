"""Run INSIDE the packaged app: install one add-on and use it.

``verify_addons.py --app`` passes this file's text to ``Veri_Ufku -c`` with a plan
file. The app installs the archive with its own code, imports its packages and then
runs some of the project's own tests with the app's code, libraries and workers.
A skipped test counts as a failure: it means the add-on could not be used. Everything
printed goes to a file because a windowed Windows program has no console.
"""

import importlib
import importlib.util
import json
import os
import sys
import traceback
from pathlib import Path


class Outcomes:
    """pytest plugin: counts what ran and names everything that did not pass."""

    def __init__(self):
        self.passed, self.failed = 0, []

    def pytest_runtest_logreport(self, report):
        if not report.passed:
            self.failed.append(f"{report.outcome} {report.nodeid}")
        elif report.when == "call":
            self.passed += 1

    def pytest_collectreport(self, report):
        if not report.passed:
            self.failed.append(f"{report.outcome} {report.nodeid}")


def missing_modules(names):
    """Listed modules that the app cannot find; importing parents is part of the test."""
    wanted, missing = set(names), []
    for name in names:
        try:
            found = importlib.util.find_spec(name) is not None
        except ImportError as error:
            # The parent package needs something else. Blame it only if it is ours.
            found = error.name not in wanted
        except Exception as error:  # noqa: BLE001 - the parent is there but refuses to load
            print("note", name, repr(error))
            found = True
        if not found:
            missing.append(name)
    return missing


def install_addon(plan):
    from veri_ufku.addons import addon_spec, install

    spec, data = addon_spec(plan["addon"]), Path(plan["data"]).resolve()
    install.install_archive(data, Path(plan["archive"]), plan["sha256"], spec)
    for name in plan["packages"]:
        origin = importlib.util.find_spec(name)
        places = [origin.origin, *(origin.submodule_search_locations or ())]
        assert any(p and data in Path(p).resolve().parents for p in places), (
            f"the app carries its own {name}: {places}"
        )
    return spec.imports


def main(plan):
    import veri_ufku

    app = Path(sys._MEIPASS).resolve()
    # A macOS app keeps its data files in Resources, with links in Frameworks.
    inside = app.parent if sys.platform == "darwin" else app
    assert inside in Path(veri_ufku.__file__).resolve().parents, veri_ufku.__file__
    assert sys.flags.utf8_mode, (
        "the app would write Turkish text in the system code page"
    )
    missing = missing_modules(plan["modules"])
    assert not missing, f"{len(missing)} modules are not in the package: {missing}"
    sources = [name for name in plan["sources"] if not (app / name).is_file()]
    assert not sources, f"the app's own source files are not in the package: {sources}"
    print("ok", len(plan["modules"]), "modules,", len(plan["sources"]), "source files")
    imports = install_addon(plan) if plan["addon"] else plan["imports"]
    sys.path.append(plan["pytest"])
    os.chdir(plan["root"])
    import pytest

    outcomes = Outcomes()
    options = ["-q", "--tb=short", "--durations=5", "-p", "no:cacheprovider"]
    code = pytest.main(
        [*options, "--basetemp", plan["scratch"], *plan["tests"]], plugins=[outcomes]
    )
    assert code == 0 and not outcomes.failed, f"pytest {code}: {outcomes.failed}"
    assert outcomes.passed >= len(plan["tests"]), f"only {outcomes.passed} tests ran"
    # Last: the app must be the first to load an add-on, with the settings it chooses.
    for name in imports:
        module = importlib.import_module(name)
        print("ok", name, getattr(module, "__version__", ""))


if __name__ == "__main__":
    plan, code = json.loads(Path(sys.argv[1]).read_text("utf-8")), 1
    sys.stdout = sys.stderr = open(sys.argv[2], "w", buffering=1, encoding="utf-8")
    try:
        main(plan)
        code = 0
    except BaseException:  # noqa: BLE001 - written to the report
        traceback.print_exc()
    sys.stdout.flush()
    os._exit(code)
