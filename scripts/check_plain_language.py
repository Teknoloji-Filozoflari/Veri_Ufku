"""Arayüz metinlerinde teknik ya da İngilizce sözcük kapısı.

QML dosyalarındaki görünür metin özelliklerini (text, title, label, heading, detail,
placeholderText, hint, qsTr ... ) tarar ve docs/METIN_SOZLUGU.md içindeki yasak sözcük
listesine bakar. Eski metinler ``scripts/plain_language_baseline.json`` dosyasında
kayıtlıdır (şu an boş); kapı yalnız YENİ ihlalde başarısız olur. Değeri ekranda
metin değil iç kimlik olan bir satır, sonuna ``// plain-ok: gerekçe`` yorumu konarak
kapıdan çıkarılır. Bir metin düzeltildiğinde tabandan
silinir (``--update-baseline``); böylece liste yalnız küçülür.

Kullanım:
    python scripts/check_plain_language.py                  # kapı
    python scripts/check_plain_language.py --list           # ihlalleri dosya:satır ile yaz
    python scripts/check_plain_language.py --update-baseline
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
QML_DIR = ROOT / "src" / "veri_ufku" / "ui" / "qml"
BASELINE = Path(__file__).with_name("plain_language_baseline.json")

# Kullanıcıya görünen özellikler. Kimlik, dosya yolu ve renk gibi değerler burada yoktur.
VISIBLE_KEYS = (
    "text",
    "title",
    "label",
    "heading",
    "detail",
    "hint",
    "placeholderText",
    "subtitle",
    "eyebrow",
    "caption",
    "description",
    "summary",
    "lede",
    "emptyText",
    "Accessible.name",
    "Accessible.description",
    "ToolTip.text",
)

# docs/METIN_SOZLUGU.md §3: bu sözcükler kullanıcıya gösterilmez. Parantez içindeki
# yaygın terim (ilk geçişte açıklama) serbesttir.
BANNED = (
    "null",
    "nan",
    "fit",
    "fitted",
    "pipeline",
    "validation",
    "baseline",
    "seed",
    "dataset",
    "hash",
    "sha256",
    "rowid",
    "columnid",
    "dag",
    "dry-run",
    "preflight",
    "stratified",
    "leakage",
    "deneysel",
    "train-only",
    "typed",
    "widget",
    "kpi",
    "stale",
    "snapshot",
    "lineage",
    "manifest",
    "redaction",
    "immutable",
    "not_recorded",
    "kapsam full",
)
LETTER = "A-Za-z0-9_çğıöşüÇĞİÖŞÜ"
ALTERNATION = "|".join(re.escape(word) for word in BANNED)
PATTERN = re.compile(rf"(?<![{LETTER}])({ALTERNATION})(?![{LETTER}])", re.IGNORECASE)
PHASE = re.compile(r"\bFaz ?\d+\b|\bH-\d+\b")
KEY = re.compile(
    r"(?<![\w.])(" + "|".join(re.escape(k) for k in VISIBLE_KEYS) + r")\s*:(?!:)"
)
CONTINUES = re.compile(r"[+?:,(\[]\s*$")


def strip_parenthesised(text: str) -> str:
    """Açıklama parantezi içindeki yaygın terim serbesttir: "Başlangıç modeli (baseline)"."""
    previous = None
    while previous != text:
        previous = text
        text = re.sub(r"\([^()]*\)", " ", text)
    return text


def violations(text: str) -> list[str]:
    """Bir metindeki yasak sözcükler (küçük harf, tekrarsız, sıralı)."""
    body = strip_parenthesised(text)
    found = {m.group(1).lower() for m in PATTERN.finditer(body)}
    found |= {m.group(0) for m in PHASE.finditer(body)}
    return sorted(found)


def literals_after(lines: list[str], row: int, column: int):
    """Özellik değerindeki çift tırnaklı metinler; ``;`` ya da kapanan ``}`` değeri bitirir."""
    depth = 0
    out = []
    current = None
    index = row
    position = column
    while index < len(lines):
        line = lines[index]
        while position < len(line):
            char = line[position]
            if current is not None:
                if char == "\\" and position + 1 < len(line):
                    current.append(line[position + 1])
                    position += 2
                    continue
                if char == '"':
                    out.append("".join(current))
                    current = None
                else:
                    current.append(char)
            elif char == '"':
                current = []
            elif char == "/" and line[position : position + 2] == "//":
                break
            elif char in "([{":
                depth += 1
            elif char in ")]}":
                depth -= 1
                if depth < 0:
                    return out
            elif char == ";" and depth == 0:
                return out
            position += 1
        if current is not None:
            current.append("\n")
        elif depth <= 0 and not CONTINUES.search(line.split("//")[0].rstrip()):
            return out
        index += 1
        position = 0
    return out


def visible_strings(source: str):
    """(satır, metin) çiftleri: görünür özelliklerin değerindeki çift tırnaklı metinler."""
    lines = source.splitlines()
    for row, line in enumerate(lines):
        if "qsTranslate(" in line:
            continue  # çeviri anahtarı: ekrandaki metin çeviri kataloğundan gelir
        if "plain-ok" in line:
            continue  # satır sonu yorumu: değer ekranda metin değil, iç kimliktir
        for match in KEY.finditer(line):
            for text in literals_after(lines, row, match.end()):
                if len(text) >= 3 and re.search(r"[A-Za-zçğıöşüÇĞİÖŞÜ]", text):
                    yield row + 1, text


def scan(directory: Path = QML_DIR) -> list[tuple[str, int, str, list[str]]]:
    """Tüm QML dosyalarındaki ihlaller: (dosya, satır, metin, yasak sözcükler)."""
    found = []
    for path in sorted(directory.glob("*.qml")):
        for line, text in visible_strings(path.read_text(encoding="utf8")):
            words = violations(text)
            if words:
                found.append((path.name, line, text, words))
    return found


def load_baseline() -> dict[str, list[str]]:
    if not BASELINE.exists():
        return {}
    return json.loads(BASELINE.read_text(encoding="utf8"))


def as_baseline(found) -> dict[str, list[str]]:
    table: dict[str, set[str]] = {}
    for name, _line, text, _words in found:
        table.setdefault(name, set()).add(text)
    return {name: sorted(texts) for name, texts in sorted(table.items())}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--list", action="store_true", help="tüm ihlalleri yaz")
    parser.add_argument("--update-baseline", action="store_true")
    args = parser.parse_args(argv)
    found = scan()
    if args.update_baseline:
        table = as_baseline(found)
        BASELINE.write_text(
            json.dumps(table, ensure_ascii=False, indent=1) + "\n", encoding="utf8"
        )
        total = sum(len(v) for v in table.values())
        print(f"Taban yazıldı: {total} eski metin, {len(table)} dosya.")
        return 0
    known = load_baseline()
    new = [item for item in found if item[2] not in set(known.get(item[0], ()))]
    if args.list:
        for name, line, text, words in found:
            mark = "yeni" if (name, line, text, words) in new else "eski"
            print(f"{mark} {name}:{line} [{', '.join(words)}] {text[:100]}")
    if new:
        print(
            f"HATA: {len(new)} yeni metinde yasak sözcük var "
            "(docs/METIN_SOZLUGU.md karşılıklarını kullan):"
        )
        for name, line, text, words in new:
            print(f"  {name}:{line} [{', '.join(words)}] {text[:120]}")
        return 1
    current = {(name, text) for name, _line, text, _words in found}
    stale = [
        (name, text)
        for name, texts in known.items()
        for text in texts
        if (name, text) not in current
    ]
    note = (
        f"; {len(stale)} eski kayıt artık yok (--update-baseline ile temizle)"
        if stale
        else ""
    )
    print(
        f"PASS: yeni yasak sözcük yok; tabanda {sum(len(v) for v in known.values())} "
        f"eski metin kaldı{note}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
