"""MSIX paket klasörü hazırlığı (makeappx gerektirmez)."""

import importlib.util
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

SPEC = importlib.util.spec_from_file_location(
    "build_msix", Path(__file__).resolve().parents[1] / "scripts" / "build_msix.py"
)
msix = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(msix)


def test_version_has_four_parts():
    assert msix.project_version().count(".") == 3


def test_manifest_is_valid_xml_and_escapes_publisher():
    text = msix.manifest_text('CN=Ali & "Veli"', "0.1.0.0")
    root = ET.fromstring(text)
    ns = "{http://schemas.microsoft.com/appx/manifest/foundation/windows10}"
    identity = root.find(ns + "Identity")
    assert identity.get("Publisher") == 'CN=Ali & "Veli"'
    assert identity.get("Version") == "0.1.0.0"
    with pytest.raises(ValueError):
        msix.manifest_text(" ", "0.1.0.0")


def test_stage_builds_folder_with_logos(tmp_path):
    from PIL import Image

    frozen = tmp_path / "dist"
    frozen.mkdir()
    (frozen / "Veri_Ufku.exe").write_bytes(b"MZ")
    out = msix.stage(frozen, tmp_path / "msix", "CN=Test")
    assert (out / "AppxManifest.xml").is_file() and (out / "Veri_Ufku.exe").is_file()
    for name, size in msix.LOGOS.items():
        assert Image.open(out / "Assets" / name).size == (size, size)
    with pytest.raises(FileNotFoundError):
        msix.stage(tmp_path / "yok", tmp_path / "x", "CN=Test")
