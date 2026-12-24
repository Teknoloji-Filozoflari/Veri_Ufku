"""Workflow steps and results in plain words; ids stay in the technical record."""

from veri_ufku.operations.labels import operation_label
from veri_ufku.ui.lifecycle import short_date

KINDS = {
    "source": "Veri",
    "transform": "Tablo işlemi",
    "quality": "Boş değer denetimi",
    "analysis": "Sütun özeti",
    "train": "Model eğitimi",
    "predict": "Tahmin",
    "export": "Dosyaya kaydetme",
}
IDS = {
    "source": "source",
    "transform": "rename",
    "quality": "quality",
    "analysis": "summary",
    "train": "fit",
    "predict": "predict",
    "export": "save",
}
STATUS = {
    "planned": "çalışmaya hazır",
    "completed": "tamam",
    "cached": "tamam (önceki hesap kullanıldı)",
    "ready_export": "tamam",
    "failed": "durdu",
    "blocked": "çalışmadı; önceki adım durdu",
}
RUNS = {
    "dry_run": "Ön kontrol tamam; bütün adımlar çalışmaya hazır.",
    "completed": "Akış tamamlandı.",
    "partial": "Akış yarıda kaldı; bazı adımlar durdu.",
    "canceled": "Akış durduruldu.",
}


def new_id(kind, taken):
    """Next free step id; the person never types one."""
    base = IDS[kind]
    n = 1
    while (base if n == 1 else f"{base}-{n}") in taken:
        n += 1
    return base if n == 1 else f"{base}-{n}"


def number(value):
    try:
        text = f"{float(value):.6g}"
    except (TypeError, ValueError):
        return "hesaplanamadı"
    return text.replace(".", ",")


def detail(node, columns, tables):
    p, kind = node["params"], node["kind"]
    name = lambda ident: columns.get(ident, "seçilen sütun")  # noqa: E731
    if kind == "source":
        return tables.get(p.get("version_id"), "Projedeki tablo")
    if kind == "transform":
        chosen = ", ".join(name(c) for c in p.get("columns", []))
        text = operation_label(dict(kind=p.get("kind"), parameters={}))
        new = p.get("parameters", {}).get("name")
        return text + (": " + chosen if chosen else "") + (f" → {new}" if new else "")
    if kind == "quality":
        return f"{name(p.get('column'))} sütununda boş değer arar" + (
            "; bulursa akışı durdurur" if p.get("fail_on_null") else ""
        )
    if kind == "analysis":
        return f"{name(p.get('column'))} sütununun ortalaması ve yayılımı"
    if kind == "train":
        return f"{name(p.get('feature'))} ile {name(p.get('target'))} tahmin etmeyi öğrenir"
    if kind == "predict":
        return "Modelin tahminini yeni sütun olarak ekler"
    return "Tabloyu Parquet dosyasına yazar"


def steps(nodes, columns, tables):
    names = {n["id"]: f"{i}. {KINDS[n['kind']]}" for i, n in enumerate(nodes, 1)}
    result = []
    for n in nodes:
        waits = [names[p] for p in n["after"] if p in names]
        result.append(
            dict(
                id=n["id"],
                kind=n["kind"],
                name=names[n["id"]],
                detail=detail(n, columns, tables),
                inputs=[e["node"] for e in n["inputs"].values()],
                after=list(n["after"]),
                waits="Önce bitmeli: " + ", ".join(waits) if waits else "",
            )
        )
    return result


def outcome(node):
    if node.get("error"):
        return node["error"]
    r = (node.get("value") or {}).get("report") or {}
    kind = node["kind"]
    if kind == "source" and "row_count" in r:
        return f"{r['row_count']} satır okundu"
    if kind == "transform" and "impact" in r:
        i = r["impact"]
        return f"{i['before_rows']} satır girdi, {i['after_rows']} satır çıktı"
    if kind == "quality" and "null_count" in r:
        return f"{r['null_count']} boş değer" if r["null_count"] else "boş değer yok"
    if kind == "analysis" and "numeric" in r:
        n = r["numeric"]
        return (
            f"ortalama {number(n.get('mean'))}, standart sapma {number(n.get('std'))}, "
            f"{r.get('used_n')} satır"
        )
    if kind == "train" and "fit_row_ids" in r:
        return f"{len(r['fit_row_ids'])} satırla öğrendi; bu bir sınav puanı değildir"
    if kind == "predict" and "predicted_n" in r:
        return f"{r['predicted_n']} satıra tahmin eklendi"
    if kind == "export" and "rows" in r:
        return f"{r['rows']} satır yazıldı"
    return STATUS.get(node["status"], "")


def run(value):
    if not value.get("status"):
        return {}
    order, cases = {}, {n["case"] for n in value["nodes"]}
    for n in (value.get("workflow_spec") or {}).get("nodes", []):
        order[n["id"]] = f"{len(order) + 1}. {KINDS[n['kind']]}"
    rows = []
    for n in value["nodes"]:
        name = order.get(n["node"], KINDS.get(n["kind"], "Adım"))
        if len(cases) > 1:
            name += f" ({n['case']})"
        text = outcome(n)
        state = STATUS.get(n["status"], "")
        rows.append([name, text if text == state or not state else f"{state}: {text}"])
    written = [r for r in value.get("export_receipts", []) if r.get("path")]
    return dict(
        headline=RUNS.get(value["status"], "Akış bitti."),
        rows=rows,
        notes=["Yazılan dosya: " + r["path"] for r in written],
    )


def saved_label(value):
    text = RUNS.get(value.get("status"), "Akış").split(";")[0].rstrip(".")
    created = value.get("created_at") or ""
    return text + (" · " + short_date(created) if created else "")
