"""Kayıtlı rapordan okunur bölümler üretir; hiçbir sayıyı yeniden hesaplamaz.

HTML, PDF, Word, sunum ve etkileşimli dosya bu görünümü paylaşır. Kimlikler,
ayarlar ve bütün ham alanlar kaybolmaz: aynı paketteki ``report.md`` dosyası
kayıt dökümünü eksiksiz taşır.
"""

import re

from veri_ufku.exports.plain_records import (
    CHART_KINDS,
    METRIC_NAMES,
    NOTE_METHOD,
    TEST_NAMES,
    plain_method,
    plain_result,
)

TYPE_NAMES = {
    "text": "Metin",
    "string": "Metin",
    "decimal": "Ondalık sayı",
    "float64": "Ondalık sayı",
    "float32": "Ondalık sayı",
    "boolean": "Doğru/yanlış",
    "date": "Tarih",
    "datetime": "Tarih ve saat",
    "categorical": "Kategori",
}
LIMITS = (
    "Rapor kayıtlı sonuçları olduğu gibi gösterir; hiçbirini yeniden hesaplamaz.",
    "Notlar ve yorumlar raporu hazırlayan kişinin sözleridir.",
    "Kaydı olmayan ölçü “kayıtlı değil” diye görünür; yerine değer konmaz.",
    "Birlikte değişim tek başına neden-sonuç göstermez.",
    "Kişisel veri taraması bilinen kalıplara bakar. Paylaşmadan önce metni sen de oku.",
)
PLAIN_LIMITS = (
    "Rapor, kayıtlı sonuçları olduğu gibi gösterir; hiçbirini yeniden hesaplamaz. "
    "Notlar ve yorumlar senin sözlerindir, hesaplanmış bulgu sayılmaz. Kaydı olmayan "
    "ölçü “kayıtlı değil” diye görünür."
)
DETAIL_NOTE = (
    "Kayıt numaraları, bütün ayarlar ve ham sayılar rapor paketindeki "
    "report.md dosyasında."
)


def number(value, digits=3):
    """Türkçe ondalık yazım; gereksiz sıfır bırakmaz."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return "kayıtlı değil" if value is None else str(value)
    if isinstance(value, int):
        return f"{value:,}".replace(",", ".")
    if value != value or value in (float("inf"), float("-inf")):
        return "hesaplanamadı"
    if value and abs(value) < 10**-digits:
        text = f"{value:.2g}"
    else:
        text = f"{value:.{digits}f}"
        text = text.rstrip("0").rstrip(".") if "." in text else text
    return "0" if text in ("-0", "") else text.replace(".", ",")


def type_name(value):
    text = str(value or "").lower()
    if text in TYPE_NAMES:
        return TYPE_NAMES[text]
    if text.startswith(("int", "uint")):
        return "Tam sayı"
    if text.startswith(("decimal", "float")):
        return "Ondalık sayı"
    if text.startswith(("datetime", "timestamp")):
        return "Tarih ve saat"
    return str(value or "")


# --- Kayıttan okunur parçalar ---------------------------------------------


def _size_word(name, value):
    lowered = str(name or "").lower()
    if re.search("cohen|hedges", lowered):
        cuts = (0.2, 0.5, 0.8)
    elif re.search("omega|epsilon|eta", lowered):
        cuts = (0.01, 0.06, 0.14)
    elif re.search(r"cramér|cramer|pearson|spearman|^r\b|rho|korelasyon", lowered):
        cuts = (0.1, 0.3, 0.5)
    else:
        return ""
    words = ("çok küçük", "küçük", "orta", "büyük")
    return words[sum(abs(value) >= cut for cut in cuts)]


def _analysis(value):
    """İstatistik testinin karar cümlesi, etkisi ve grup özetleri."""
    primary = value.get("primary") or {}
    if not primary:
        return []
    spec = value.get("spec") or {}
    relation = spec.get("path") in ("numeric", "categorical")
    parts = []
    name = TEST_NAMES.get(value.get("method"), value.get("method_label"))
    used = value.get("used_rows")
    line = str(name or "İstatistik testi")
    line = line[:1].upper() + line[1:]
    if isinstance(used, int):
        line += f", {number(used)} satır"
        excluded = value.get("excluded_rows")
        if isinstance(excluded, int) and excluded:
            line += f" ({number(excluded)} satır dışarıda kaldı)"
    parts.append(["text", line + "."])
    p = primary.get("p_value")
    if isinstance(p, (int, float)):
        shown = "p < 0,001" if p < 0.001 else "p = " + number(p)
        if p < 0.05:
            text = (
                "İki sütun arasında rastlantıyla açıklanması zor bir ilişki var"
                if relation
                else "Gruplar arasında rastlantıyla açıklanması zor bir fark var"
            )
        else:
            text = (
                "Bu veriyle net bir ilişki gösterilemedi"
                if relation
                else "Bu veriyle gruplar arasında net bir fark gösterilemedi"
            )
        parts.append(["text", f"{text} ({shown})."])
    effect = primary.get("effect") or {}
    if isinstance(effect.get("value"), (int, float)):
        label = str(effect.get("name") or "Etki")
        groups = value.get("group_labels") or []
        if len(groups) == 2:
            label = label.replace("ilk grup", groups[0]).replace(
                "ikinci grup", groups[1]
            )
        text = f"{label}: {number(effect['value'], 2)}"
        interval = effect.get("confidence_interval")
        if interval:
            text += (
                f" (%{round(interval['level'] * 100)} güven aralığı "
                f"{number(interval['low'], 2)} ile {number(interval['high'], 2)})"
            )
        parts.append(["text", text + "."])
    for size in primary.get("effect_sizes") or []:
        if isinstance(size.get("value"), (int, float)):
            word = _size_word(size.get("name"), size["value"])
            text = f"Etki büyüklüğü: {size['name']} = {number(size['value'], 2)}"
            parts.append(["text", text + (f" ({word})." if word else ".")])
            break
    rows = [
        [
            str(s.get("label", "")),
            number(s.get("n")),
            number(s.get("mean"), 2),
            number(s.get("median"), 2),
            number(s.get("std"), 2),
        ]
        for s in value.get("summaries") or []
        if isinstance(s, dict) and "mean" in s
    ]
    if rows:
        headers = ["Grup", "Satır", "Ortalama", "Ortanca", "Standart sapma"]
        parts.append(["table", headers, rows])
    return parts


def _assumptions(value):
    """Testin dayanağı olan denetimler: başlık, durum ve öneri."""
    out = []
    for card in (value.get("assumption_check") or {}).get("cards") or []:
        text = f"{card.get('title', '')}: {card.get('detail', '')}"
        if card.get("status") != "ok" and card.get("if_violated"):
            text += " " + card["if_violated"]
        out.append(text.replace("p=", "p = ").replace("p = 0.000", "p < 0,001"))
    return [["list", out]] if out else []


def _model_name(ident):
    from veri_ufku.modeling.family_contracts import FAMILY_NAMES

    names = {
        "baseline": "Başlangıç modeli",
        "linear": "Doğrusal model",
        "ridge": "Ridge (düzenlenmiş doğrusal)",
        "forest": "Rastgele orman",
        "logistic": "Lojistik regresyon",
        "tree": "Karar ağacı",
    }
    return names.get(ident) or FAMILY_NAMES.get(ident) or str(ident or "")


METRICS = {
    **METRIC_NAMES,
    "precision": "kesinlik",
    "recall": "duyarlılık",
    "f1": "F1 (denge puanı)",
    "f1_macro": "F1 (denge puanı)",
    "roc_auc": "ayırma gücü (ROC AUC)",
    "pr_auc": "kesinlik-duyarlılık alanı (PR AUC)",
    "average_precision": "kesinlik-duyarlılık alanı (PR AUC)",
    "log_loss": "olasılık hatası (log loss)",
    "brier": "olasılık hatası (Brier)",
    "balanced_accuracy": "dengeli doğruluk",
    "mape": "yüzde hata (MAPE)",
    "median_ae": "ortanca mutlak hata",
}


def _metric(ident):
    text = METRICS.get(str(ident), str(ident or "").replace("_", " "))
    return text[:1].upper() + text[1:]


def _model(value):
    """Seçilen model, denenen modeller ve ölçüler; yeni ölçü üretmez."""
    parts = []
    card = value.get("model_card") or {}
    target = card.get("target")
    if isinstance(target, dict):
        target = target.get("name")
    features = [str(f.get("name")) for f in card.get("features") or [] if f.get("name")]
    text = "Seçilen model: " + _model_name(value.get("selected_model") or "baseline")
    if target and not str(target).startswith("col:"):
        text += f". Tahmin edilen sütun: {target}"
    parts.append(["text", text + "."])
    if features:
        parts.append(["text", "Kullanılan sütunlar: " + ", ".join(features) + "."])
    rows = value.get("comparison") or []
    keys = [k for k in ("cv_mae", "cv_f1") if rows and k in rows[0]]
    if keys:
        label = "Ortalama hata (MAE)" if keys[0] == "cv_mae" else "Denge puanı (F1)"
        table = [[_model_name(r.get("model")), number(r.get(keys[0]))] for r in rows]
        parts.append(["heading", "Denenen modeller"])
        parts.append(["table", ["Model", label], table])
    wanted = "test" if value.get("mode") == "final" else "validation"
    chosen = next(
        (e for e in value.get("evaluations") or [] if e.get("scope") == wanted), None
    )
    folds = {m.get("metric"): m for m in value.get("cv_summary") or []}
    metrics = (chosen or {}).get("metrics") or []
    shown = "Son sınav" if wanted == "test" else "Doğrulama"
    table = []
    for item in metrics:
        if not isinstance(item.get("value"), (int, float)):
            continue
        cell = number(item["value"])
        if isinstance(item.get("ci_low"), (int, float)):
            cell += f" (%95: {number(item['ci_low'], 2)}–{number(item['ci_high'], 2)})"
        fold = folds.get(item.get("metric")) or {}
        mean = fold.get("mean")
        cross = (
            f"{number(mean)} ± {number(fold.get('standard_deviation'), 2)}"
            if isinstance(mean, (int, float))
            else "—"
        )
        table.append([_metric(item.get("metric")), cell, cross])
    if table:
        n = chosen.get("evaluation_n")
        head = f"{shown} ({number(n)} satır)" if isinstance(n, int) else shown
        parts.append(["heading", "Başarı ölçüleri"])
        parts.append(["table", ["Ölçü", head, "Çapraz doğrulama ortalaması"], table])
    if wanted == "validation" and table:
        parts.append(
            ["text", "Bu ölçüler model seçerken kullanıldı; son sınav ayrı yapılır."]
        )
    return parts


def reading(kind, block_kind, value):
    """Bir sonuç kaydının okunur parçaları; tanınmayan kayıtta boş liste."""
    if kind == "analysis":
        return _assumptions(value) if block_kind == "diagnostic" else _analysis(value)
    if kind == "baseline":
        return _model(value)
    return []


# --- Rapor bölümleri -------------------------------------------------------


def _finding(entry):
    note = entry.get("method") == NOTE_METHOD
    question = str(entry.get("question") or "")
    interpretation = str(entry.get("interpretation") or "").strip()
    parts = [["heading", question]]
    result = plain_result(entry.get("stage"), entry.get("result"))
    if note:
        if interpretation and interpretation != question:
            parts.append(["text", interpretation])
    else:
        parts.extend(["text", line] for line in interpretation.splitlines() if line)
        if result and not interpretation:
            parts.append(["text", result[:1].upper() + result[1:] + "."])
    if entry.get("decision"):
        parts.append(["text", "Karar: " + str(entry["decision"])])
    meta = [str(entry.get("stage_label") or "")]
    if note:
        meta.append("Not")
    else:
        meta.append(plain_method(entry.get("method")))
    counts = entry.get("counts") or []
    if counts:
        meta.append(
            f"{number(counts[0])} satır"
            if len(set(counts)) == 1
            else f"{number(counts[1])} satırdan {number(counts[0])}"
        )
    if entry.get("stale"):
        meta.append("tablonun eski hâline ait")
    parts.append(["meta", " · ".join(m for m in meta if m)])
    return parts


def _block(block):
    kind = block["kind"]
    parts = []
    if kind == "findings" and block.get("entries"):
        for entry in block["entries"]:
            parts.extend(_finding(entry))
    elif kind == "dictionary":
        columns = (block.get("data") or {}).get("columns") or []
        parts.append(
            [
                "table",
                ["Sütun", "Tür"],
                [[str(c.get("name")), type_name(c.get("type"))] for c in columns],
            ]
        )
        if block.get("attachments"):
            parts.append(["meta", "Sütun özetinin kodu rapor paketinde."])
    elif kind == "table":
        rows = block.get("data") or []
        names = list(rows[0]) if rows else []
        if rows:
            cells = [
                ["" if row.get(n) is None else str(row.get(n)) for n in names]
                for row in rows
            ]
            parts.append(["table", names, cells])
        else:
            parts.append(["text", "Bu tabloda satır yok."])
        if block.get("caption"):
            parts.append(["text", str(block["caption"])])
        if isinstance(block.get("total_n"), int):
            parts.append(
                [
                    "meta",
                    f"Tablonun ilk {number(block.get('n'))} satırı; "
                    f"tamamı {number(block['total_n'])} satır.",
                ]
            )
    elif kind == "chart":
        data = block.get("data") or {}
        chart = CHART_KINDS.get((data.get("spec") or {}).get("kind"), "grafik")
        if block.get("image"):
            parts.append(["image", block["image"], block["title"] + ": " + chart])
        if block.get("caption"):
            parts.append(["text", str(block["caption"])])
        meta = chart[:1].upper() + chart[1:]
        if isinstance(data.get("used_n"), int):
            meta += f" · {number(data['used_n'])} satır"
        parts.append(["meta", meta])
    elif kind == "bibliography":
        refs = block.get("references") or []
        parts.extend(["link", ref["title"], ref["url"]] for ref in refs)
    elif "record_id" in block:
        parts.extend(block.get("reading") or [])
        if not parts:
            parts.append(
                [
                    "text",
                    "Bu çalışmanın bütün değerleri paketteki report.md dosyasında.",
                ]
            )
    elif isinstance(block.get("text"), str):
        parts.extend(["text", line] for line in block["text"].splitlines() if line)
    return parts


def sections(value):
    """Okuma sırasıyla bölümler: ``[{title, parts}]``.

    Parça türleri: text, meta, heading, list, table, image, link. ``each`` olan
    bölümde her başlık kendi başına durur; sunum onu ayrı slayta koyar.
    """
    from veri_ufku.exports.report_preflight import refresh_line

    out = [
        dict(
            title=str(block["title"]),
            parts=_block(block),
            each=block["kind"] == "findings",
        )
        for block in value["blocks"]
        # Boş kaynakça ve ortak sınırlamalar başlığı okuyana bir şey söylemez.
        if not (block["kind"] == "bibliography" and not block.get("references"))
        and not (block["kind"] == "assumption" and block["title"] == "Sınırlamalar")
    ]
    preflight = value.get("preflight") or {}
    if preflight:
        parts = []
        for check in preflight.get("checks") or []:
            count = f": {check['count']}" if check["count"] else ""
            parts.append(["heading", check["title"] + count])
            if check.get("items"):
                parts.append(["list", list(check["items"])])
            else:
                parts.append(["text", check["empty"]])
        if preflight.get("refresh"):
            parts.append(["meta", refresh_line(preflight["refresh"])])
        out.append(dict(title="Rapor öncesi kontrol", parts=parts))
    out.append(
        dict(
            title="Sınırlamalar", parts=[["list", list(LIMITS)], ["meta", DETAIL_NOTE]]
        )
    )
    return out


def intro(value):
    """Başlığın altındaki satırlar: raporun türü ve varsa güncellik uyarısı."""
    note = str(value["spec"]["protocol_note"])
    # Aynı cümle kendi bölümünde de varsa başlıkta yinelenmez.
    out = [] if any(b.get("text") == note for b in value["blocks"]) else [note]
    if value.get("stale"):
        out.append(
            "Bazı kayıtlar tablonun eski hâline ait. Ayrıntısı “Rapor öncesi "
            "kontrol” bölümünde."
        )
    return out
