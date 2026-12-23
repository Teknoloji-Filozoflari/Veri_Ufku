"""Choices the explanation card offers, and their translation to the engine's settings.

The engine takes column ids, numeric edges and candidate values. Nobody should have to
write those by hand, so they are derived here from the model's own training data.
"""

from datetime import UTC, date, datetime

import numpy as np
import polars as pl

from veri_ufku.modeling.explanation import epoch, scalar, select_sample
from veri_ufku.storage.project_model import ProjectError

MAXIMUM_ROWS = 5000
LISTED_ROWS = 1000
LISTED_VALUES = 50
MAXIMUM_TRIALS = 100


def kind(series):
    if series.dtype == pl.Boolean:
        return "flag"
    if series.dtype.is_numeric():
        return "number"
    if series.dtype.is_temporal():
        return "time"
    return "category"


def shown(value):
    if value is None:
        return "boş"
    if isinstance(value, bool):
        return "evet" if value else "hayır"
    if isinstance(value, datetime):
        return value.strftime("%d.%m.%Y %H:%M")
    if isinstance(value, date):
        return value.strftime("%d.%m.%Y")
    if isinstance(value, str):
        return value if len(value) <= 30 else value[:29] + "…"
    return f"{float(value):.6g}".replace(".", ",")


def brief(value):
    """A calculated number, short enough to compare at a glance."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return shown(value)
    text = f"{value:.2f}" if abs(value) >= 0.1 or value == 0 else f"{value:.2g}"
    return (text.rstrip("0").rstrip(".") if "." in text else text).replace(".", ",")


def describe(frame, card):
    """Columns and rows the card can offer, in the words a person uses."""
    names = {c["id"]: c["name"] for c in card["columns"]}
    features = []
    for feature in card["features"]:
        series = frame[feature["name"]]
        present = series.drop_nulls()
        entry = dict(
            id=feature["id"],
            name=feature["name"],
            unit=feature["unit"] or "",
            kind=kind(series),
            whole=series.dtype.is_integer(),
            values=[],
            low="",
            high="",
        )
        if entry["kind"] == "number" and len(present):
            entry.update(low=shown(present.min()), high=shown(present.max()))
        elif entry["kind"] == "flag":
            entry["values"] = ["evet", "hayır"]
        elif entry["kind"] == "category" and present.n_unique() <= LISTED_VALUES:
            entry["values"] = sorted(str(v) for v in present.unique())
        features.append(entry)
    order = {rid: i for i, rid in enumerate(frame["__vu_row_id"])}
    # Only rows the model has not learnt from can be explained fairly.
    ids = [i for i in card["split"]["membership"]["validation"] if i in order]
    ids.sort(key=order.get)
    told = [f["name"] for f in card["features"][:3]] + [card["target"]["name"]]
    rows = []
    for ident in ids[:LISTED_ROWS]:
        position = order[ident]
        row = frame.row(position, named=True)
        rows.append(
            dict(
                id=ident,
                name=f"{position + 1}. satır · "
                + " · ".join(f"{name}: {shown(row[name])}" for name in told),
                values={f["id"]: shown(row[f["name"]]) for f in card["features"]},
            )
        )
    columns = [
        dict(
            id=ident,
            name=name,
            kind=kind(frame[name]),
            groups=frame[name].drop_nulls().n_unique(),
        )
        for ident, name in names.items()
        if name in frame.columns
    ]
    return dict(features=features, rows=rows, columns=columns, total=len(ids))


def number(text, name):
    try:
        value = float(str(text).strip().replace(" ", "").replace(",", "."))
    except ValueError:
        value = float("nan")
    if not np.isfinite(value):
        raise ProjectError(f"“{name}” için bir sayı yaz.")
    return value


def typed(text, series, name):
    """Turn what the person wrote into the column's own kind of value."""
    if series.dtype == pl.Boolean:
        return str(text).strip().lower() in ("evet", "true", "1")
    if series.dtype.is_numeric():
        value = number(text, name)
        if not series.dtype.is_integer():
            return value
        if value != int(value):
            raise ProjectError(f"“{name}” tam sayı ister.")
        return int(value)
    if series.dtype.is_temporal():
        for pattern in ("%d.%m.%Y %H:%M", "%d.%m.%Y", "%Y-%m-%d"):
            try:
                return datetime.strptime(str(text).strip(), pattern).isoformat()
            except ValueError:
                continue
        raise ProjectError(f"“{name}” için gün.ay.yıl biçiminde bir tarih yaz.")
    return str(text)


def edges(values, parts):
    """Boundaries that put roughly the same number of rows into each part."""
    marks = np.unique(
        np.quantile(np.asarray(values, dtype=float), np.linspace(0, 1, parts + 1))
    )
    return [float(v) for v in marks]


def slices(frame, card, ids, parts):
    names = {c["id"]: c["name"] for c in card["columns"]}
    out = []
    for ident in ids:
        name = names[ident]
        series = frame[name]
        present = series.drop_nulls()
        form = kind(series)
        if ident == card["target"]["id"] and card["purpose"] == "classification":
            out.append(dict(column_id=ident, kind="class"))
            continue
        if form == "time":
            marks = edges([epoch(v) for v in present], parts) if len(present) else []
        elif form == "number" and present.n_unique() > 10:
            marks = edges([float(v) for v in present], parts)
        else:
            marks = None
        if marks is None:
            if present.n_unique() > 20:
                raise ProjectError(
                    f"“{name}” sütununda 20'den çok farklı değer var. Daha az gruplu bir sütun seç."
                )
            out.append(dict(column_id=ident, kind="group"))
        elif len(marks) < 2:
            raise ProjectError(f"“{name}” sütununda bölünecek kadar farklı değer yok.")
        else:
            out.append(
                dict(
                    column_id=ident,
                    kind="time" if form == "time" else "range",
                    edges=marks,
                )
            )
    return out


def candidates(frame, card, value, vary):
    """A small set of observed values to try for every column that may change."""
    features = {f["id"]: f["name"] for f in card["features"]}
    learnt = frame.filter(pl.col("__vu_row_id").is_in(card["fit_row_ids"]))
    background, _ = select_sample(learnt, value["background_rows"], value["seed"] + 1)
    row = frame.filter(pl.col("__vu_row_id") == value["local_row_id"])
    if len(row) != 1:
        raise ProjectError("Önce açıklanacak satırı seç.")
    chosen = [ident for ident in features if vary.get(ident, "fixed") != "fixed"]
    if not chosen:
        raise ProjectError("Değişebilecek en az bir sütun seç.")
    if len(chosen) == len(features):
        raise ProjectError("En az bir sütunu sabit tut.")
    each = min(10, max(2, int(MAXIMUM_TRIALS ** (1 / len(chosen)) + 1e-9)))
    if each ** len(chosen) > MAXIMUM_TRIALS:
        raise ProjectError("En çok altı sütun birlikte değişebilir.")
    rules = {}
    for ident in chosen:
        name = features[ident]
        now = row[name][0]
        if now is None:
            raise ProjectError(
                f"“{name}” bu satırda boş. Sabit tut ya da başka satır seç."
            )
        seen = background[name].drop_nulls()
        form = kind(seen)
        if form == "time" or not len(seen):
            raise ProjectError(f"“{name}” bu hesapta değiştirilemiyor. Sabit tut.")
        if form == "number":
            low, high = float(seen.min()), float(seen.max())
            direction = vary[ident]
            if low <= float(now) <= high:
                start = float(now) if direction == "increase" else low
                stop = float(now) if direction == "decrease" else high
            else:
                start, stop = low, high
            values = np.linspace(start, stop, each - 1 if each > 2 else each).tolist()
            if low <= float(now) <= high:
                values.append(float(now))
            if seen.dtype.is_integer():
                values = [int(round(v)) for v in values]
            else:
                values = [float(f"{v:.6g}") for v in values]
                values = [min(max(v, low), high) for v in values]
            values = sorted(set(values))[:each]
        else:
            direction = "any"
            counts = seen.value_counts(sort=True)[name].to_list()
            values = [now] if now in counts else []
            values += [v for v in counts if v != now]
            values = [scalar(v) for v in values[:each]]
        rules[ident] = dict(values=values, direction=direction, cost=1)
    return rules, [ident for ident in features if ident not in rules]


def settings(frame, card, choices):
    """ExplainSpec fields for what was chosen on the card."""
    method = choices["method"]
    names = {f["id"]: f["name"] for f in card["features"]}
    value = dict(
        method=method,
        sample_rows=int(choices.get("sample_rows", 100)),
        background_rows=int(choices.get("background_rows", 40)),
        seed=int(choices.get("seed", 51)),
        repeats=int(choices.get("repeats", 3)),
        grid_points=int(choices.get("grid_points", 8)),
    )
    if method in ("pdp", "ice", "local-linear", "shap"):
        value["class_label"] = choices.get("class_label", "")
    if method in ("pdp", "ice"):
        if choices.get("feature") not in names:
            raise ProjectError("Bir sütun seç.")
        value["features"] = [choices["feature"]]
    if method in ("local-linear", "what-if", "constrained"):
        if not choices.get("row"):
            raise ProjectError("Önce açıklanacak satırı seç.")
        value["local_row_id"] = choices["row"]
    if method == "shap":
        # Exact enumeration: the adapter accepts at most twenty rows.
        value["sample_rows"] = min(value["sample_rows"], 20)
    if method == "slices":
        value["slices"] = slices(
            frame, card, choices.get("slices", []), int(choices.get("parts", 4))
        )
    if method == "fairness":
        if not choices.get("sensitive"):
            raise ProjectError("Karşılaştırılacak grup sütununu ekle.")
        value["sensitive_columns"] = choices["sensitive"]
        value["positive_class"] = choices.get("positive_class", "")
    if method == "what-if":
        changes = {
            ident: typed(text, frame[names[ident]], names[ident])
            for ident, text in choices.get("changes", {}).items()
            if ident in names
        }
        if not changes:
            raise ProjectError("En az bir sütuna yeni değer yaz.")
        value["changes"] = changes
    if method == "constrained":
        value["constraints"], value["immutable_features"] = candidates(
            frame, card, value, choices.get("vary", {})
        )
        if card["purpose"] == "classification":
            value["desired_class"] = choices.get("desired_class", "")
        else:
            value["desired_min"] = number(choices.get("desired_min", ""), "En az")
            value["desired_max"] = number(choices.get("desired_max", ""), "En çok")
    return value


def signed(value):
    text = shown(value)
    return text if value < 0 else "+" + text


def ratio(value):
    return "–" if value is None else "%" + f"{100 * value:.1f}".replace(".", ",")


def moment(seconds):
    return datetime.fromtimestamp(seconds, UTC).strftime("%d.%m.%Y")


def part_name(entry):
    label = entry["label"]
    if label is None or label == "missing":
        return "boş olanlar"
    if label == "outside_declared_ranges":
        return "aralık dışı"
    if isinstance(label, dict):
        name = moment if entry["kind"] == "time" else shown
        return f"{name(label['lower'])} – {name(label['upper'])}"
    return shown(label)


def importance(report, names, card):
    values = sorted(report["permutation"]["values"], key=lambda v: -v["mean"])
    accuracy = report["permutation"]["metric"] == "accuracy"
    top = values[0]
    if top["mean"] <= 0:
        headline = "Model hiçbir sütuna belirgin biçimde dayanmıyor."
    else:
        headline = f"Model en çok “{names[top['column_id']]}” sütununa dayanıyor."
    loss = "Doğruluk kaybı (puan)" if accuracy else "Ortalama hata artışı"
    scale = 100 if accuracy else 1
    base = report["permutation"]["baseline"]
    return dict(
        headline=headline,
        rows=[
            ["Karıştırmadan önce doğruluk", ratio(base)]
            if accuracy
            else ["Karıştırmadan önce ortalama hata", brief(-base)]
        ],
        notes=[
            "Her sütunun değerleri sırayla karıştırıldı; başarı ne kadar düşüyorsa sütun o kadar önemli.",
            "Birbirine benzeyen iki sütun önemi paylaşır; ikisi de önemsiz görünebilir.",
        ],
        bars=[
            dict(term=names[v["column_id"]], count=max(0.0, v["mean"] * scale))
            for v in values
        ],
        tables=[
            dict(
                title="Sütunların önemi",
                headers=["Sütun", loss, "Tekrarlar arası oynama"],
                rows=[
                    [
                        names[v["column_id"]],
                        brief(v["mean"] * scale),
                        brief(v["std"] * scale),
                    ]
                    for v in values
                ],
            )
        ],
    )


def dependence(report, names, card):
    pdp, target = report["pdp"], card["target"]["name"]
    name, mean = names[pdp["column_id"]], pdp["mean"]
    chance = card["purpose"] == "classification"
    told = ratio if chance else brief
    wanted = report["spec"]["class_label"]
    subject = f"“{wanted}” olasılığı" if chance else f"tahmin edilen {target}"
    low, high = min(mean), max(mean)
    out = dict(
        headline=f"{name} değişince {subject} {told(low)} ile {told(high)} arasında oynuyor.",
        rows=[],
        notes=[
            "Öbür sütunlar olduğu gibi bırakıldı, yalnız bu sütun değiştirildi. "
            "Sütunlar birbirine bağlıysa bazı birleşimler gerçekte görülmeyebilir."
        ],
        tables=[
            dict(
                title="Değer değer ortalama tahmin",
                headers=[name, "Ortalama olasılık" if chance else "Ortalama tahmin"],
                rows=[
                    [brief(v), told(m)] for v, m in zip(pdp["grid"], mean, strict=True)
                ],
            )
        ],
        axis=name,
        response="Olasılık" if chance else target,
    )
    if pdp["numeric_axis"]:
        out["curve"] = [dict(x=v, y=m) for v, m in zip(pdp["grid"], mean, strict=True)]
        if report["ice"]:
            out["lines"] = report["ice"][:10]
            out["mean"], out["grid"] = mean, pdp["grid"]
    return out


def additive(entry, names, card, class_label):
    chance = card["purpose"] == "classification"
    told = ratio if chance else brief
    parts = sorted(entry["contributions"], key=lambda v: -abs(v["value"]))
    top = parts[0]
    way = "yukarı" if top["value"] >= 0 else "aşağı"
    subject = f"“{class_label}” olasılığı" if chance else "Tahmin"
    return dict(
        headline=f"{subject} {told(entry['prediction'])}; onu en çok “{names[top['column_id']]}” {way} çekti.",
        rows=[
            [
                "Başlangıç (karşılaştırma satırlarının ortalaması)",
                told(entry["baseline"]),
            ],
            ["Bu satırın tahmini", told(entry["prediction"])],
        ],
        tables=[
            dict(
                title="Tahmini başlangıçtan uzaklaştıranlar",
                headers=["Sütun", "Katkı"],
                rows=[
                    [
                        names[v["column_id"]],
                        signed(v["value"] * (100 if chance else 1))
                        + (" puan" if chance else ""),
                    ]
                    for v in parts
                ],
            )
        ],
        notes=["Başlangıç ile katkıların toplamı tahmini verir."],
    )


def shapley(report, names, card):
    value = report["shap"]
    out = additive(value["local"][0], names, card, report["spec"]["class_label"])
    means = sorted(value["global_values"], key=lambda v: -abs(v["value"]))
    out["headline"] = (
        f"Tahminleri ortalamada en çok “{names[means[0]['column_id']]}” oynatıyor."
    )
    out["tables"][0]["title"] = "Örnek: ilk satırın tahmini"
    out["tables"].insert(
        0,
        dict(
            title="Bütün satırlarda ortalama etki",
            headers=["Sütun", "Ortalama etki"],
            rows=[[names[v["column_id"]], brief(v["value"])] for v in means],
        ),
    )
    return out


def mistakes(report, names, card):
    accuracy = card["purpose"] == "classification"
    told = ratio if accuracy else shown
    entries = [v for v in report["slices"] if v["n"]]
    sized = [v for v in entries if v["value"] is not None and not v["small_group"]]
    headline = "Gruplar karşılaştırmak için çok küçük."
    if sized:
        worst = (min if accuracy else max)(sized, key=lambda v: v["value"])
        measure = "doğruluk" if accuracy else "ortalama hata"
        headline = (
            f"En zayıf olduğu yer: {names[worst['column_id']]} {part_name(worst)} "
            f"({measure} {told(worst['value'])})."
        )
    tables = []
    for ident in dict.fromkeys(v["column_id"] for v in entries):
        tables.append(
            dict(
                title=names[ident],
                headers=[
                    "Grup",
                    "Satır",
                    "Doğruluk" if accuracy else "Ortalama hata",
                    "%95 aralık",
                ],
                rows=[
                    [
                        part_name(v),
                        shown(v["n"]) + (" (az)" if v["small_group"] else ""),
                        "–" if v["value"] is None else told(v["value"]),
                        f"{told(v['uncertainty']['lower'])} – {told(v['uncertainty']['upper'])}"
                        if (v["uncertainty"] or {}).get("lower") is not None
                        else "–",
                    ]
                    for v in entries
                    if v["column_id"] == ident and v["n"]
                ],
            )
        )
    return dict(
        headline=headline,
        rows=[],
        tables=tables,
        notes=[
            "30 satırdan küçük gruplarda sonuç şansa çok bağlıdır.",
            "Çok sayıda grup arasından en kötüyü seçmek de yanıltabilir; yeni veriyle doğrula.",
        ],
    )


def equality(report, names, card):
    value = report["fairness"]
    gaps = value["disparities"]
    worst = max(gaps, key=lambda v: v["demographic_parity_difference"] or 0)
    gap = worst["demographic_parity_difference"]
    good = value["positive_class"]
    if gap is None:
        headline = "Karşılaştıracak kadar grup yok."
    else:
        headline = (
            f"“{good}” tahmini oranı, {names[worst['column_id']]} grupları arasında "
            f"{brief(100 * gap)} puan değişiyor."
        )
    tables = []
    for ident in dict.fromkeys(v["column_id"] for v in value["groups"]):
        tables.append(
            dict(
                title=names[ident],
                headers=[
                    "Grup",
                    "Satır",
                    f"“{good}” dediği",
                    f"Gerçekte “{good}”",
                    "Yakaladığı",
                    "Yanlış alarm",
                ],
                rows=[
                    [
                        "boş olanlar" if v["label"] is None else shown(v["label"]),
                        shown(v["n"]) + (" (az)" if v["small_group"] else ""),
                        ratio(v["selection_rate"]),
                        ratio(v["base_rate"]),
                        ratio(v["tpr"]),
                        ratio(v["fpr"]),
                    ]
                    for v in value["groups"]
                    if v["column_id"] == ident and v["n"]
                ],
            )
        )
    return dict(
        headline=headline,
        rows=[],
        tables=tables,
        notes=[
            "Gruplarda gerçek oranlar farklıysa bütün ölçüler aynı anda eşitlenemez.",
            "Bu tablo modelin adil olduğunu kanıtlamaz; farkın nedenini araştırmak sana kalır.",
        ],
    )


def outcome(value, card):
    if card["purpose"] == "classification":
        return f"“{value}”"
    return brief(float(value))


def scenario(report, names, card):
    value = report["what_if"]
    before, after = outcome(value["original"], card), outcome(value["modified"], card)
    same = value["original"] == value["modified"]
    return dict(
        headline=f"Tahmin değişmedi: {after}."
        if same
        else f"Tahmin {before} yerine {after} oldu.",
        rows=[],
        tables=[
            dict(
                title="Yeni değerler",
                headers=["Sütun", "Yeni değer"],
                rows=[[names[k], shown(v)] for k, v in value["changes"].items()],
            )
        ],
        notes=["Gerçekte bu değeri değiştirmek aynı sonucu vermeyebilir."],
    )


def suggestions(report, names, card):
    value = report["constrained"]
    found = value["candidates"]
    if not found:
        headline = "Denenen değerlerle istenen sonuca ulaşılamadı."
    else:
        headline = f"{value['matching_count']} değişiklik istenen sonucu verdi. En küçüğü en üstte."
    return dict(
        headline=headline,
        rows=[["Denenen birleşim", shown(value["domain_size"])]],
        tables=[
            dict(
                title="Bulunan değişiklikler",
                headers=["Değişiklik", "Tahmin"],
                rows=[
                    [
                        ", ".join(
                            f"{names[k]}: {shown(v)}" for k, v in c["changes"].items()
                        )
                        or "değişiklik gerekmiyor",
                        outcome(c["prediction"], card),
                    ]
                    for c in found
                ],
            )
        ]
        if found
        else [],
        notes=[
            "Yalnız veride görülen değerler denendi.",
            "Gerçekte bu değeri değiştirmek aynı sonucu vermeyebilir.",
        ],
    )


READERS = {
    "permutation": importance,
    "pdp": dependence,
    "ice": dependence,
    "shap": shapley,
    "slices": mistakes,
    "fairness": equality,
    "what-if": scenario,
    "constrained": suggestions,
}


def summary(report):
    """What the result says, ready for the card: headline, rows, notes, tables, charts."""
    if not report:
        return {}
    card, spec = report["card"], report["spec"]
    names = {c["id"]: c["name"] for c in card["columns"]}
    if spec["method"] == "local-linear":
        out = additive(report["local"], names, card, spec["class_label"])
    else:
        out = READERS[spec["method"]](report, names, card)
    told = report["provenance"]
    out["notes"] += [
        "Bunlar modelin davranışıdır; neden-sonuç göstermez.",
        f"Hesap, modelin öğrenmediği doğrulama satırlarıyla yapıldı ({told['n']} satır).",
    ]
    return out
