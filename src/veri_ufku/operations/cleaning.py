"""Bounded cleaning batches, exact decimal statistics and disk-backed duplicate lineage."""

import math
import re
import sqlite3
from datetime import UTC, date, datetime
from decimal import Decimal, InvalidOperation, localcontext
from pathlib import Path
from zoneinfo import ZoneInfo

import polars as pl

from veri_ufku.importers.native import restore
from veri_ufku.storage.project_model import ProjectError, encode, uid

BATCH = 4096
TOKEN = "__vu_clean_order"


def missing(value, policy):
    if value is None:
        return True
    if policy in ("null_nan", "null_nan_blank") and isinstance(value, float):
        return math.isnan(value)
    # "null_nan_blank": boş metin ("" ya da yalnız boşluk) de eksik sayılır.
    return policy == "null_nan_blank" and isinstance(value, str) and not value.strip()


def finite(value):
    return value is not None and (not isinstance(value, float) or math.isfinite(value))


def key(value):
    if value is None:
        return ["null"]
    if isinstance(value, float):
        if math.isnan(value):
            return ["nan"]
        return ["float", value.hex() if value else "0"]
    if isinstance(value, Decimal):
        with localcontext() as ctx:
            ctx.prec = 80
            return ["decimal", str(value.normalize()) if value else "0"]
    if isinstance(value, datetime):
        return [
            "datetime",
            value.astimezone(UTC).isoformat() if value.tzinfo else value.isoformat(),
        ]
    if isinstance(value, date):
        return ["date", value.isoformat()]
    if isinstance(value, (list, dict, bytes, pl.Series)):
        raise ProjectError(
            "Liste ya da ikili veri sütunu burada kullanılamaz. Başka bir sütun seç."
        )
    return [type(value).__name__, str(value)]


def batches(query, control, workspace):
    for frame in query.collect_batches(
        chunk_size=BATCH, maintain_order=True, engine="streaming"
    ):
        control.check()
        control.disk(workspace)
        yield frame


def exact_value(value, dtype, *, date_format="", dst_policy="reject"):
    """No truncation, float overflow, Decimal rounding or implicit local-time correction."""
    if value is None:
        return None
    try:
        if dtype == pl.String:
            return str(value)
        if dtype == pl.Boolean:
            if str(value).lower() not in ("true", "false", "evet", "hayır"):
                raise ValueError("boolean")
            return str(value).lower() in ("true", "evet")
        if dtype.is_numeric():
            number = (
                Decimal.from_float(value)
                if isinstance(value, float)
                else Decimal(str(value))
            )
            if not number.is_finite():
                raise ValueError("nonfinite")
            if dtype.is_integer():
                if number != number.to_integral_value():
                    raise ValueError("fractional integer")
                integer = int(number)
                return pl.Series([integer], dtype=dtype, strict=True)[0]
            if isinstance(dtype, pl.Decimal):
                with localcontext() as ctx:
                    ctx.prec = 80
                    if number != number.quantize(Decimal(1).scaleb(-dtype.scale)):
                        raise ValueError("decimal scale")
                    if abs(number) >= Decimal(10) ** (dtype.precision - dtype.scale):
                        raise ValueError("decimal precision")
                return pl.Series([number], dtype=dtype, strict=True)[0]
            result = pl.Series([float(number)], dtype=dtype, strict=True)[0]
            if not math.isfinite(result) or result == 0 and number != 0:
                raise ValueError("float range")
            if (
                number == number.to_integral_value()
                and Decimal.from_float(result) != number
            ):
                raise ValueError("float integer precision")
            # Converting exact decimal/string to binary float must also be exact.
            if not isinstance(value, float) and Decimal.from_float(result) != number:
                raise ValueError("binary float precision")
            return result
        if dtype == pl.Date or isinstance(dtype, pl.Datetime):
            if isinstance(value, float) or isinstance(value, (int, Decimal)):
                raise ValueError("numeric date needs explicit separate epoch method")
            raw = str(value)
            frac = re.search(r"\.(\d+)", raw)
            if frac and len(frac[1].rstrip("0")) > 6:
                raise ValueError("nanosecond precision")
            parsed = (
                datetime.strptime(raw, date_format)
                if date_format
                else (
                    date.fromisoformat(raw)
                    if dtype == pl.Date
                    else datetime.fromisoformat(raw)
                )
            )
            if dtype == pl.Date:
                if isinstance(parsed, datetime):
                    if parsed.time() != datetime.min.time() or parsed.tzinfo:
                        raise ValueError("date loses time/zone")
                    parsed = parsed.date()
                return parsed
            if not isinstance(parsed, datetime):
                parsed = datetime.combine(parsed, datetime.min.time())
            if dtype.time_zone:
                zone = ZoneInfo(dtype.time_zone)
                if parsed.tzinfo:
                    parsed = parsed.astimezone(zone)
                else:
                    possibilities = []
                    for fold in (0, 1):
                        candidate = parsed.replace(tzinfo=zone, fold=fold)
                        if (
                            candidate.astimezone(UTC)
                            .astimezone(zone)
                            .replace(tzinfo=None)
                            == parsed
                        ):
                            instant = candidate.astimezone(UTC)
                            if instant not in possibilities:
                                possibilities.append(instant)
                    if not possibilities:
                        raise ValueError("nonexistent DST time")
                    if len(possibilities) > 1 and dst_policy == "reject":
                        raise ValueError("ambiguous DST time")
                    parsed = (
                        max(possibilities)
                        if dst_policy == "latest"
                        else min(possibilities)
                    ).astimezone(zone)
            elif parsed.tzinfo:
                raise ValueError("timezone removal")
            return pl.Series([parsed], dtype=dtype, strict=True)[0]
        raise ValueError("unsupported target")
    except (
        ValueError,
        TypeError,
        OverflowError,
        InvalidOperation,
        pl.exceptions.PolarsError,
    ) as error:
        raise ProjectError(
            "Yazdığın değer bu sütunun türüne uymuyor. Veri değişmedi."
        ) from error


def fill_value(value, dtype, *, typed=False):
    """Value written into empty cells: the column's nearest one for a mean or median.

    A number typed for a float column is stored as every float is, so 0.1 is accepted.
    Other typed values and whole numbers keep the exact rules.
    """
    if value is None or not (dtype.is_float() or isinstance(dtype, pl.Decimal)):
        return exact_value(value, dtype)
    try:
        number = Decimal(str(value))
        if number.is_finite():
            if dtype.is_float() and number != number.to_integral_value():
                nearest = pl.Series([float(number)], dtype=dtype, strict=True)[0]
                # A number too small for the column stays as it is and is refused.
                value = nearest or number
            elif isinstance(dtype, pl.Decimal) and not typed:
                with localcontext() as ctx:
                    ctx.prec = 80
                    value = number.quantize(Decimal(1).scaleb(-dtype.scale))
            elif dtype.is_float() and not typed:
                value = float(pl.Series([float(number)], dtype=dtype)[0])
    except (InvalidOperation, OverflowError, pl.exceptions.PolarsError):
        pass  # exact_value explains the refusal.
    return exact_value(value, dtype)


def statistic(request, name, dtype, method, params, workspace, control):
    """Exact frequencies/quantile ranks on disk, with Decimal80 arithmetic."""
    path = Path(workspace) / (uid() + ".sqlite")
    db = sqlite3.connect(path)
    db.create_collation(
        "numeric", lambda a, b: (Decimal(a) > Decimal(b)) - (Decimal(a) < Decimal(b))
    )
    db.execute("CREATE TABLE v (k TEXT PRIMARY KEY, value TEXT, n INTEGER)")
    total = 0
    summation = Decimal(0)
    try:
        with localcontext() as ctx:
            ctx.prec = 80
            for frame in batches(
                pl.scan_parquet(request["path"]).select(name), control, workspace
            ):
                for value in frame[name].to_list():
                    if not finite(value):
                        continue
                    if method in ("mean", "median", "iqr"):
                        if not dtype.is_numeric():
                            raise ProjectError(
                                "Ortalama, ortanca ve aykırı değer yalnız sayı sütunlarında hesaplanır."
                            )
                        number = (
                            Decimal.from_float(value)
                            if isinstance(value, float)
                            else Decimal(value)
                        )
                        k = str(number)
                        summation += number
                    else:
                        k = encode(key(value)).decode()
                    total += 1
                    # The first typed scalar can be recovered from input by its canonical key.
                    db.execute(
                        "INSERT INTO v VALUES(?,?,1) ON CONFLICT(k) DO UPDATE SET n=n+1",
                        (k, str(value)),
                    )
                db.commit()
                control.disk(workspace)
            if not total:
                raise ProjectError(
                    "Sütunda dolu değer yok, bu yüzden ortalaması ya da en sık değeri bulunamıyor. Sabit bir değerle doldur ya da başka sütun seç."
                )
            if method == "mean":
                return summation / total, {"valid_n": total}
            if method in ("median", "iqr"):

                def quantile(q):
                    position = Decimal(total - 1) * q
                    lower = int(position)
                    upper = min(total - 1, lower + 1)
                    offset = 0
                    a = b = None
                    for number, count in db.execute(
                        "SELECT k,n FROM v ORDER BY k COLLATE numeric"
                    ):
                        control.check()
                        if offset <= lower < offset + count:
                            a = Decimal(number)
                        if offset <= upper < offset + count:
                            b = Decimal(number)
                            break
                        offset += count
                    return a + (b - a) * (position - lower)

                if method == "median":
                    return quantile(Decimal(".5")), {
                        "valid_n": total,
                        "quantile_method": "linear",
                    }
                return (quantile(Decimal(".25")), quantile(Decimal(".75"))), {
                    "valid_n": total,
                    "quantile_method": "linear",
                }
            frequency = db.execute("SELECT max(n) FROM v").fetchone()[0]
            tie_n = db.execute(
                "SELECT count(*) FROM v WHERE n=?", (frequency,)
            ).fetchone()[0]
            selected = None
            if tie_n > 1:
                if params["tie_policy"] == "reject":
                    examples = [
                        v[:80]
                        for (v,) in db.execute(
                            "SELECT value FROM v WHERE n=? ORDER BY k LIMIT 5",
                            (frequency,),
                        )
                    ]
                    raise ProjectError(
                        f"En sık değer tek değil: {tie_n} değer aynı sıklıkta. İlk adaylar: {examples}. Birini yaz ya da başka yöntem seç."
                    )
                selected = fill_value(params["value"], dtype, typed=True)
                chosen = encode(key(selected)).decode()
                match = db.execute("SELECT n FROM v WHERE k=?", (chosen,)).fetchone()
                if not match or match[0] != frequency:
                    raise ProjectError(
                        "Yazdığın değer en sık görülen değerlerden biri değil."
                    )
            else:
                chosen = db.execute(
                    "SELECT k FROM v WHERE n=?", (frequency,)
                ).fetchone()[0]
                for frame in batches(
                    pl.scan_parquet(request["path"]).select(name), control, workspace
                ):
                    for value in frame[name].to_list():
                        if finite(value) and encode(key(value)).decode() == chosen:
                            selected = value
                            break
                    if selected is not None:
                        break
            return selected, {
                "valid_n": total,
                "mode_frequency": frequency,
                "mode_tie_n": tie_n,
            }
    finally:
        db.close()
        path.unlink(missing_ok=True)


TURKISH = {c: i for i, c in enumerate("abcçdefgğhıijklmnoöpqrsştuüvwxyz")}


def alphabetical(value):
    """Türkçe alfabe sırası; harf olmayanlar kod sırasıyla başta kalır."""
    folded = value.replace("I", "ı").replace("İ", "i").lower()
    return [(1, TURKISH[c]) if c in TURKISH else (0, ord(c)) for c in folded], value


def encode_categories(request, spec, workspace, control):
    """Kategorileri 0/1 sütunlarına ya da tek sıra numarası sütununa yazar."""
    from dataclasses import replace

    from veri_ufku.operations.cleaning_contracts import MAX_CODES, MAX_INDICATORS
    from veri_ufku.operations.contracts import build

    p = spec.parameters
    columns = {c["id"]: c for c in request["columns"]}
    query = pl.scan_parquet(request["path"])
    known = {
        (i["column_id"], tuple(i["values"])): i["id"] for i in p.get("resolved", [])
    }
    used = {c["name"] for c in request["columns"]}
    limit = MAX_INDICATORS if p["method"] == "indicators" else MAX_CODES
    resolved, learned, warnings, empty, unlisted = [], {}, [], 0, 0

    def fresh(name):
        name = " ".join(name.replace("\x00", " ").split())[:200]
        candidate, number = name, 2
        while candidate in used:
            candidate, number = f"{name}_{number}", number + 1
        used.add(candidate)
        return candidate

    for ident in spec.column_ids:
        control.check()
        name = columns[ident]["name"]
        cell = pl.col(name).cast(pl.String)
        counts = (
            query.select(cell.alias("v"))
            .group_by("v")
            .len()
            .head(limit + 2)
            .collect(engine="streaming")
        )
        found = [v for v in counts["v"].to_list() if v is not None]
        if len(found) > limit:
            raise ProjectError(
                f"“{name}” sütununda {limit} kategoriden fazlası var. Önce az görülenleri “Kategorileri birleştir” ile topla ya da başka sütun seç."
            )
        if not found:
            raise ProjectError(
                f"“{name}” sütununda dolu hücre yok, bu yüzden çevrilecek kategori de yok. Başka sütun seç."
            )
        if columns[ident]["type"].startswith(("Int", "UInt")):
            values = sorted(found, key=int)
        else:
            values = sorted(found, key=alphabetical)
        if p["order"]:
            outside = [v for v in values if v not in p["order"]]
            if outside and p["unlisted"] == "reject":
                raise ProjectError(
                    f"Sıra listende olmayan {len(outside)} kategori var, ilki “{outside[0][:80]}”. Listeye ekle ya da “O hücreyi boş bırak”ı seç."
                )
            if len(outside) == len(values):
                raise ProjectError(
                    "Listendeki adların hiçbiri bu sütunda yok. Adları verideki gibi yaz."
                )
            values = list(p["order"])
            unlisted += int(counts.filter(pl.col("v").is_in(outside))["len"].sum() or 0)
        elif p["method"] == "codes":
            warnings.append(
                f"“{name}” kategorileri "
                + (
                    "küçükten büyüğe"
                    if columns[ident]["type"] != "String"
                    else "alfabe sırasıyla"
                )
                + " numaralandı. Bu sıranın bir anlamı yoksa 0/1 sütunlarını seç."
            )
        empty += int(counts.filter(pl.col("v").is_null())["len"].sum() or 0)
        learned[name] = {"value": ", ".join(values)[:200], "valid_n": len(values)}
        groups = [[v] for v in values] if p["method"] == "indicators" else [values]
        for group in groups:
            label = (
                f"{name}_{group[0].strip()[:60] or 'boş metin'}"
                if p["method"] == "indicators"
                else f"{name}_sıra"
            )
            resolved.append(
                dict(
                    column_id=ident,
                    values=group,
                    id=known.get((ident, tuple(group)), "col:" + uid()),
                    name=fresh(label),
                )
            )
    parameters = dict(p, resolved=resolved)
    rebuilt = build(request, spec.kind, spec.column_ids, parameters)
    spec = replace(spec, parameters=parameters, output_schema=rebuilt.output_schema)
    additions = []
    for item in resolved:
        cell = pl.col(columns[item["column_id"]]["name"]).cast(pl.String)
        additions.append(
            (
                (cell == item["values"][0]).cast(pl.Int64)
                if p["method"] == "indicators"
                else cell.replace_strict(
                    {v: i for i, v in enumerate(item["values"])},
                    default=None,
                    return_dtype=pl.Int64,
                )
            ).alias(item["name"])
        )
    query = query.with_columns(additions)
    if p["source"] == "drop":
        query = query.drop([columns[c]["name"] for c in spec.column_ids])
    if empty:
        warnings.append(
            f"{empty} boş hücrenin karşılığı yeni sütunlarda da boş kaldı. Model kurmadan önce boşluklara karar ver."
        )
    output = Path(workspace) / (uid() + ".parquet")
    query.sink_parquet(output, maintain_order=True, engine="streaming")
    control.disk(workspace)
    return (
        spec,
        output,
        dict(
            changed_cells=0,
            modified_rows=0,
            new_nulls=unlisted,
            parse_errors=0,
            null_before=empty,
            nan_before=0,
            outlier_candidates=0,
            unfilled=0,
            examples=[],
            learned_values=learned,
            warnings=warnings,
            changed_columns=len(resolved)
            + (len(spec.column_ids) if p["source"] == "drop" else 0),
        ),
        None,
    )


def execute(request, spec, workspace, control):
    if spec.kind == "encode_categories":
        return encode_categories(request, spec, workspace, control)
    p = spec.parameters
    schema = pl.read_parquet_schema(request["path"])
    by_id = {c["id"]: c["name"] for c in request["columns"]}
    names = [by_id[c] for c in spec.column_ids]
    query = pl.scan_parquet(request["path"])
    diagnostics = {
        "changed_cells": 0,
        "modified_rows": 0,
        "new_nulls": 0,
        "parse_errors": 0,
        "null_before": 0,
        "nan_before": 0,
        "outlier_candidates": 0,
        "unfilled": 0,
        "examples": [],
        "learned_values": {},
        "warnings": [],
    }
    changed_names = set()
    mapping = {i["from"]: i["to"] for i in p.get("mapping", [])}
    k = spec.kind
    if k == "fill" and any(schema[n] == pl.Null for n in names):
        raise ProjectError(
            "Bu sütun tamamen boş ve türü belli değil. Önce türünü değiştir, sonra doldur."
        )
    if k in ("trim", "map_categories") and any(schema[n] != pl.String for n in names):
        raise ProjectError(
            "Boşluk temizleme ve kategori birleştirme yalnız metin sütunlarında çalışır."
        )
    if k in ("fill", "dedup", "ordered_fill") and any(
        isinstance(schema[n], (pl.List, pl.Struct)) or schema[n] == pl.Binary
        for n in names
    ):
        raise ProjectError("Bu temizlik liste ya da ikili veri sütununda çalışmaz.")
    if k in ("fill", "ordered_fill") and any(
        schema[n] == pl.Time
        or isinstance(schema[n], (pl.Datetime, pl.Duration))
        and schema[n].time_unit == "ns"
        for n in names
    ):
        raise ProjectError(
            "Bu tarih sütunu saniyenin milyarda birini taşıyor ve kayıpsız doldurulamıyor. Önce türünü tarih-saat olarak değiştir."
        )
    values = {}
    relation = None
    db = None
    parts = []
    lineage_parts = []
    if k == "missing_columns":
        counters = {n: 0 for n in names}
        for frame in batches(query.select(names), control, workspace):
            for n in names:
                for v in frame[n].to_list():
                    counters[n] += missing(v, p["missing"])
                    diagnostics["null_before"] += v is None
                    diagnostics["nan_before"] += isinstance(v, float) and math.isnan(v)
        drops = [
            c
            for c in spec.column_ids
            if (
                counters[by_id[c]] > 0
                if p["rule"] == "any"
                else request["row_count"] > 0
                and counters[by_id[c]] == request["row_count"]
            )
        ]
        if len(drops) == len(request["columns"]):
            raise ProjectError("Bütün sütunlar çıkarılamaz. En az bir sütun kalsın.")
        from veri_ufku.operations.contracts import build

        parameters = dict(p, resolved_drop_ids=drops)
        rebuilt = build(request, k, spec.column_ids, parameters)
        from dataclasses import replace

        spec = replace(spec, parameters=parameters, output_schema=rebuilt.output_schema)
        query = query.drop([by_id[c] for c in drops])
        diagnostics["removed_columns"] = len(drops)
    elif k == "fill":
        for n in names:
            if p["method"] == "constant":
                value = fill_value(p["value"], schema[n], typed=True)
                detail = {}
            else:
                value, detail = statistic(
                    request, n, schema[n], p["method"], p, workspace, control
                )
                if p["method"] in ("mean", "median"):
                    if schema[n].is_integer() and value != value.to_integral_value():
                        label = "Ortalama" if p["method"] == "mean" else "Ortanca"
                        raise ProjectError(
                            f"{label} kesirli çıktı ama “{n}” sütunu tam sayı tutuyor. Önce sütunun türünü ondalık sayıya çevir ya da başka yöntem seç. Veri değişmedi."
                        )
                    value = fill_value(value, schema[n])
            values[n] = value
            diagnostics["learned_values"][n] = dict(value=str(value), **detail)
        if p["method"] != "constant":
            diagnostics["warnings"].append(
                "Doldurulan değer verinin tamamından hesaplandı. Bu veriyle model kuracaksan boşlukları burada değil Model sayfasında doldur; yoksa test sonucu olduğundan iyi görünebilir."
            )
    elif k == "outlier":
        (q1, q3), detail = statistic(
            request, names[0], schema[names[0]], "iqr", p, workspace, control
        )
        with localcontext() as ctx:
            ctx.prec = 80
            span = q3 - q1
            low = q1 - Decimal(p["multiplier"]) * span
            high = q3 + Decimal(p["multiplier"]) * span
        values.update(low=low, high=high, span=span)
        diagnostics["learned_values"]["IQR"] = dict(
            q1=str(q1), q3=str(q3), lower=str(low), upper=str(high), **detail
        )
        diagnostics["warnings"].append(
            "İşaretlenen satırlar yalnız sıra dışıdır, hatalı oldukları anlamına gelmez. Çıkarmadan önce gözden geçir."
        )
    if k in ("ordered_fill", "dedup"):
        sort = [by_id[c] for c in p.get("group_columns", [])] + [
            by_id[c] for c in p["order_columns"]
        ]
        if k == "ordered_fill" and any(
            not (schema[by_id[c]].is_numeric() or schema[by_id[c]].is_temporal())
            for c in p["order_columns"]
        ):
            raise ProjectError(
                "Sıralama sütunu sayı ya da tarih olmalı. Metin olarak duran tarihi önce tarihe çevir."
            )
        if (
            query.select(
                pl.any_horizontal(
                    [
                        pl.col(n).is_null()
                        | (
                            pl.col(n).is_nan() | pl.col(n).is_infinite()
                            if schema[n].is_float()
                            else pl.lit(False)
                        )
                        for n in sort
                    ]
                ).any()
            )
            .collect(engine="streaming")
            .item()
        ):
            raise ProjectError(
                "Sıralama ya da grup sütununda boş veya sonsuz değer var. Önce onları düzelt ya da başka sütun seç."
            )
        query = query.with_row_index(TOKEN)
        reverse = k == "ordered_fill" and p["direction"] == "backward"
        group_count = len(p.get("group_columns", []))
        query = query.sort(
            sort + [TOKEN, "__vu_row_id"],
            descending=[False] * group_count
            + [p["descending"] != reverse] * (len(sort) - group_count)
            + [reverse, reverse],
            nulls_last=True,
        )
        if k == "ordered_fill":
            diagnostics["warnings"].append(
                "Bu doldurma daha sonraki kayıtlara bakabilir. Veriyi geleceği tahmin etmek için kullanacaksan sonuç olduğundan iyi görünebilir."
            )
        else:
            db = sqlite3.connect(Path(workspace) / "dedup.sqlite")
            db.execute("CREATE TABLE chosen (k TEXT PRIMARY KEY, rid TEXT, grp TEXT)")
            for frame in batches(query, control, workspace):
                temporal_keys = {
                    n: frame[n].cast(pl.Int64).to_list()
                    for n in names
                    if schema[n].is_temporal()
                }
                for index, row in enumerate(frame.iter_rows(named=True)):
                    control.check()
                    group = encode(
                        [
                            key(
                                temporal_keys[n][index]
                                if n in temporal_keys
                                else row[n]
                            )
                            for n in names
                        ]
                    ).decode()
                    if p["keep"] == "first":
                        db.execute(
                            "INSERT OR IGNORE INTO chosen VALUES(?,?,?)",
                            (group, row["__vu_row_id"], "dup:" + uid()),
                        )
                    else:
                        db.execute(
                            "INSERT INTO chosen VALUES(?,?,?) ON CONFLICT(k) DO UPDATE SET rid=excluded.rid",
                            (group, row["__vu_row_id"], "dup:" + uid()),
                        )
                db.commit()
            relation = Path(workspace) / (uid() + "-lineage.parquet")
    last_group = None
    last_values = {}
    used = 0
    try:
        for frame in batches(query, control, workspace):
            if k == "missing_columns":
                changed_frame = frame
            else:
                temporal_keys = (
                    {
                        n: frame[n].cast(pl.Int64).to_list()
                        for n in (
                            names
                            if k == "dedup"
                            else [by_id[c] for c in p.get("group_columns", [])]
                        )
                        if schema[n].is_temporal()
                    }
                    if k in ("dedup", "ordered_fill")
                    else {}
                )
                transformed = {n: [] for n in names}
                kept = []
                flags = []
                relations = []
                # Polars string conversion preserves sub-microsecond digits for checked date conversion.
                converted_input = {
                    n: (
                        frame[n].dt.strftime(
                            "%Y-%m-%dT%H:%M:%S%.9f"
                            + ("%:z" if schema[n].time_zone else "")
                        )
                        if isinstance(schema[n], pl.Datetime)
                        else frame[n].cast(pl.String)
                    ).to_list()
                    for n in names
                    if k == "convert"
                    and (schema[n].is_temporal() or p["target"]["kind"] == "String")
                }
                for index, row in enumerate(frame.iter_rows(named=True)):
                    control.check()
                    used += 1
                    if k == "ordered_fill":
                        group = encode(
                            [
                                key(
                                    temporal_keys[by_id[c]][index]
                                    if by_id[c] in temporal_keys
                                    else row[by_id[c]]
                                )
                                for c in p["group_columns"]
                            ]
                        )
                        if group != last_group:
                            last_group = group
                            last_values = {}
                    retain = True
                    changed = False
                    absent = []
                    for n in names:
                        value = row[n]
                        diagnostics["null_before"] += value is None
                        diagnostics["nan_before"] += isinstance(
                            value, float
                        ) and math.isnan(value)
                        absent.append(missing(value, p.get("missing", "null")))
                        new = value
                        if k == "fill" and absent[-1]:
                            new = values[n]
                        elif k == "trim" and value is not None:
                            new = {
                                "both": str.strip,
                                "left": str.lstrip,
                                "right": str.rstrip,
                            }[p["side"]](value)
                        elif k == "map_categories" and value is not None:
                            if value not in mapping and p["unmapped"] == "reject":
                                raise ProjectError(
                                    "Listende olmayan bir kategori var. Veri değişmedi. Onu da ekle ya da “olduğu gibi kalsın”ı seç."
                                )
                            new = mapping.get(value, value)
                        elif k == "convert" and value is not None:
                            try:
                                new = exact_value(
                                    converted_input[n][index]
                                    if n in converted_input
                                    else value,
                                    restore(p["target"]),
                                    date_format=p["date_format"],
                                    dst_policy=p["dst_policy"],
                                )
                            except ProjectError:
                                diagnostics["parse_errors"] += 1
                                if len(diagnostics["examples"]) < 5:
                                    diagnostics["examples"].append(
                                        dict(
                                            row_id=row["__vu_row_id"],
                                            column_id=next(
                                                c
                                                for c in spec.column_ids
                                                if by_id[c] == n
                                            ),
                                            reason="Tür/hassasiyet/tarih/DST reddi",
                                        )
                                    )
                                if p["on_error"] == "reject":
                                    raise ProjectError(
                                        f"Dönüştürülemeyen satırlar: {row['__vu_row_id']}, sütun {n}. Veri değişmedi. Bu değerlerin boş kalmasını istiyorsan “Boş bırak”ı seç."
                                    )
                                new = None
                                diagnostics["new_nulls"] += 1
                        elif k == "ordered_fill":
                            if absent[-1]:
                                new = last_values.get(n, value)
                                if missing(new, p["missing"]):
                                    diagnostics["unfilled"] += 1
                            else:
                                last_values[n] = value
                        if k == "outlier":
                            candidate = False
                            if finite(value):
                                number = (
                                    Decimal.from_float(value)
                                    if isinstance(value, float)
                                    else Decimal(value)
                                )
                                candidate = (
                                    number < values["low"] or number > values["high"]
                                )
                            diagnostics["outlier_candidates"] += candidate
                            flags.append(candidate)
                            if p["action"] == "filter":
                                retain = not candidate
                        if k == "missing_rows":
                            retain = not (
                                any(absent) if p["rule"] == "any" else all(absent)
                            )
                        same = (
                            (new == value)
                            or isinstance(new, float)
                            and isinstance(value, float)
                            and math.isnan(new)
                            and math.isnan(value)
                        )
                        if not same:
                            changed_names.add(n)
                            diagnostics["changed_cells"] += 1
                            changed = True
                        transformed[n].append(new)
                    diagnostics["modified_rows"] += changed
                    if k == "dedup":
                        group = encode(
                            [
                                key(
                                    temporal_keys[n][index]
                                    if n in temporal_keys
                                    else row[n]
                                )
                                for n in names
                            ]
                        ).decode()
                        chosen, group_id = db.execute(
                            "SELECT rid,grp FROM chosen WHERE k=?", (group,)
                        ).fetchone()
                        retain = row["__vu_row_id"] == chosen
                        relations.append(
                            dict(
                                group_id=group_id,
                                row_id=row["__vu_row_id"],
                                source_record_id=row["__vu_source_record_id"],
                                survivor_row_id=chosen,
                                retained=retain,
                            )
                        )
                    kept.append(retain)
                changed_frame = frame
                if k in ("fill", "trim", "map_categories", "convert", "ordered_fill"):
                    changed_frame = frame.with_columns(
                        [
                            pl.Series(
                                n,
                                transformed[n],
                                dtype=restore(p["target"])
                                if k == "convert"
                                else schema[n],
                                strict=True,
                            )
                            for n in names
                        ]
                    )
                if k == "outlier" and p["action"] == "mark":
                    changed_frame = changed_frame.with_columns(
                        pl.Series(p["flag_name"], flags, dtype=pl.Boolean)
                    )
                changed_frame = changed_frame.filter(pl.Series(kept, dtype=pl.Boolean))
                if relations:
                    part = Path(workspace) / (uid() + "-relation.parquet")
                    pl.DataFrame(relations).write_parquet(part)
                    lineage_parts.append(part)
            part = Path(workspace) / (uid() + "-part.parquet")
            changed_frame.write_parquet(part)
            parts.append(part)
            control.disk(workspace)
            control.progress("Temizlik: tam veri", used, request["row_count"])
        if not parts:
            output_schema = {
                c["name"]: restore(p["target"])
                if k == "convert" and c["id"] in spec.column_ids
                else schema.get(c["name"], pl.Boolean)
                for c in spec.output_schema
            }
            output_schema.update(
                {n: t for n, t in schema.items() if n.startswith("__vu_")}
            )
            part = Path(workspace) / (uid() + "-part.parquet")
            pl.DataFrame(schema=output_schema).write_parquet(part)
            parts.append(part)
        output = Path(workspace) / (uid() + ".parquet")
        final = pl.scan_parquet(parts)
        if k in ("ordered_fill", "dedup"):
            final = final.sort(TOKEN).drop(TOKEN)
        final.sink_parquet(output, maintain_order=True, engine="streaming")
        if relation:
            if lineage_parts:
                pl.scan_parquet(lineage_parts).sink_parquet(
                    relation, maintain_order=True, engine="streaming"
                )
            else:
                pl.DataFrame(
                    schema={
                        "group_id": pl.String,
                        "row_id": pl.String,
                        "source_record_id": pl.String,
                        "survivor_row_id": pl.String,
                        "retained": pl.Boolean,
                    }
                ).write_parquet(relation)
        control.disk(workspace)
        if k == "convert":
            changed_names.update(n for n in names if schema[n] != restore(p["target"]))
        diagnostics["changed_columns"] = (
            len(request["columns"]) - len(spec.output_schema)
            if k == "missing_columns"
            else 1
            if k == "outlier" and p["action"] == "mark"
            else len(changed_names)
        )
        return spec, output, diagnostics, relation
    finally:
        if db:
            db.close()
            (Path(workspace) / "dedup.sqlite").unlink(missing_ok=True)
        for part in parts + lineage_parts:
            part.unlink(missing_ok=True)
