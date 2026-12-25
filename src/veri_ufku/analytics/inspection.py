"""Read-only all-column inventory and explicit descriptive summaries."""

from collections import Counter

import polars as pl

from veri_ufku.analytics.contracts import ProfileSpec, ViewSpec
from veri_ufku.analytics.dataset import checked, profile
from veri_ufku.importers.delimited import Control, ImportSettings, TypeInference


def content_types(query, schema, request, control):
    """Inspect legacy text values without casting or rewriting the snapshot."""
    names = [c["name"] for c in request["columns"] if schema[c["name"]] == pl.String]
    if not names:
        return {}
    saved = request.get("import_settings", {})
    settings = ImportSettings(
        **{k: saved[k] for k in ("decimal", "thousands", "date_format") if k in saved}
    )
    candidates = {name: TypeInference(settings) for name in names}
    done = 0
    batches = query.select(names).collect_batches(
        chunk_size=4096, engine="streaming", lazy=True
    )
    for batch in batches:
        control.check()
        for name, candidate in candidates.items():
            if candidate.options:
                for value in batch[name]:
                    candidate.observe(value)
        done += batch.height
        control.progress("Sütun içerik türleri", done, request["row_count"])
    labels = {
        "int64": "Int64",
        "decimal": "Decimal(precision=38, scale=6)",
        "float64": "Float64",
        "date": "Date",
        "boolean": "Boolean",
        "text": "String",
    }
    return {name: labels[candidate.resolve()] for name, candidate in candidates.items()}


HISTOGRAM_BINS = 24


def histogram(query, name, bins=HISTOGRAM_BINS):
    """Sonlu değerlerin eşit genişlikli dağılımı (Veri nabzı); yetmezse None."""
    series = query.select(pl.col(name).cast(pl.Float64)).collect(engine="streaming")
    series = series.to_series()
    series = series.filter(series.is_finite())
    if series.len() < 2:
        return None
    low, high = series.min(), series.max()
    if low == high:
        return None
    frame = series.hist(bin_count=bins, include_category=False, include_breakpoint=True)
    return dict(
        edges=[float(low)] + [float(v) for v in frame["breakpoint"].to_list()],
        counts=[int(v) for v in frame["count"].to_list()],
    )


CORRELATION_LIMIT = 12


def correlation(query, names, control):
    """Pairwise-complete Pearson r for numeric columns; read only.

    Rows where either value is null, NaN or infinite are left out of that pair.
    A pair with fewer than three such rows, or with no spread, has no value.
    """
    shown = names[:CORRELATION_LIMIT]
    size = len(shown)
    matrix = [[None] * size for _ in range(size)]
    pairs = [[0] * size for _ in range(size)]
    for i in range(size):
        for j in range(i, size):
            control.check()
            a, b = pl.col(shown[i]).cast(pl.Float64), pl.col(shown[j]).cast(pl.Float64)
            row = (
                query.select(a.alias("a"), b.alias("b"))
                .filter(
                    pl.col("a").is_finite().fill_null(False)
                    & pl.col("b").is_finite().fill_null(False)
                )
                .select(
                    pl.len().alias("n"),
                    pl.col("a").std().alias("sa"),
                    pl.col("b").std().alias("sb"),
                    pl.corr("a", "b").alias("r"),
                )
                .collect(engine="streaming")
                .row(0, named=True)
            )
            n = int(row["n"])
            value = None
            if n >= 3 and row["sa"] and row["sb"] and row["r"] is not None:
                r = float(row["r"])
                if r == r:
                    value = max(-1.0, min(1.0, r))
            matrix[i][j] = matrix[j][i] = value
            pairs[i][j] = pairs[j][i] = n
    return dict(
        method="pearson",
        columns=shown,
        matrix=matrix,
        pairs=pairs,
        omitted=names[CORRELATION_LIMIT:],
        excludes="pairwise: null, NaN, +/-infinity; constant or suppressed columns",
    )


def inspect(request, parameters, workspace, control=None):
    control = control or Control()
    checked(request, control)
    sample = parameters.get("sample", True)
    query = pl.scan_parquet(request["path"])
    schema = query.collect_schema()
    population = request["row_count"]
    used = min(population, control.budget.sample_limit_rows) if sample else population
    if sample:
        query = query.head(control.budget.sample_limit_rows)
    expressions = [pl.len().alias("rows")]
    for index, column in enumerate(request["columns"]):
        value = pl.col(column["name"])
        expressions.append(value.null_count().alias(f"null_{index}"))
        expressions.append(value.n_unique().alias(f"distinct_{index}"))
        if schema[column["name"]].is_float():
            expressions.append(value.is_nan().sum().alias(f"nan_{index}"))
        if schema[column["name"]] == pl.String:
            # Boş metin ("" ya da yalnız boşluk) kullanıcı için eksik değerdir.
            expressions.append(
                value.str.strip_chars().eq("").sum().alias(f"blank_{index}")
            )
    counts = query.select(expressions).collect(engine="streaming").row(0, named=True)
    control.check()
    columns = []
    for index, column in enumerate(request["columns"]):
        control.check()
        dtype = schema[column["name"]]
        entry = dict(
            column,
            physical_type=str(dtype),
            content_type=str(dtype),
            non_null=used - counts[f"null_{index}"],
            null=counts[f"null_{index}"],
            nan=counts.get(f"nan_{index}", 0),
            blank=counts.get(f"blank_{index}", 0) or 0,
            distinct=counts[f"distinct_{index}"],
        )
        if parameters.get("describe") and dtype.is_numeric():
            result = profile(
                request,
                ProfileSpec(column["id"], sample, "dataset", 1, ViewSpec()),
                workspace,
                control,
            )
            entry["numeric"] = result["numeric"]
            entry["role"] = result["role"]
            entry["warnings"] = result["warnings"]
            if not result["numeric"]["suppressed"]:
                entry["histogram"] = histogram(query, column["name"])
        elif parameters.get("describe"):
            # İlk bakış kartları için en sık üç değer (yalnız sayısal olmayan sütun).
            top = (
                query.select(pl.col(column["name"]).cast(pl.String))
                .filter(
                    pl.col(column["name"]).is_not_null()
                    & (pl.col(column["name"]).str.strip_chars() != "")
                )
                .group_by(column["name"])
                .len()
                .sort(["len", column["name"]], descending=[True, False])
                .head(3)
                .collect(engine="streaming")
            )
            entry["top_values"] = [
                dict(value=str(v), count=int(n)) for v, n in top.iter_rows()
            ]
        columns.append(entry)
        control.progress("Sütun özeti", index + 1, len(request["columns"]))
    result_correlation = None
    if parameters.get("describe"):
        result_correlation = correlation(
            query,
            [
                c["name"]
                for c in columns
                if c.get("numeric") and not c["numeric"].get("suppressed")
            ],
            control,
        )
    checked(request, control)
    return dict(
        dataset_version=request["version_id"],
        scope="sample" if used < population else "full",
        used_n=used,
        population_n=population,
        columns=columns,
        types=dict(Counter(c["content_type"] for c in columns)),
        stored_types=dict(Counter(c["physical_type"] for c in columns)),
        snapshot_bytes=request["fingerprint"]["size"],
        describe=bool(parameters.get("describe")),
        correlation=result_correlation,
        ddof=1,
        quantile_method="linear",
        excludes="numeric: null, NaN, +/-infinity; identifier/category summaries suppressed",
        filters=[],
    )
