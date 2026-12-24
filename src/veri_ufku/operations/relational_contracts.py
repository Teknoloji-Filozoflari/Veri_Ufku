"""Phase11 typed schema/column lineage and immutable secondary-version bindings."""

import copy
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import polars as pl

from veri_ufku.importers.native import restore
from veri_ufku.operations.cleaning_contracts import ids, require, text
from veri_ufku.operations.formula import parse
from veri_ufku.storage.project_model import ProjectError, entity_id

KINDS = {
    "computed",
    "text_split",
    "text_combine",
    "country_iso",
    "date_parts",
    "window",
    "aggregate",
    "pivot",
    "unpivot",
    "append",
    "join",
}
WINDOW_FUNCTIONS = ("lag", "diff", "rolling_mean", "rolling_median")
MULTI = {"append", "join"}
GROUPED = {"aggregate", "pivot"}
NEW_ROWS = GROUPED | MULTI | {"unpivot"}
EQUALITY = (
    "v1:null_equal;nan_reject;zero_equal;decimal_numeric;timezone_instant;text_exact"
)


def output_column(value, used_ids, used_names, dtype=None):
    if not isinstance(value, dict) or set(value) != {
        "id",
        "name",
        "original_name",
        "type",
    }:
        raise ProjectError("Yeni sütunun adı ya da türü eksik.")
    entity_id(value["id"], "col")
    text(value["name"], 200)
    text(value["original_name"], 200)
    if (
        not value["name"].strip()
        or value["name"].startswith("__vu_")
        or "\x00" in value["name"]
        or value["id"] in used_ids
        or value["name"] in used_names
        or dtype is not None
        and value["type"] != str(dtype)
    ):
        raise ProjectError(
            "Yeni sütunun adı boş ya da bu veride zaten var. Başka bir ad yaz."
        )
    used_ids.add(value["id"])
    used_names.add(value["name"])
    return copy.deepcopy(value)


def scalar(dtype):
    return dtype not in (pl.Binary, pl.Time) and not isinstance(
        dtype, (pl.List, pl.Struct, pl.Duration)
    )


def target(params):
    dt = restore(params)
    if dt not in (
        pl.String,
        pl.Boolean,
        pl.Int64,
        pl.UInt64,
        pl.Float64,
    ) and not isinstance(dt, pl.Decimal):
        raise ProjectError("Yeni sütunun türünü listeden seç.")
    return dt


def input_versions(request, kind, params):
    if kind in MULTI:
        other = request.get("secondary")
        if not other or params.get("secondary_version_id") != other["version_id"]:
            raise ProjectError("Birleştirilecek ikinci tabloyu seç.")
        return (request["version_id"], other["version_id"])
    return (request["version_id"],)


def column_types(request):
    from veri_ufku.importers.delimited import TYPES, ImportSettings, dtype
    from veri_ufku.operations.types import dtype_of

    physical = pl.read_parquet_schema(request["path"]) if request.get("path") else None
    settings = request.get("settings", {})
    return {
        c["id"]: physical[c["name"]]
        if physical is not None
        else dtype(c["type"], ImportSettings(timezone=settings.get("timezone", "")))
        if c["type"] in TYPES
        else dtype_of(c["type"])
        for c in request["columns"]
    }


def validate_parameters(request, kind, column_ids, p):
    columns = copy.deepcopy(request["columns"])
    by = {c["id"]: c for c in columns}
    available = set(by)
    ids(list(column_ids), available, True)
    # Metadata is sufficient for history validation; canonical dtype strings come from Polars schema.

    types = column_types(request)
    used_ids = set(by)
    used_names = {c["name"] for c in columns}

    def add(value, dt):
        return output_column(value, used_ids, used_names, dt)

    if kind == "computed":
        require(p, ["expression", "target", "output", "zero_policy"], ["tree"])
        tree, refs = parse(p["expression"], columns)
        if set(refs) != set(column_ids) or any(
            not scalar(types[i]) or types[i].is_temporal() for i in refs
        ):
            raise ProjectError(
                "Formülde sayı, metin ve doğru/yanlış sütunları kullanılabilir. Tarih için “Tarihten yıl, ay, gün çıkar”ı seç."
            )
        if "tree" in p and p["tree"] != tree:
            raise ProjectError("Kayıtlı formül okunamadı. Formülü yeniden yaz.")
        p["tree"] = tree
        if p["zero_policy"] not in ("reject", "null"):
            raise ProjectError("Sıfıra bölünen satırlarda ne yapılacağını seç.")
        columns.append(add(p["output"], target(p["target"])))
    elif kind == "country_iso":
        if len(column_ids) != 1 or types[column_ids[0]] != pl.String:
            raise ProjectError("Ülke adı sütunu metin olmalı. Önce türünü metne çevir.")
        require(p, ["output"])
        columns.append(add(p["output"], pl.String))
    elif kind in ("text_split", "text_combine"):
        if not column_ids or any(types[i] != pl.String for i in column_ids):
            raise ProjectError(
                "Bu işlem yalnız metin sütunlarında çalışır. Önce sütunun türünü metne çevir."
            )
        if kind == "text_split":
            require(p, ["delimiter", "outputs"], ["from_end"])
            text(p["delimiter"], 100)
            if not isinstance(p.get("from_end", False), bool):
                raise ProjectError("Baştan mı sondan mı bölüneceğini seç.")
            if (
                len(column_ids) != 1
                or not p["delimiter"]
                or not isinstance(p["outputs"], list)
                or not 2 <= len(p["outputs"]) <= 16
            ):
                raise ProjectError("Bölmek için tek metin sütunu ve bir ayraç gerekir.")
            columns.extend(add(c, pl.String) for c in p["outputs"])
        else:
            require(p, ["separator", "null_policy", "output"])
            text(p["separator"], 100)
            if p["null_policy"] not in ("propagate", "skip"):
                raise ProjectError("Boş değerlere ne yapılacağını seç.")
            columns.append(add(p["output"], pl.String))
    elif kind == "date_parts":
        require(p, ["timezone", "parts"])
        text(p["timezone"], 100)
        if len(column_ids) != 1 or not (
            types[column_ids[0]] == pl.Date
            or isinstance(types[column_ids[0]], pl.Datetime)
        ):
            raise ProjectError(
                "Bu sütun tarih olarak tanınmıyor. Önce türünü tarihe çevir."
            )
        dt = types[column_ids[0]]
        if p["timezone"] != "preserve":
            if not isinstance(dt, pl.Datetime) or not dt.time_zone:
                raise ProjectError(
                    "Bu sütunda saat dilimi yok. “Verideki gibi kalsın”ı seç ya da önce sütunun türünü saat dilimiyle birlikte tarihe çevir."
                )
            try:
                ZoneInfo(p["timezone"])
            except (ZoneInfoNotFoundError, ValueError) as error:
                raise ProjectError(
                    "Bu saat dilimi bulunamadı. Adını “Asia/Tokyo” biçiminde yaz."
                ) from error
        if not isinstance(p["parts"], list) or not 1 <= len(p["parts"]) <= 8:
            raise ProjectError("En az bir tarih parçası seç.")
        seen = set()
        for part in p["parts"]:
            if (
                not isinstance(part, dict)
                or set(part) != {"part", "output"}
                or part["part"]
                not in (
                    "year",
                    "month",
                    "day",
                    "weekday",
                    "week",
                    "quarter",
                    "hour",
                    "minute",
                )
                or part["part"] in seen
                or dt == pl.Date
                and part["part"] in ("hour", "minute")
            ):
                raise ProjectError(
                    "Aynı tarih parçası iki kez seçilmiş ya da bu sütunda yok."
                )
            seen.add(part["part"])
            columns.append(add(part["output"], pl.Int64))
    elif kind == "window":
        require(p, ["function", "periods", "order", "output"])
        if p["function"] not in WINDOW_FUNCTIONS:
            raise ProjectError(
                "Önceki satır, fark ya da hareketli ortalama hesabından birini seç."
            )
        if (
            not isinstance(p["periods"], int)
            or isinstance(p["periods"], bool)
            or not 1 <= p["periods"] <= 10000
        ):
            raise ProjectError("Satır sayısı 1 ile 10.000 arasında olmalı.")
        if p["order"] not in ("row", "column"):
            raise ProjectError("Satırların hangi sırada işleneceğini seç.")
        if len(column_ids) != (2 if p["order"] == "column" else 1):
            raise ProjectError(
                "Bir değer sütunu ve gerekiyorsa ondan farklı bir sıralama sütunu seç."
            )
        value_type = types[column_ids[0]]
        if p["function"] != "lag" and not (
            value_type.is_integer() or value_type.is_float()
        ):
            raise ProjectError(
                "Fark ve hareketli ortalama tam sayı ya da ondalık sayı sütunu ister. Metin ya da kesin ondalık sütunu önce ondalık sayıya çevir."
            )
        if p["function"] == "lag" and not scalar(value_type):
            raise ProjectError(
                "Önceki değer liste ya da ikili veri sütununda alınamaz."
            )
        if p["order"] == "column":
            order_type = types[column_ids[1]]
            if column_ids[1] == column_ids[0] or not (
                order_type.is_numeric() or order_type.is_temporal()
            ):
                raise ProjectError(
                    "Sıralama sütunu başka bir sayı ya da tarih sütunu olmalı."
                )
        result = (
            value_type
            if p["function"] == "lag"
            else pl.Float64
            if p["function"].startswith("rolling") or value_type.is_float()
            else pl.Int64
        )
        columns.append(add(p["output"], result))
    elif kind in GROUPED:
        fields = ["group_columns", "equality", "max_output_rows"]
        require(
            p,
            fields
            + (
                ["metrics"]
                if kind == "aggregate"
                else ["header_column", "value_column", "aggregation", "target"]
            ),
            [] if kind == "aggregate" else ["resolved_headers"],
        )
        groups = p["group_columns"]
        ids(groups, available, kind == "aggregate")
        if p["equality"] != EQUALITY or any(not scalar(types[i]) for i in groups):
            raise ProjectError(
                "Grup sütunu sayı, metin, tarih ya da doğru/yanlış olmalı."
            )
        columns = [copy.deepcopy(by[i]) for i in groups]
        used_ids = {c["id"] for c in columns}
        used_names = {c["name"] for c in columns}
        if kind == "aggregate":
            if not isinstance(p["metrics"], list) or not 1 <= len(p["metrics"]) <= 64:
                raise ProjectError("En az 1, en çok 64 özet seç.")
            referenced = set(groups)
            for m in p["metrics"]:
                if (
                    not isinstance(m, dict)
                    or set(m) != {"column_id", "method", "target", "output"}
                    or m["method"]
                    not in ("count", "count_valid", "sum", "mean", "min", "max")
                ):
                    raise ProjectError("Özetlerden biri eksik. Çıkarıp yeniden ekle.")
                i = m["column_id"]
                if (
                    m["method"] != "count"
                    and i not in by
                    or i is not None
                    and i not in by
                ):
                    raise ProjectError("Özetlenecek sütunu seç.")
                if i is not None:
                    referenced.add(i)
                dt = restore(m["target"])
                if m["method"] in ("count", "count_valid"):
                    if dt != pl.Int64:
                        raise ProjectError("Sayım sonucu tam sayı olmalı.")
                elif m["method"] in ("sum", "mean"):
                    if not types[i].is_numeric() or not dt.is_numeric():
                        raise ProjectError(
                            "Toplam ve ortalama yalnız sayı sütunlarında hesaplanır."
                        )
                elif not scalar(types[i]) or dt != types[i]:
                    raise ProjectError(
                        "En küçük ve en büyük değerin türü, sütunun kendi türüyle aynı olmalı."
                    )
                columns.append(add(m["output"], dt))
            if referenced != set(column_ids):
                raise ProjectError(
                    "Özetleme ayarındaki sütunlar bu veride yok. Sütunları yeniden seç."
                )
        else:
            ids([p["header_column"], p["value_column"]], available)
            if (
                p["header_column"] in groups
                or p["value_column"] in groups
                or p["header_column"] == p["value_column"]
                or types[p["header_column"]] not in (pl.String, pl.Int64, pl.UInt64)
            ):
                raise ProjectError(
                    "Çapraz tablonun başlık sütunu metin ya da tam sayı olmalı; grup ve değer sütunundan ayrı olmalı."
                )
            if p["aggregation"] not in ("reject", "count", "sum", "mean", "min", "max"):
                raise ProjectError(
                    "Aynı hücreye birden çok satır düşerse ne yapılacağını seç."
                )
            dt = restore(p["target"])
            if p["aggregation"] in ("sum", "mean") and (
                not types[p["value_column"]].is_numeric() or not dt.is_numeric()
            ):
                raise ProjectError(
                    "Toplam ve ortalama için hücrelere yazılacak sütun sayı olmalı."
                )
            if (
                p["aggregation"] == "count"
                and dt != pl.Int64
                or p["aggregation"] in ("min", "max", "reject")
                and dt != types[p["value_column"]]
            ):
                raise ProjectError(
                    "Sonucun türü bu özete uymuyor. Türü listeden yeniden seç."
                )
            if set(column_ids) != set(groups + [p["header_column"], p["value_column"]]):
                raise ProjectError(
                    "Geniş tablo ayarındaki sütunlar bu veride yok. Sütunları yeniden seç."
                )
            headers = p.get("resolved_headers", [])
            if not isinstance(headers, list) or len(headers) > 256 - len(groups):
                raise ProjectError(
                    "Başlık olacak değer sayısı çok fazla. Daha az kategorisi olan bir sütun seç."
                )
            seen = set()
            for h in headers:
                if (
                    not isinstance(h, dict)
                    or set(h) != {"value", "output"}
                    or not isinstance(h["value"], str)
                    or h["value"] in seen
                ):
                    raise ProjectError(
                        "Yeni sütun başlıkları okunamadı. Önizlemeyi yeniden al."
                    )
                seen.add(h["value"])
                columns.append(add(h["output"], dt))
    elif kind == "unpivot":
        require(
            p,
            [
                "index_columns",
                "value_columns",
                "variable_output",
                "value_output",
                "max_output_rows",
            ],
        )
        ids(p["index_columns"], available, True)
        ids(p["value_columns"], available)
        if set(p["index_columns"]) & set(p["value_columns"]) or set(column_ids) != set(
            p["index_columns"] + p["value_columns"]
        ):
            raise ProjectError(
                "Bir sütun hem olduğu gibi kalıp hem alt alta gelemez. Listelerden birinden çıkar."
            )
        dt = types[p["value_columns"][0]]
        if not scalar(dt) or any(types[i] != dt for i in p["value_columns"]):
            raise ProjectError(
                "Alt alta gelecek sütunların türü aynı olmalı. Önce türlerini eşitle."
            )
        columns = [copy.deepcopy(by[i]) for i in p["index_columns"]]
        used_ids = {c["id"] for c in columns}
        used_names = {c["name"] for c in columns}
        columns.extend(
            [add(p["variable_output"], pl.String), add(p["value_output"], dt)]
        )
    elif kind in MULTI:
        input_versions(request, kind, p)
        other = request["secondary"]
        right = {c["id"]: c for c in other["columns"]}
        right_types = column_types(other)
        if kind == "join":
            require(
                p,
                [
                    "secondary_version_id",
                    "left_keys",
                    "right_keys",
                    "how",
                    "nulls_equal",
                    "right_outputs",
                    "max_output_rows",
                    "equality",
                ],
            )
            ids(p["left_keys"], available)
            ids(p["right_keys"], set(right))
            if (
                len(p["left_keys"]) != len(p["right_keys"])
                or set(column_ids) != set(p["left_keys"])
                or p["how"] not in ("inner", "left", "right", "full")
                or type(p["nulls_equal"]) is not bool
                or p["equality"] != EQUALITY
            ):
                raise ProjectError("Eşleştirme sütunlarını ve birleştirme türünü seç.")
            for a, b in zip(p["left_keys"], p["right_keys"], strict=True):
                if types[a] != right_types[b] or not scalar(types[a]):
                    raise ProjectError(
                        "Ortak sütunların türü iki veride aynı olmalı. Önce birinin türünü değiştir."
                    )
            if not isinstance(p["right_outputs"], list) or len(
                p["right_outputs"]
            ) != len(right):
                raise ProjectError(
                    "İki veride aynı adlı sütunlar var. Son eki değiştir."
                )
            seen = set()
            for item in p["right_outputs"]:
                if (
                    not isinstance(item, dict)
                    or set(item) != {"column_id", "output"}
                    or item["column_id"] not in right
                    or item["column_id"] in seen
                ):
                    raise ProjectError(
                        "İkinci verinin sütunları okunamadı. İkinci veriyi yeniden seç."
                    )
                seen.add(item["column_id"])
                columns.append(add(item["output"], right_types[item["column_id"]]))
        else:
            require(p, ["secondary_version_id", "mapping", "max_output_rows"])
            if not isinstance(p["mapping"], list) or not 1 <= len(p["mapping"]) <= 256:
                raise ProjectError("Önce iki verinin sütunlarını eşleştir.")
            columns = []
            used_ids = set()
            used_names = set()
            left_seen = set()
            right_seen = set()
            for m in p["mapping"]:
                if (
                    not isinstance(m, dict)
                    or set(m) != {"left_column", "right_column", "output"}
                    or m["left_column"] not in available | {None}
                    or m["right_column"] not in set(right) | {None}
                    or m["left_column"] is None
                    and m["right_column"] is None
                ):
                    raise ProjectError(
                        "Alt alta eklemede her sütunun karşılığını seç ya da “boş kalsın”ı işaretle."
                    )
                a = by.get(m["left_column"])
                b = right.get(m["right_column"])
                if a and b and types[a["id"]] != right_types[b["id"]]:
                    raise ProjectError(
                        "Eşleştirdiğin sütunların türü farklı. Önce birinin türünü değiştir."
                    )
                if a:
                    left_seen.add(a["id"])
                if b:
                    right_seen.add(b["id"])
                columns.append(
                    add(m["output"], types[a["id"]] if a else right_types[b["id"]])
                )
            if (
                left_seen != available
                or right_seen != set(right)
                or set(column_ids) != available
            ):
                raise ProjectError(
                    "Eşleşmeyen sütun kaldı. Hepsini eşleştir ya da istemediğin sütunu önce tablodan çıkar."
                )
    else:
        raise ProjectError("Dönüşüm türü bilinmiyor.")
    if kind in NEW_ROWS:
        if (
            type(p["max_output_rows"]) is not int
            or not 1 <= p["max_output_rows"] <= 10000000
        ):
            raise ProjectError("Satır sınırı 1 ile 10 milyon arasında olmalı.")
    if not 1 <= len(columns) <= 256:
        raise ProjectError("Sonuç en az 1, en çok 256 sütun olabilir.")
    return columns
