"""Tür modülleri — Hazırla aşaması için metin dönüşümleri.

Bu modül onaylı depodan indirilir, dosya özetleri doğrulanır, çekirdek sürüm
uyumu denetlenir ve kurulduktan sonra **ağ kapalıyken** çalışır.

Kapsam (sürüm 0.1.0): metin sütununda küçük/buyük harf, tokenlara ayırma,
stop-word temizliği ve kısa token atma. Görüntü, ses, zaman serisi ve mekânsal
dönüşümler bu sürümde **yoktur**; o yollar modül kurulu olsa da kapalıdır.

Modül kodu onaylı depodan gelir ve uygulamayla aynı kullanıcı haklarıyla
çalışır (dosya, ağ, keyring).
"""

from __future__ import annotations

import re
from pathlib import Path

MODULE_ID = "type_modules"
OPERATION_ID = "module.type_modules.text_normalize"

# Türkçe ve İngilizce sık geçen, anlam taşımayan sözcükler.
STOPWORDS = (
    "acaba",
    "ama",
    "ancak",
    "artık",
    "asla",
    "az",
    "bazı",
    "belki",
    "ben",
    "bile",
    "bir",
    "birçok",
    "biz",
    "bu",
    "böyle",
    "da",
    "daha",
    "de",
    "defa",
    "diye",
    "en",
    "fakat",
    "gibi",
    "hem",
    "hep",
    "her",
    "hiç",
    "için",
    "ile",
    "ise",
    "kez",
    "ki",
    "kim",
    "mi",
    "mı",
    "mu",
    "mü",
    "nasıl",
    "ne",
    "neden",
    "nerde",
    "niçin",
    "niye",
    "o",
    "olan",
    "olarak",
    "oldu",
    "olduğu",
    "olmak",
    "olsa",
    "olsun",
    "onu",
    "pek",
    "rağmen",
    "sadece",
    "sen",
    "siz",
    "sonra",
    "şey",
    "şeyi",
    "tüm",
    "ve",
    "veya",
    "ya",
    "yani",
    "yapacak",
    "yaptığı",
    "yaptığını",
    "yok",
    "yoksa",
    "zaten",
    "the",
    "and",
    "for",
    "are",
    "but",
    "not",
    "you",
    "all",
    "can",
    "her",
    "was",
    "one",
    "our",
    "out",
    "has",
    "had",
    "his",
    "how",
    "its",
    "may",
    "new",
    "now",
    "old",
    "see",
    "two",
    "who",
    "did",
    "get",
    "him",
    "let",
    "put",
    "say",
    "she",
    "too",
    "use",
    "is",
    "am",
    "were",
    "be",
    "been",
    "being",
    "it",
    "this",
    "that",
    "these",
    "those",
    "we",
    "us",
    "by",
    "as",
    "from",
    "in",
    "on",
    "at",
    "to",
    "of",
    "no",
    "yes",
    "do",
    "does",
    "if",
    "so",
    "than",
    "then",
    "there",
    "here",
)

# Modül sınırlıdır: çok büyük tablolarda çekirdek yollar kullanılmalıdır.
MAX_ROWS = 500_000
VOCABULARY_SAMPLE = 20000


def _stopword_pattern() -> re.Pattern:
    ordered = sorted(set(STOPWORDS), key=len, reverse=True)
    return re.compile(r"\b(?:" + "|".join(re.escape(word) for word in ordered) + r")\b")


_STOPWORDS = _stopword_pattern()


def register(context):
    """Tell the host what this module adds."""
    context.add_box(
        stage="Hazırla",
        box_id="H-07",
        label="Özel veri türleri",
        status="eksik",
        note=(
            "Modül metin dönüşümlerini sağlar; görüntü, ses, zaman serisi ve "
            "mekânsal dönüşümler bu sürümde yok."
        ),
    )
    context.add_operation(
        operation_id=OPERATION_ID,
        stage="Hazırla",
        label="Metin normalizasyonu",
        parameters={
            "case": {"type": "string", "default": "lower"},
            "tokenize": {"type": "boolean", "default": True},
            "stopwords": {"type": "boolean", "default": True},
            "min_length": {"type": "integer", "default": 2},
            "token_separator": {"type": "string", "default": " "},
        },
        description=(
            "Metin sütununu küçük veya büyük harfe çevirir, ayraçları boşluğa "
            "çevirerek tokenlara ayırır, stop-word ve kısa tokenları atar."
        ),
    )


def run_operation(operation_id, request, spec, workspace, control):
    """Execute one registered operation of this module."""
    if operation_id != OPERATION_ID:
        raise ValueError("Bilinmeyen modül işlemi: " + str(operation_id))
    import polars as pl

    parameters = spec.parameters
    case = str(parameters.get("case", "lower"))
    tokenize = bool(parameters.get("tokenize", True))
    stopwords = bool(parameters.get("stopwords", True))
    min_length = int(parameters.get("min_length", 2))
    by_id = {column["id"]: column["name"] for column in request["columns"]}
    names = [by_id[column_id] for column_id in spec.column_ids]
    if int(request.get("row_count", 0)) > MAX_ROWS:
        raise ValueError(
            "Metin dönüşümü modülü en fazla "
            + str(MAX_ROWS)
            + " satırda çalışır; büyük tabloda çekirdek yolları kullanın."
        )
    schema = pl.read_parquet_schema(request["path"])
    for name in names:
        if schema.get(name) != pl.String:
            raise ValueError(
                "Metin dönüşümü yalnız metin sütunlarında çalışır: " + name
            )

    query = pl.scan_parquet(request["path"])
    expressions = []
    for name in names:
        expression = pl.col(name)
        if case == "lower":
            expression = expression.str.to_lowercase()
        elif case == "upper":
            expression = expression.str.to_uppercase()
        if tokenize:
            expression = expression.str.replace_all(r"[^\w]+", " ")
        if stopwords:
            expression = expression.str.replace_all(_STOPWORDS.pattern, " ")
        if min_length and min_length > 1:
            expression = expression.str.replace_all(
                r"\b\w{1," + str(min_length - 1) + r"}\b", " "
            )
        expression = expression.str.replace_all(r"\s+", " ").str.strip_chars()
        expressions.append(expression.alias(name))

    control.check()
    frame = query.with_columns(expressions).collect(engine="streaming")
    control.check()

    changed = 0
    for name in names:
        changed += sum(
            1
            for before, after in zip(
                query.select(name).collect(engine="streaming")[name].to_list(),
                frame[name].to_list(),
            )
            if before != after
        )

    vocabulary: list[dict] = []
    sample = frame.head(VOCABULARY_SAMPLE)
    for name in names:
        tokens = (
            sample.select(pl.col(name).str.split(" ").alias("token"))
            .explode("token")
            .filter(pl.col("token").str.len_chars() > 0)
            .group_by("token")
            .len()
            .sort("len", descending=True)
            .head(50)
        )
        vocabulary.extend(
            {"column": name, "token": row["token"], "count": row["len"]}
            for row in tokens.to_dicts()
        )

    output = str(Path(workspace) / "module-text-normalize.parquet")
    frame.write_parquet(output)
    control.disk(workspace)
    control.check()
    diagnostics = {
        "changed_cells": changed,
        "modified_rows": changed,
        "new_nulls": 0,
        "parse_errors": 0,
        "changed_columns": len(names),
        "examples": [],
        "learned_values": {},
        "warnings": [
            "Metin dönüşümü görüntü/ses/zaman serisi/mekânsal türleri kapsamaz."
        ],
        "vocabulary": vocabulary,
        "vocabulary_scope": "ilk 20000 satır örneği",
    }
    return spec, output, diagnostics, None
