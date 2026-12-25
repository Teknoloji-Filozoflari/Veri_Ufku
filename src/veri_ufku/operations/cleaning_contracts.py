"""Explicit cleaning policies; schema and choices are serializable without code."""

import copy
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import polars as pl

from veri_ufku.importers.native import restore
from veri_ufku.storage.project_model import ProjectError, entity_id, uid

KINDS = {
    "missing_rows",
    "missing_columns",
    "fill",
    "dedup",
    "trim",
    "map_categories",
    "convert",
    "ordered_fill",
    "outlier",
    "encode_categories",
}
# Bir sütundan en çok bu kadar 0/1 sütunu ya da sıra numarası çıkar.
MAX_INDICATORS = 50
MAX_CODES = 1000
LEARNED = {"missing_rows", "missing_columns", "dedup", "ordered_fill", "outlier"}
EQUALITY = (
    "v1:null_equal;nan_equal;zero_equal;decimal_numeric;timezone_instant;text_exact"
)


def learned(kind, params):
    return (
        "dataset"
        if kind in LEARNED or kind == "fill" and params["method"] != "constant"
        else "none"
    )


def require(params, fields, optional=()):
    if not set(fields) <= set(params) or set(params) - set(fields) - set(optional):
        raise ProjectError("Temizlik ayarlarından biri eksik. Ayarları yeniden seç.")


def text(value, limit=4096):
    if not isinstance(value, str) or len(value) > limit:
        raise ProjectError("Yazdığın metin boş ya da çok uzun.")


def ids(value, available, allow_empty=False):
    if (
        not isinstance(value, list)
        or not set(value) <= available
        or len(set(value)) != len(value)
        or (not value and not allow_empty)
    ):
        raise ProjectError(
            "Temizlenecek sütunlardan biri bu veride yok. Sütunu yeniden seç."
        )


def order(params, available):
    if params["order_columns"] == []:
        raise ProjectError("Satırların neye göre sıralanacağını seç.")
    ids(params["order_columns"], available)
    if (
        type(params["descending"]) is not bool
        or params["tie_policy"] != "input_order_then_rowid"
        or params["null_order"] != "reject"
    ):
        raise ProjectError(
            "Sıralama sütununu seç; boş değeri olan sütun sıralamada kullanılamaz."
        )


def _encoded_columns(column_ids, params, output):
    """Seçilen kategori sütunlarından doğan sayı sütunlarını şemaya ekler."""
    require(params, ["method", "order", "unlisted", "source"], ["resolved"])
    listed = params["order"]
    if (
        params["method"] not in ("indicators", "codes")
        or params["unlisted"] not in ("reject", "null")
        or params["source"] not in ("keep", "drop")
        or not isinstance(listed, list)
        or len(listed) > MAX_CODES
    ):
        raise ProjectError("Kategorilerin sayıya nasıl çevrileceğini seç.")
    for value in listed:
        text(value)
    if len(set(listed)) != len(listed):
        raise ProjectError("Sıra listesinde aynı kategori iki kez var. Birini çıkar.")
    if listed and (params["method"] != "codes" or len(column_ids) != 1):
        raise ProjectError(
            "Sıra listesi tek sütunda çalışır. Tek sütun seç ya da listeyi boşalt."
        )
    chosen = [c for c in output if c["id"] in column_ids]
    if any(
        c["type"] not in ("String", "Boolean")
        and not c["type"].startswith(("Int", "UInt"))
        for c in chosen
    ):
        raise ProjectError(
            "Yalnız metin, tam sayı ve doğru/yanlış sütunları sayıya çevrilir. Başka sütun seç."
        )
    if "resolved" not in params:
        return output
    resolved = params["resolved"]
    if not isinstance(resolved, list) or not resolved:
        raise ProjectError("Çevrilecek kategori bulunamadı. Önizlemeyi yenile.")
    names = {c["name"] for c in output}
    used = {c["id"] for c in output}
    added = []
    for item in resolved:
        if (
            not isinstance(item, dict)
            or set(item) != {"column_id", "values", "id", "name"}
            or item["column_id"] not in column_ids
            or not isinstance(item["values"], list)
            or not 1 <= len(item["values"]) <= MAX_CODES
            or params["method"] == "indicators"
            and len(item["values"]) != 1
        ):
            raise ProjectError("Kategori listesi bozuk. Önizlemeyi yenile.")
        for value in item["values"]:
            text(value)
        text(item["name"], 300)
        entity_id(item["id"], "col")
        if (
            not item["name"].strip()
            or item["name"].startswith("__vu_")
            or "\x00" in item["name"]
            or item["name"] in names
            or item["id"] in used
        ):
            raise ProjectError(
                "Yeni sütun adlarından biri bu veride zaten var. Önizlemeyi yenile."
            )
        names.add(item["name"])
        used.add(item["id"])
        added.append(
            dict(
                id=item["id"],
                name=item["name"],
                original_name=item["name"],
                type="Int64",
            )
        )
    if {i["column_id"] for i in resolved} != set(column_ids):
        raise ProjectError("Kategori listesi eksik. Önizlemeyi yenile.")
    if params["source"] == "drop":
        output = [c for c in output if c["id"] not in column_ids]
    return output + added


def validate_parameters(kind, column_ids, params, columns):
    available = {c["id"] for c in columns}
    ids(list(column_ids), available)
    output = copy.deepcopy(columns)
    if kind in ("missing_rows", "missing_columns"):
        require(params, ["missing", "rule"], ["resolved_drop_ids"])
        if params["missing"] not in ("null", "null_nan", "null_nan_blank") or params[
            "rule"
        ] not in (
            "any",
            "all",
        ):
            raise ProjectError("Neyin boş sayılacağını ve kaç sütunda aranacağını seç.")
        if kind == "missing_columns":
            drop = params.get("resolved_drop_ids", [])
            ids(drop, set(column_ids), True)
            output = [c for c in output if c["id"] not in drop]
            if not output:
                raise ProjectError(
                    "Bütün sütunlar çıkarılamaz. En az bir sütun kalsın."
                )
        elif "resolved_drop_ids" in params:
            raise ProjectError("Satır çıkarırken sütun listesi verilemez.")
    elif kind == "fill":
        require(params, ["method", "missing", "value", "tie_policy"])
        if (
            params["method"] not in ("constant", "mean", "median", "mode")
            or params["missing"] not in ("null", "null_nan", "null_nan_blank")
            or params["tie_policy"] not in ("reject", "choose")
        ):
            raise ProjectError("Boşlukların nasıl doldurulacağını seç.")
        text(params["value"])
    elif kind == "trim":
        require(params, ["side"])
        if params["side"] not in ("both", "left", "right"):
            raise ProjectError("Boşlukların hangi taraftan silineceğini seç.")
    elif kind == "map_categories":
        require(params, ["mapping", "unmapped"])
        mapping = params["mapping"]
        if (
            not isinstance(mapping, list)
            or not 1 <= len(mapping) <= 1000
            or params["unmapped"] not in ("keep", "reject")
        ):
            raise ProjectError(
                "En az bir kategori eşlemesi ekle ve listede olmayanlara ne yapılacağını seç."
            )
        keys = set()
        for item in mapping:
            if not isinstance(item, dict) or set(item) != {"from", "to"}:
                raise ProjectError("Her eşlemede eski ve yeni adı yaz.")
            text(item["from"])
            text(item["to"])
            if item["from"] in keys:
                raise ProjectError("Aynı kategori için iki hedef seçilemez.")
            keys.add(item["from"])
    elif kind == "convert":
        require(params, ["target", "on_error", "date_format", "dst_policy"])
        target = restore(params["target"])
        if target not in (
            pl.String,
            pl.Int64,
            pl.UInt64,
            pl.Float64,
            pl.Boolean,
            pl.Date,
        ) and not isinstance(target, (pl.Decimal, pl.Datetime)):
            raise ProjectError("Bu türe çevrilemiyor. Listeden başka bir tür seç.")
        if isinstance(target, pl.Datetime) and target.time_unit != "us":
            raise ProjectError(
                "Bu tarih sütunu saniyenin milyarda birini taşıyor; çevirince kaybolacağı için işlem yapılmadı."
            )
        if params["on_error"] not in ("reject", "null") or params["dst_policy"] not in (
            "reject",
            "earliest",
            "latest",
        ):
            raise ProjectError("Çevrilemeyen değerlere ne yapılacağını seç.")
        text(params["date_format"], 100)
        if isinstance(target, pl.Datetime) and target.time_zone:
            try:
                ZoneInfo(target.time_zone)
            except (ZoneInfoNotFoundError, ValueError) as error:
                raise ProjectError(
                    "Bu saat dilimi bulunamadı. Adını “Europe/Istanbul” biçiminde yaz."
                ) from error
        for c in output:
            if c["id"] in column_ids:
                c["type"] = str(target)
    elif kind == "ordered_fill":
        require(
            params,
            [
                "direction",
                "missing",
                "order_columns",
                "group_columns",
                "descending",
                "tie_policy",
                "null_order",
            ],
        )
        if params["direction"] not in ("forward", "backward") or params[
            "missing"
        ] not in ("null", "null_nan", "null_nan_blank"):
            raise ProjectError(
                "Boşlukların önceki değerle mi sonraki değerle mi dolacağını seç."
            )
        order(params, available)
        if params["group_columns"] == []:
            raise ProjectError("En az bir grup sütunu ekle.")
        ids(params["group_columns"], available)
        if set(column_ids) & (
            set(params["order_columns"]) | set(params["group_columns"])
        ):
            raise ProjectError("Doldurduğun sütun sıralama ya da grup sütunu olamaz.")
    elif kind == "dedup":
        require(
            params,
            [
                "keep",
                "order_columns",
                "descending",
                "tie_policy",
                "null_order",
                "equality",
            ],
        )
        order(params, available)
        if params["keep"] not in ("first", "last") or params["equality"] != EQUALITY:
            raise ProjectError(
                "Tekrar eden satırların ilki mi sonuncusu mu kalsın, seç."
            )
    elif kind == "outlier":
        require(params, ["action", "multiplier", "flag_name", "flag_column_id"])
        if len(column_ids) != 1 or params["action"] not in ("mark", "filter"):
            raise ProjectError(
                "Bir sayı sütunu ve aykırı satırlara ne yapılacağını seç."
            )
        from decimal import Decimal, InvalidOperation

        try:
            if (
                not Decimal(params["multiplier"]).is_finite()
                or Decimal(params["multiplier"]) <= 0
            ):
                raise ValueError
        except (InvalidOperation, ValueError, TypeError) as error:
            raise ProjectError(
                "Çarpan sıfırdan büyük bir sayı olmalı. Çoğu zaman 1,5 kullanılır."
            ) from error
        if params["action"] == "mark":
            name = params["flag_name"]
            text(name, 200)
            entity_id(params["flag_column_id"], "col")
            if (
                not name.strip()
                or name.startswith("__vu_")
                or "\x00" in name
                or any(
                    c["name"] == name or c["id"] == params["flag_column_id"]
                    for c in output
                )
            ):
                raise ProjectError(
                    "İşaret sütununun adı bu veride zaten var. Başka bir ad yaz."
                )
            output.append(
                dict(
                    id=params["flag_column_id"],
                    name=name,
                    original_name=name,
                    type="Boolean",
                )
            )
    elif kind == "encode_categories":
        output = _encoded_columns(column_ids, params, output)
    else:
        raise ProjectError("Temizlik yöntemi bilinmiyor.")
    if len(output) > 256:
        raise ProjectError("Sonuç 256 sütunu aşamaz. Daha az sütun seç.")
    return output


def defaults(kind):
    common_order = dict(
        order_columns=[],
        descending=False,
        tie_policy="input_order_then_rowid",
        null_order="reject",
    )
    if kind in ("missing_rows", "missing_columns"):
        return dict(missing="null", rule="all")
    if kind == "fill":
        return dict(method="constant", missing="null", value="", tie_policy="reject")
    if kind == "trim":
        return dict(side="both")
    if kind == "map_categories":
        return dict(mapping=[], unmapped="keep")
    if kind == "convert":
        return dict(
            target={"kind": "String"},
            on_error="reject",
            date_format="",
            dst_policy="reject",
        )
    if kind == "ordered_fill":
        return dict(
            **common_order, direction="forward", missing="null", group_columns=[]
        )
    if kind == "dedup":
        return dict(**common_order, keep="first", equality=EQUALITY)
    if kind == "outlier":
        return dict(
            action="mark",
            multiplier="1.5",
            flag_name="Aykırı_adayı",
            flag_column_id="col:" + uid(),
        )
    if kind == "encode_categories":
        return dict(method="indicators", order=[], unlisted="reject", source="keep")
    raise ProjectError("Temizlik yöntemi bilinmiyor.")
