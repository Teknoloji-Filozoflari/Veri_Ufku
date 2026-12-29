"""Turn the PyInstaller Linux folder into an AppImage, a .deb and an .rpm.

All three hold the same files as Veri_Ufku-linux-x64.tar.gz, so what was tested in one
of them is what the others install. Build that folder on the oldest supported system:
the packages need the glibc of the machine that built it.

    python scripts/build_linux_packages.py --bundle packaging/pyinstaller/dist/Veri_Ufku \
        --out dist/linux --build-number 12 --appimagetool TOOL --appimage-runtime FILE
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import tempfile
import tomllib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILES = ROOT / "packaging" / "linux"
ASSETS = ROOT / "src/veri_ufku/assets/branding"
APP_ID = "org.veriufku.Veri_Ufku"
ICON_SIZES = (16, 24, 32, 48, 64, 128, 256, 512)
# What the folder deliberately leaves to the system: glibc, the C++ runtime (an older
# copy stops newer graphics drivers), the graphics entry points and the display clients.
# Shared library name -> Debian package; the .rpm asks for the library itself.
SYSTEM_LIBRARIES = {
    "libEGL.so.1": "libegl1",
    "libGL.so.1": "libgl1",
    "libdrm.so.2": "libdrm2",
    "libgcc_s.so.1": "libgcc-s1",
    "libstdc++.so.6": "libstdc++6 (>= 12)",
    "libwayland-client.so.0": "libwayland-client0",
    "libwayland-cursor.so.0": "libwayland-cursor0",
    "libwayland-egl.so.1": "libwayland-egl1",
    "libxcb.so.1": "libxcb1",
}
# Only for Qt parts that the app never opens (web view, compositor, sound playback).
UNUSED_LIBRARIES = {"libpulse.so.0", "libwayland-server.so.0", "libxcb-dri3.so.0"}
GLIBC = re.compile(
    r"^(ld-linux-x86-64|lib(c|m|dl|pthread|resolv|rt|util|mvec))\.so\.\d$"
)
GLIBC_VERSION = "2.35"


def needed_libraries(bundle: Path) -> set[str]:
    """Libraries that files in the folder link to and the folder does not hold."""
    present, programs = set(), []
    for path in bundle.rglob("*"):
        present.add(path.name)
        if path.is_file() and not path.is_symlink():
            with path.open("rb") as stream:
                if stream.read(4) == b"\x7fELF":
                    programs.append(path)

    def linked(path):
        command = ["readelf", "-dW", str(path)]
        text = subprocess.run(command, capture_output=True, text=True, check=True)
        return re.findall(r"\(NEEDED\).*\[(.+?)\]", text.stdout)

    with ThreadPoolExecutor() as pool:
        wanted = {name for names in pool.map(linked, programs) for name in names}
    return {name for name in wanted - present if not GLIBC.match(name)}


def check_libraries(bundle: Path) -> None:
    unknown = needed_libraries(bundle) - set(SYSTEM_LIBRARIES) - UNUSED_LIBRARIES
    if unknown:
        raise SystemExit(
            "Neither in the folder nor declared as a dependency: "
            + ", ".join(sorted(unknown))
        )


def link(source: str, copy: str) -> None:
    os.link(source, copy, follow_symlinks=False)


def stage(bundle: Path, target: Path, place=link) -> Path:
    """The /usr tree that all packages share; big files are links by default."""
    usr = target / "usr"
    shutil.copytree(
        bundle,
        usr / "lib/veri-ufku",
        symlinks=True,
        copy_function=place,
    )
    small = {
        "bin/veri-ufku": FILES / "veri-ufku",
        f"share/applications/{APP_ID}.desktop": ASSETS / f"{APP_ID}.desktop",
        f"share/metainfo/{APP_ID}.metainfo.xml": FILES / f"{APP_ID}.metainfo.xml",
        "share/doc/veri-ufku/copyright": ROOT / "LICENSE",
    }
    for size in ICON_SIZES:
        name = f"share/icons/hicolor/{size}x{size}/apps/{APP_ID}.png"
        small[name] = ASSETS / f"icon-{size}.png"
    for name, source in small.items():
        copy = usr / name
        copy.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, copy)
        copy.chmod(0o755 if name.startswith("bin/") else 0o644)
    for folder in (target, *target.rglob("*")):
        if folder.is_dir() and not folder.is_symlink():
            folder.chmod(0o755)
    return target


def build_appimage(tree: Path, output: Path, tool: Path, runtime: Path) -> None:
    shutil.copyfile(FILES / "AppRun", tree / "AppRun")
    (tree / "AppRun").chmod(0o755)
    shutil.copyfile(ASSETS / f"{APP_ID}.desktop", tree / f"{APP_ID}.desktop")
    shutil.copyfile(ASSETS / "icon-256.png", tree / f"{APP_ID}.png")
    (tree / ".DirIcon").symlink_to(f"{APP_ID}.png")
    environment = {**os.environ, "ARCH": "x86_64", "APPIMAGE_EXTRACT_AND_RUN": "1"}
    command = [str(tool), "--no-appstream", "--runtime-file", str(runtime)]
    for option in ("-Xcompression-level", "16", "-b", "256K"):
        command += ["--mksquashfs-opt", option]
    subprocess.run([*command, str(tree), str(output)], check=True, env=environment)
    output.chmod(0o755)


def build_deb(tree: Path, output: Path, version: str, number: int) -> None:
    depends = [f"libc6 (>= {GLIBC_VERSION})", *SYSTEM_LIBRARIES.values(), "fontconfig"]
    installed = subprocess.run(
        ["du", "-sk", str(tree / "usr")], capture_output=True, text=True, check=True
    ).stdout.split()[0]
    (tree / "DEBIAN").mkdir(mode=0o755)
    (tree / "DEBIAN/control").write_text(
        f"""Package: veri-ufku
Version: {version}+{number}-1
Section: science
Priority: optional
Architecture: amd64
Maintainer: Teknoloji Filozoflari <noreply@users.noreply.github.com>
Installed-Size: {installed}
Depends: {", ".join(depends)}
Homepage: https://github.com/Teknoloji-Filozoflari/Veri_Ufku
Description: Local and offline data science workspace
 Veri_Ufku imports data, cleans it with reversible steps, draws charts, runs
 statistical analyses and trains models on your own computer.
""",
        encoding="utf-8",
    )
    # Packed by hand: this system's dpkg-deb has no strong Zstandard level, and its xz
    # took ten minutes. Debian 12 and Ubuntu 22.04 read the result.
    pack = ["tar", "--owner=0", "--group=0", "--numeric-owner", "--sort=name"]
    pack += ["--use-compress-program=zstd -16 -T0 -q"]
    with tempfile.TemporaryDirectory(dir=output.parent) as scratch:
        Path(scratch, "debian-binary").write_text("2.0\n", encoding="ascii")
        control, data = Path(scratch, "control.tar.zst"), Path(scratch, "data.tar.zst")
        subprocess.run(
            [*pack, "-C", str(tree / "DEBIAN"), "-cf", str(control), "."], check=True
        )
        subprocess.run(
            [*pack, "-C", str(tree), "--exclude=./DEBIAN", "-cf", str(data), "."],
            check=True,
        )
        output.unlink(missing_ok=True)
        members = ["debian-binary", control.name, data.name]
        subprocess.run(["ar", "qcS", str(output), *members], check=True, cwd=scratch)
    subprocess.run(["dpkg-deb", "--info", str(output)], check=True)


def build_rpm(tree: Path, output: Path, version: str, number: int) -> None:
    requires = [
        f"libc.so.6(GLIBC_{GLIBC_VERSION})(64bit)",
        *(f"{name}()(64bit)" for name in SYSTEM_LIBRARIES),
        "fontconfig",
    ]
    with tempfile.TemporaryDirectory(dir=output.parent) as top:
        defines = {
            "_topdir": top,
            "app_version": version,
            "app_release": str(number),
            "app_tree": str(tree),
            "app_requires": "Requires: " + ", ".join(requires),
        }
        command = ["rpmbuild", "-bb", "--target", "x86_64"]
        for name, value in defines.items():
            command += ["--define", f"{name} {value}"]
        subprocess.run([*command, str(FILES / "veri-ufku.spec")], check=True)
        (built,) = Path(top).glob("RPMS/x86_64/*.rpm")
        shutil.move(built, output)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=ROOT / "dist/linux")
    parser.add_argument("--build-number", type=int, default=0)
    parser.add_argument("--appimagetool", type=Path, required=True)
    parser.add_argument("--appimage-runtime", type=Path, required=True)
    args = parser.parse_args()
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    version, number = project["project"]["version"], args.build_number
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    check_libraries(args.bundle)
    # Next to the output, not in /tmp: two trees are hard links to the same files. The
    # .deb has its own copies, because rpmbuild adds and removes links while tar reads,
    # and tar then stops with "file changed as we read it".
    with tempfile.TemporaryDirectory(dir=out) as scratch:
        trees = {
            kind: stage(args.bundle.resolve(), Path(scratch, kind))
            for kind in ("appimage", "rpm")
        }
        trees["deb"] = stage(
            args.bundle.resolve(), Path(scratch, "deb"), place=shutil.copy2
        )
        tools = (args.appimagetool.resolve(), args.appimage_runtime.resolve())
        jobs = {
            build_appimage: (
                trees["appimage"],
                out / "Veri_Ufku-x86_64.AppImage",
                *tools,
            ),
            build_deb: (trees["deb"], out / "veri-ufku_amd64.deb", version, number),
            build_rpm: (trees["rpm"], out / "veri-ufku.x86_64.rpm", version, number),
        }
        with ThreadPoolExecutor() as pool:
            for job in [pool.submit(build, *what) for build, what in jobs.items()]:
                job.result()
    for path in sorted(out.iterdir()):
        print(f"{path.name} {path.stat().st_size / 1e6:.1f} MB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
