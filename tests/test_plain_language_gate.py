"""Düz Türkçe metin kapısı: yasak sözcükleri bulur, eski kayıtları tabana bağlar."""

import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "check_plain_language.py"


@pytest.fixture(scope="module")
def gate():
    spec = importlib.util.spec_from_file_location("check_plain_language", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_banned_words_are_found_and_parentheses_are_allowed(gate):
    assert gate.violations("Başlangıç modeli (baseline)") == []
    assert gate.violations("Modeli fit et ve seed ver") == ["fit", "seed"]
    assert gate.violations("Boş değer sayısı") == []
    # Sözcüğün içinde geçen parça yasak sayılmaz.
    assert gate.violations("Profil ve fitness") == []
    assert gate.violations("Faz 12 kapsamı") == ["Faz 12"]


def test_visible_properties_are_scanned_in_inline_and_multiline_form(gate):
    source = (
        'UiLabel {text:"Tüm dataset hazır";objectName:"dataset_id"}\n'
        "UiLabel {\n"
        '    text: cond ? "Güvenli metin" :\n'
        '        "pipeline kuruldu"\n'
        '    objectName: "pipeline"\n'
        "}\n"
        'UiButton { title: qsTr("Tamam"); Accessible.name: "Null işareti" }\n'
    )
    found = {text for _line, text in gate.visible_strings(source)}
    assert "Tüm dataset hazır" in found
    assert "pipeline kuruldu" in found
    assert "Null işareti" in found
    # Kimlik özellikleri görünür metin sayılmaz.
    assert "dataset_id" not in found
    assert "pipeline" not in found


def test_translation_keys_are_skipped(gate):
    source = 'Item { detail: qsTranslate("Shell", "No dataset analysis") }'
    assert list(gate.visible_strings(source)) == []


def test_plain_ok_comment_exempts_internal_identifier_values(gate):
    source = (
        'UiTextField { text: "dataset.profile" }  // plain-ok: iç kimlik\n'
        'UiTextField { text: "dataset.profile" }\n'
    )
    assert [line for line, _text in gate.visible_strings(source)] == [2]


def test_repository_has_no_new_technical_words(gate):
    known = gate.load_baseline()
    new = [
        (name, line, text)
        for name, line, text, _words in gate.scan()
        if text not in set(known.get(name, ()))
    ]
    assert new == [], "Yeni teknik sözcük: docs/METIN_SOZLUGU.md karşılıklarını kullan"
