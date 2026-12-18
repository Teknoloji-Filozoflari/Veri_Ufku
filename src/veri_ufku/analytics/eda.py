"""Tek tıkla otomatik keşif raporu: sütun özeti, hedefle ilişki, iki küme karşılaştırması.

Salt okunur çalışır; kaynak dosya ve proje değişmez. İlişki ölçüleri yön ve neden
göstermez. Küme karşılaştırması rastgele bir eğitim/test bölmesi ya da iki değerli bir
sütunla yapılır; uygulamanın model bölmesiyle aynı satırlar olduğu iddia edilmez.
"""

import html
import math
import random
from collections import Counter

import numpy as np
import polars as pl

from veri_ufku.analytics.dataset import checked, suggest_role
from veri_ufku.importers.delimited import Control
from veri_ufku.storage.project_model import ProjectError

COLUMN_LIMIT = 40
TOP_VALUES = 6
HISTOGRAM_BINS = 12
SPLIT_SHARE = 0.2
SKIPPED_ROLES = {"identifier", "text", "ignored"}
COMPARE_KINDS = ("none", "split", "column")


def strength_label(value):
    if value is None:
        return "hesaplanamadı"
    value = abs(value)
    if value >= 0.5:
        return "güçlü"
    if value >= 0.3:
        return "orta"
    if value >= 0.1:
        return "zayıf"
    return "çok zayıf"


def _missing(series):
    mask = series.is_null()
    if series.dtype.is_float():
        mask |= series.is_nan()
    if series.dtype == pl.String:
        mask |= series.str.strip_chars().eq("")
    return mask.fill_null(True)


def _kind(name, dtype, values, role):
    if role in SKIPPED_ROLES:
        return "skip", role
    if role == "time" or dtype.is_temporal():
        return "time", "time"
    if role in ("category", "ordinal"):
        return "category", role
    if role == "measurement" and dtype.is_numeric():
        return "numeric", role
    proposed, _ = suggest_role(name, dtype, values)
    if proposed in SKIPPED_ROLES:
        return "skip", proposed
    if proposed == "category" or dtype == pl.Boolean or dtype == pl.String:
        return "category", "category"
    if proposed == "time":
        return "time", "time"
    if dtype.is_numeric():
        return "numeric", "measurement"
    return "skip", "text"


def _floats(series):
    values = series.cast(pl.Float64, strict=False).to_numpy()
    return values


def _labels(series):
    """Kategori değerleri metin olarak; eksik None."""
    missing = _missing(series).to_list()
    text = series.cast(pl.String, strict=False).to_list()
    return [None if m or t is None else t for m, t in zip(missing, text, strict=True)]


def _numeric_summary(values):
    finite = values[np.isfinite(values)]
    if finite.size == 0:
        return None
    out = dict(
        n=int(finite.size),
        mean=float(finite.mean()),
        std=float(finite.std(ddof=1)) if finite.size > 1 else None,
        min=float(finite.min()),
        median=float(np.median(finite)),
        max=float(finite.max()),
    )
    if finite.size > 2 and out["std"]:
        centered = (finite - out["mean"]) / out["std"]
        out["skew"] = float(np.mean(centered**3))
    else:
        out["skew"] = None
    if finite.size > 1 and out["min"] < out["max"]:
        counts, edges = np.histogram(finite, bins=HISTOGRAM_BINS)
        out["histogram"] = dict(
            edges=[float(e) for e in edges], counts=[int(c) for c in counts]
        )
    else:
        out["histogram"] = None
    return out


def _category_summary(labels):
    present = [v for v in labels if v is not None]
    counts = Counter(present)
    ordered = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    total = len(present)
    top = [
        dict(value=v, count=n, share=n / total if total else 0.0)
        for v, n in ordered[:TOP_VALUES]
    ]
    return dict(
        n=total,
        distinct=len(counts),
        top=top,
        other=max(0, total - sum(t["count"] for t in top)),
    )


def _pearson(x, y):
    keep = np.isfinite(x) & np.isfinite(y)
    if keep.sum() < 3:
        return None
    a, b = x[keep], y[keep]
    if a.std() == 0 or b.std() == 0:
        return None
    return float(max(-1.0, min(1.0, np.corrcoef(a, b)[0, 1])))


def _eta(values, groups):
    """Correlation ratio: sayısal değerin gruplarca açıklanan payının karekökü."""
    pairs = [
        (v, g)
        for v, g in zip(values, groups, strict=True)
        if g is not None and math.isfinite(v)
    ]
    if len(pairs) < 3:
        return None
    data = np.array([v for v, _ in pairs])
    total = ((data - data.mean()) ** 2).sum()
    if total == 0:
        return None
    by = {}
    for v, g in pairs:
        by.setdefault(g, []).append(v)
    if len(by) < 2:
        return None
    between = sum(len(v) * (np.mean(v) - data.mean()) ** 2 for v in by.values())
    return float(math.sqrt(min(1.0, between / total)))


def _cramers_v(a, b):
    pairs = [
        (x, y) for x, y in zip(a, b, strict=True) if x is not None and y is not None
    ]
    if len(pairs) < 3:
        return None
    rows = sorted({x for x, _ in pairs})
    cols = sorted({y for _, y in pairs})
    if len(rows) < 2 or len(cols) < 2:
        return None
    ri = {v: i for i, v in enumerate(rows)}
    ci = {v: i for i, v in enumerate(cols)}
    table = np.zeros((len(rows), len(cols)))
    for x, y in pairs:
        table[ri[x], ci[y]] += 1
    n = table.sum()
    expected = table.sum(1, keepdims=True) @ table.sum(0, keepdims=True) / n
    chi2 = float(((table - expected) ** 2 / expected).sum())
    k = min(len(rows), len(cols)) - 1
    return float(math.sqrt(min(1.0, chi2 / (n * k))))


def _ks(a, b):
    a, b = np.sort(a[np.isfinite(a)]), np.sort(b[np.isfinite(b)])
    if a.size == 0 or b.size == 0:
        return None
    grid = np.concatenate([a, b])
    fa = np.searchsorted(a, grid, side="right") / a.size
    fb = np.searchsorted(b, grid, side="right") / b.size
    return float(np.max(np.abs(fa - fb)))


def _target_relation(entry, feature, target):
    """Bir sütunun hedefle ilişkisi; ölçü ve düz Türkçe gücü."""
    if target["kind"] == "numeric":
        if entry["kind"] == "numeric":
            value, measure = _pearson(feature["values"], target["values"]), "pearson"
        else:
            value, measure = _eta(target["values"], feature["labels"]), "eta"
        detail = []
        if entry["kind"] == "category":
            means = {}
            for v, g in zip(target["values"], feature["labels"], strict=True):
                if g is not None and math.isfinite(v):
                    means.setdefault(g, []).append(v)
            for item in entry["summary"]["top"]:
                group = means.get(item["value"], [])
                detail.append(
                    dict(
                        value=item["value"],
                        n=len(group),
                        target=float(np.mean(group)) if group else None,
                    )
                )
    else:
        focus = target["focus"]
        if entry["kind"] == "numeric":
            value, measure = _eta(feature["values"], target["labels"]), "eta"
            detail = []
            for label in target["classes"]:
                group = [
                    v
                    for v, g in zip(feature["values"], target["labels"], strict=True)
                    if g == label and math.isfinite(v)
                ]
                detail.append(
                    dict(
                        value=label,
                        n=len(group),
                        target=float(np.mean(group)) if group else None,
                    )
                )
        else:
            value, measure = (
                _cramers_v(feature["labels"], target["labels"]),
                "cramers_v",
            )
            detail = []
            for item in entry["summary"]["top"]:
                group = [
                    t
                    for g, t in zip(feature["labels"], target["labels"], strict=True)
                    if g == item["value"] and t is not None
                ]
                detail.append(
                    dict(
                        value=item["value"],
                        n=len(group),
                        target=(sum(1 for t in group if t == focus) / len(group))
                        if group
                        else None,
                    )
                )
    return dict(
        measure=measure,
        value=value,
        strength=abs(value) if value is not None else None,
        label=strength_label(value),
        detail=detail,
    )


def _groups(frame, compare, used, names):
    kind = compare.get("kind", "none")
    if kind == "split":
        seed = compare.get("seed", 42)
        if type(seed) is not int or not 0 <= seed <= 2**31:
            raise ProjectError("Bölme rastgelelik numarası geçersiz.")
        rng = random.Random(seed)
        test = set(rng.sample(range(used), max(1, round(used * SPLIT_SHARE))))
        mask = np.array([i in test for i in range(used)])
        return ("Eğitim", "Test"), ~mask, mask
    if kind == "column":
        ident = compare.get("column", "")
        if ident not in names:
            raise ProjectError("Karşılaştırma sütununu seçin.")
        labels = _labels(frame[names[ident]])
        values = sorted({v for v in labels if v is not None})
        if len(values) != 2:
            raise ProjectError(
                "Karşılaştırma sütununda tam iki farklı değer olmalı; bu sütunda "
                f"{len(values)} değer var."
            )
        a = np.array([v == values[0] for v in labels])
        b = np.array([v == values[1] for v in labels])
        return (values[0], values[1]), a, b
    return None


def _compare(entry, feature, masks):
    _, a, b = masks
    if entry["kind"] == "numeric":
        x, y = feature["values"][a], feature["values"][b]
        fx, fy = x[np.isfinite(x)], y[np.isfinite(y)]
        if fx.size < 2 or fy.size < 2:
            return dict(measure="smd", value=None, flagged=False)
        pooled = math.sqrt((fx.var(ddof=1) + fy.var(ddof=1)) / 2)
        smd = (fx.mean() - fy.mean()) / pooled if pooled else 0.0
        return dict(
            measure="smd",
            value=float(smd),
            ks=_ks(x, y),
            a_mean=float(fx.mean()),
            b_mean=float(fy.mean()),
            flagged=abs(smd) >= 0.2,
        )
    labels = feature["labels"]
    la = [v for v, m in zip(labels, a, strict=True) if m and v is not None]
    lb = [v for v, m in zip(labels, b, strict=True) if m and v is not None]
    if not la or not lb:
        return dict(measure="tvd", value=None, flagged=False)
    ca, cb = Counter(la), Counter(lb)
    keys = set(ca) | set(cb)
    tvd = 0.5 * sum(abs(ca[k] / len(la) - cb[k] / len(lb)) for k in keys)
    return dict(measure="tvd", value=float(tvd), flagged=tvd >= 0.1)


def explore(request, parameters, workspace, control=None):
    control = control or Control()
    checked(request, control)
    target_id = parameters.get("target", "") or ""
    compare = parameters.get("compare") or {"kind": "none"}
    if (
        not isinstance(compare, dict)
        or compare.get("kind", "none") not in COMPARE_KINDS
    ):
        raise ProjectError("Karşılaştırma türü geçersiz.")
    names = {c["id"]: c["name"] for c in request["columns"]}
    if target_id and target_id not in names:
        raise ProjectError("Hedef sütun bu veri sürümünde yok.")
    query = pl.scan_parquet(request["path"])
    schema = query.collect_schema()
    population = request["row_count"]
    used = min(population, control.budget.sample_limit_rows)
    frame = query.head(used).collect(engine="streaming")
    used = frame.height
    control.check()
    semantics = request.get("semantic_metadata", {})
    columns, prepared = [], {}
    for index, column in enumerate(request["columns"][:COLUMN_LIMIT]):
        control.check()
        name = column["name"]
        series = frame[name]
        dtype = schema[name]
        role = semantics.get(column["id"], {}).get("role", "")
        kind, resolved = _kind(name, dtype, series.head(200).to_list(), role)
        if column["id"] == target_id and kind == "skip":
            kind = "category" if not dtype.is_numeric() else "numeric"
        missing = int(_missing(series).sum())
        entry = dict(
            id=column["id"],
            name=name,
            kind=kind,
            role=resolved,
            missing=missing,
            missing_share=missing / used if used else 0.0,
            distinct=int(series.n_unique()),
        )
        feature = {}
        if kind == "numeric":
            feature["values"] = _floats(series)
            entry["summary"] = _numeric_summary(feature["values"])
            if entry["summary"] is None:
                entry["kind"] = kind = "skip"
                entry["reason"] = "Sonlu sayısal değer yok."
        elif kind == "category":
            feature["labels"] = _labels(series)
            entry["summary"] = _category_summary(feature["labels"])
        elif kind == "time":
            present = series.drop_nulls()
            entry["summary"] = dict(
                n=present.len(),
                min=str(present.min()) if present.len() else None,
                max=str(present.max()) if present.len() else None,
            )
        else:
            entry["reason"] = {
                "identifier": "Kimlik sütunu; özet ve ilişki hesaplanmaz.",
                "text": "Serbest metin; bu raporda özetlenmez.",
                "ignored": "Analiz dışında işaretli.",
            }.get(resolved, "Bu raporda özetlenmez.")
        columns.append(entry)
        prepared[column["id"]] = feature
        control.progress("Keşif raporu: sütunlar", index + 1, len(request["columns"]))
    target = None
    if target_id:
        entry = next((c for c in columns if c["id"] == target_id), None)
        if entry is None or entry["kind"] not in ("numeric", "category"):
            raise ProjectError("Hedef sayısal ölçüm ya da kategori olmalı.")
        target = dict(
            prepared[target_id], kind=entry["kind"], id=target_id, name=entry["name"]
        )
        if entry["kind"] == "category":
            counts = Counter(v for v in target["labels"] if v is not None)
            if len(counts) < 2:
                raise ProjectError("Kategori hedefinde en az iki farklı değer olmalı.")
            target["classes"] = sorted(counts)
            # En az görülen sınıf, çoğu zaman bulunmak istenen sınıftır (ör. 1 = hayatta).
            target["focus"] = min(counts.items(), key=lambda kv: (kv[1], kv[0]))[0]
        for entry in columns:
            control.check()
            if entry["id"] == target_id or entry["kind"] not in ("numeric", "category"):
                continue
            entry["target"] = _target_relation(entry, prepared[entry["id"]], target)
    masks = _groups(frame, compare, used, names)
    if masks:
        for entry in columns:
            control.check()
            if entry["kind"] in ("numeric", "category"):
                entry["compare"] = _compare(entry, prepared[entry["id"]], masks)
    ranking = sorted(
        (
            dict(
                id=c["id"],
                name=c["name"],
                strength=c["target"]["strength"],
                label=c["target"]["label"],
            )
            for c in columns
            if c.get("target") and c["target"]["strength"] is not None
        ),
        key=lambda r: -r["strength"],
    )
    checked(request, control)
    return dict(
        schema="ExploreReport/v1",
        dataset_version=request["version_id"],
        scope="sample" if used < population else "full",
        used_n=used,
        population_n=population,
        column_count=len(request["columns"]),
        columns_shown=len(columns),
        target=dict(
            id=target["id"],
            name=target["name"],
            kind=target["kind"],
            focus=target.get("focus"),
            classes=target.get("classes", []),
        )
        if target
        else None,
        ranking=ranking,
        compare=dict(
            kind=compare.get("kind"),
            labels=list(masks[0]),
            a_n=int(masks[1].sum()),
            b_n=int(masks[2].sum()),
            flagged=[
                c["name"] for c in columns if (c.get("compare") or {}).get("flagged")
            ],
        )
        if masks
        else None,
        columns=columns,
        notes=[
            "İlişki ölçüleri neden-sonuç göstermez; yalnız birlikte değişimi özetler.",
            "Sayısal–sayısal: Pearson r (−1…1). Sayısal–kategori: η (0…1). Kategori–kategori: Cramér V (0…1).",
            "Karşılaştırmada sayısal sütunlar için standart fark (|d| ≥ 0,2 belirgin), kategoriler için dağılım farkı (≥ 0,1 belirgin) kullanılır.",
        ],
    )


def _fmt(value, digits=2):
    if value is None or (isinstance(value, float) and not math.isfinite(value)):
        return "—"
    if isinstance(value, float):
        text = (
            f"{value:,.{digits}f}" if abs(value) >= 1 or value == 0 else f"{value:.3g}"
        )
        return text.replace(",", "\u202f").replace(".", ",")
    return str(value)


def _bars(values, labels, width=320, height=90):
    peak = max(values) if values else 0
    if not peak:
        return ""
    step = width / len(values)
    rects = "".join(
        f'<rect x="{i * step + 1:.1f}" y="{height - v / peak * (height - 4):.1f}" '
        f'width="{max(1.0, step - 2):.1f}" height="{v / peak * (height - 4):.1f}">'
        f"<title>{html.escape(str(labels[i]))}: {v}</title></rect>"
        for i, v in enumerate(values)
    )
    return f'<svg class="hist" viewBox="0 0 {width} {height}" role="img">{rects}</svg>'


def to_html(report, title):
    """Kendi içinde tam bir HTML dosyası; dış bağlantı ya da betik yok."""
    e = html.escape
    target = report.get("target")
    compare = report.get("compare")
    parts = [
        "<!DOCTYPE html><html lang='tr'><head><meta charset='utf-8'>",
        f"<title>{e(title)}</title><style>",
        "body{font-family:system-ui,sans-serif;max-width:960px;margin:24px auto;padding:0 16px;color:#1f2933}"
        "h1{font-size:1.6em}h2{font-size:1.15em;margin:0 0 6px}"
        ".col{border:1px solid #d9e2ec;border-radius:8px;padding:12px 16px;margin:12px 0}"
        ".muted{color:#617d98}.flag{color:#b44d12;font-weight:600}"
        "table{border-collapse:collapse}td,th{padding:3px 10px;text-align:left;border-bottom:1px solid #eef2f6}"
        ".hist rect{fill:#3b6fd4}.bar{display:inline-block;height:10px;background:#3b6fd4;border-radius:2px}",
        "</style></head><body>",
        f"<h1>{e(title)}</h1>",
        f"<p class='muted'>Veri sürümü {e(report['dataset_version'])} · "
        f"{report['used_n']} / {report['population_n']} kayıt"
        f"{' (ilk kayıtlardan örneklem)' if report['scope'] == 'sample' else ''} · "
        f"{report['columns_shown']} sütun</p>",
    ]
    if target:
        parts.append(f"<h2>Hedef: {e(target['name'])}</h2>")
        if report["ranking"]:
            parts.append(
                "<table><tr><th>Sütun</th><th>Hedefle ilişki</th><th></th></tr>"
            )
            for row in report["ranking"]:
                parts.append(
                    f"<tr><td>{e(row['name'])}</td><td>{e(row['label'])} ({_fmt(row['strength'])})</td>"
                    f"<td><span class='bar' style='width:{int(row['strength'] * 160)}px'></span></td></tr>"
                )
            parts.append("</table>")
    if compare:
        a, b = compare["labels"]
        parts.append(
            f"<h2>Karşılaştırma: {e(str(a))} ({compare['a_n']}) ile {e(str(b))} ({compare['b_n']})</h2>"
        )
        parts.append(
            "<p>"
            + (
                "Belirgin fark olan sütunlar: " + e(", ".join(compare["flagged"]))
                if compare["flagged"]
                else "Belirgin fark gösteren sütun yok."
            )
            + "</p>"
        )
    for column in report["columns"]:
        parts.append(f"<div class='col'><h2>{e(column['name'])}</h2>")
        parts.append(
            f"<p class='muted'>{e(KIND_LABELS.get(column['kind'], column['kind']))} · eksik "
            f"{column['missing']} (%{_fmt(column['missing_share'] * 100, 1)}) · {column['distinct']} farklı değer</p>"
        )
        summary = column.get("summary") or {}
        if column["kind"] == "numeric":
            parts.append(
                f"<p>Ortalama {_fmt(summary['mean'])} · Std. sapma {_fmt(summary['std'])} · "
                f"En küçük {_fmt(summary['min'])} · Medyan {_fmt(summary['median'])} · En büyük {_fmt(summary['max'])}</p>"
            )
            if summary.get("histogram"):
                h = summary["histogram"]
                parts.append(
                    _bars(
                        h["counts"],
                        [
                            f"{_fmt(h['edges'][i])}–{_fmt(h['edges'][i + 1])}"
                            for i in range(len(h["counts"]))
                        ],
                    )
                )
        elif column["kind"] == "category":
            parts.append("<table>")
            for item in summary["top"]:
                parts.append(
                    f"<tr><td>{e(item['value'])}</td><td>{item['count']}</td>"
                    f"<td><span class='bar' style='width:{int(item['share'] * 160)}px'></span> %{_fmt(item['share'] * 100, 1)}</td></tr>"
                )
            if summary["other"]:
                parts.append(
                    f"<tr><td class='muted'>Diğer</td><td>{summary['other']}</td><td></td></tr>"
                )
            parts.append("</table>")
        elif column["kind"] == "time":
            parts.append(
                f"<p>{e(str(summary.get('min')))} – {e(str(summary.get('max')))}</p>"
            )
        else:
            parts.append(f"<p class='muted'>{e(column.get('reason', ''))}</p>")
        relation = column.get("target")
        if relation:
            parts.append(
                f"<p>Hedefle ilişki: <b>{e(relation['label'])}</b> "
                f"({e(MEASURE_LABELS[relation['measure']])} = {_fmt(relation['value'])})</p>"
            )
        diff = column.get("compare")
        if diff and diff.get("value") is not None:
            parts.append(
                f"<p class='{'flag' if diff['flagged'] else 'muted'}'>Karşılaştırma: "
                f"{e(MEASURE_LABELS[diff['measure']])} = {_fmt(diff['value'])}"
                f"{' · belirgin fark' if diff['flagged'] else ''}</p>"
            )
        parts.append("</div>")
    parts.append(
        "<p class='muted'>" + "<br>".join(e(n) for n in report["notes"]) + "</p>"
    )
    parts.append("</body></html>")
    return "".join(parts)


KIND_LABELS = dict(
    numeric="Sayısal ölçüm",
    category="Kategori",
    time="Tarih / zaman",
    skip="Özetlenmedi",
)
MEASURE_LABELS = dict(
    pearson="Pearson r",
    eta="η (ilişki oranı)",
    cramers_v="Cramér V",
    smd="standart fark d",
    tvd="dağılım farkı",
)
