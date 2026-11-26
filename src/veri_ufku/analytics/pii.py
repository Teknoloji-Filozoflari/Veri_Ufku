"""Personal data detection for the import check (isim, e-posta, kimlik no).

The schema asks the import check to warn about personal data. The scan is a
**heuristic over a sample**: it reports what looks like personal data so the
user can decide. It never blocks the import and never claims certainty.
"""

from __future__ import annotations

import re

EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")
NATIONAL_ID = re.compile(r"^[1-9][0-9]{10}$")
LONG_DIGITS = re.compile(r"^[0-9]{9,16}$")
NAME_LIKE = re.compile(r"^[A-ZÇĞİÖŞÜ][a-zçğıöşü]+(?: [A-ZÇĞİÖŞÜ][a-zçğıöşü]+){1,2}$")
NAME_COLUMN = re.compile(
    r"(isim|isimler|ad|ad_soyad|soyad|name|surname|fullname)", re.IGNORECASE
)
ID_COLUMN = re.compile(r"(tc|tckn|kimlik|ssn|identity|passport)", re.IGNORECASE)

CATEGORIES = ("isim", "e-posta", "kimlik_no")
MAX_EXAMPLES = 3


def _column_match(name: str) -> bool:
    return bool(NAME_COLUMN.search(name or ""))


def scan(names, rows, sample_limit: int = 200) -> list[dict]:
    """Scan sampled rows and report columns that look like personal data.

    ``rows`` is a list of lists of string values (as the importer produces them).
    """
    findings: list[dict] = []
    if not names or not rows:
        return findings
    for index, name in enumerate(names):
        values = [
            str(row[index])
            for row in rows[:sample_limit]
            if index < len(row) and row[index] not in (None, "", "null")
        ]
        if not values:
            continue
        emails = [value for value in values if EMAIL.match(value)]
        if emails:
            findings.append(
                {
                    "column": name,
                    "category": "e-posta",
                    "matches": len(emails),
                    "examples": emails[:MAX_EXAMPLES],
                    "basis": "değer deseni (e-posta biçimi)",
                }
            )
        identifiers = [
            value
            for value in values
            if NATIONAL_ID.match(value)
            or (ID_COLUMN.search(name or "") and LONG_DIGITS.match(value))
        ]
        if identifiers:
            findings.append(
                {
                    "column": name,
                    "category": "kimlik_no",
                    "matches": len(identifiers),
                    "examples": identifiers[:MAX_EXAMPLES],
                    "basis": "değer deseni (kimlik numarası biçimi)",
                }
            )
        if _column_match(name):
            names_like = [value for value in values if NAME_LIKE.match(value)]
            if len(names_like) >= max(1, len(values) // 2):
                findings.append(
                    {
                        "column": name,
                        "category": "isim",
                        "matches": len(names_like),
                        "examples": names_like[:MAX_EXAMPLES],
                        "basis": "sütun adı ve değer deseni",
                    }
                )
    return findings


def warning_text(findings) -> str:
    """Human readable summary of the findings."""
    if not findings:
        return ""
    parts = []
    for finding in findings:
        parts.append(
            f"{finding['column']} · {finding['category']} ({finding['matches']} eşleşme)"
        )
    return (
        "Kişisel veri uyarısı: örnekte şüpheli sütunlar bulundu — "
        + "; ".join(parts)
        + ". Bu bir tahmindir; kararı kullanıcı verir. Veri yalnız onaylı adımlarla paylaşılır."
    )
