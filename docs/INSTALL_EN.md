# Veri_Ufku — installation

Download the file for your system from the
[preview release](https://github.com/Teknoloji-Filozoflari/Veri_Ufku/releases/tag/onizleme).
Python is not needed.

| System | File | Start |
|---|---|---|
| Windows 10 / 11 x64 | `Veri_Ufku-Setup-x64.exe` | Run it, then open Veri_Ufku from the Start menu |
| Windows, portable | `Veri_Ufku-windows-x64.zip` | Extract everything, run `Veri_Ufku.exe` |
| macOS, Apple Silicon | `Veri_Ufku-macos-arm64.zip` | Move `Veri_Ufku.app` to Applications |
| Linux AppImage | `Veri_Ufku-x86_64.AppImage` | `chmod +x`, then run it |
| Debian, Ubuntu | `veri-ufku_amd64.deb` | `sudo apt install ./veri-ufku_amd64.deb` |
| Fedora | `veri-ufku.x86_64.rpm` | `sudo dnf install ./veri-ufku.x86_64.rpm` |
| Snap | `veri-ufku_amd64.snap` | `sudo snap install --dangerous ./veri-ufku_amd64.snap` |
| Nix | flake | `nix run github:Teknoloji-Filozoflari/Veri_Ufku` |
| Linux, portable | `Veri_Ufku-linux-x64.tar.gz` | Unpack, run `Veri_Ufku/Veri_Ufku` |

Linux files need glibc 2.35 or newer (Ubuntu 22.04, Debian 12). No package is signed:
Windows SmartScreen asks for **More info → Run anyway**, and macOS needs one
**Open Anyway** in System Settings → Privacy & Security after the first try.
Updating or removing keeps your projects, settings and add-ons; removing the Snap
also removes its own data area, so keep projects in your home folder.

## CPU core and optional environments

CPython3.13.15, PySide6/QML.
Install the CPU core with the reviewed lock (`uv sync --locked --no-dev`) for
source development; this is not a complete offline installer. Optional profiles:
formats, arrays, geospatial, audio, graphs, statistics-advanced, neural (CPU torch),
bayes, connectors, privacy and audio-speech. Select only the extras needed for a
compatible stack. Do not assume every model backend fits a single Python runtime.

The application does not automatically provision or route external worker
virtual environments. Incompatible stacks require a separately reviewed worker
contract and deployment; this capability is unavailable here. Environment profile
import is a data-only comparison, not pip execution or environment activation.

Open Report → package/environment status. Explicit refresh reads installed version
metadata, QML/plugin files, native distribution and driver presence; it does not
prove native/GPU execution. Artifact backend versions and local model folder bytes
can be inspected without loading executable model objects. No model is downloaded
on startup. Model weights/licenses/language are validated by their own adapters.

An application `.flatpak` bundle excludes its runtime, GPU drivers and operating
system prerequisites. A clean machine offline installer and local extras installer
are unavailable unless separately recorded as tested. A reused pinned runtime in a
fresh app sandbox is not a clean-machine offline installation test.

Updates are explicit host Flatpak operations. The GUI checks a locally selected
artifact digest and prepares a rollback plan; it does not install or restart the
application. A digest verifies integrity only: obtain it through an independently
trusted publisher channel. Unsigned local candidates are not authenticated releases.
Keep the previous application commit AND a separate complete backup of the closed
project. Reverting an application commit does not reverse project schema migration;
an older app may refuse a newer schema. Restore a backup into a separate directory
without overwriting later work.

Current systems tested, actual package proofs and untested limits are recorded in
[Phase74 evidence](evidence/PHASE74.md). Pardus/Debian and CachyOS/Arch are not
interchangeable certifications. No external release is published by the build/CI.
