"""Readable basket, cohort, funnel and process results."""

import json
from datetime import datetime
from zoneinfo import ZoneInfo

from veri_ufku.ui.explanations import brief, ratio

METHODS = {
    "apriori": "Birlikte görülen ürünler (Apriori)",
    "fp_growth": "Birlikte görülen ürünler (FP-growth)",
    "cohort": "Kimler geri geliyor? (kohort)",
    "funnel": "Kaç kişi ilerliyor? (huni)",
    "process": "İşler hangi sırayla ilerliyor? (süreç)",
    "conformance": "Beklenen yola uyuluyor mu? (uyum)",
}
PERIODS = {"day": "gün", "week": "hafta", "month": "ay"}
SHOWN = 30


def name(identity):
    """Stored identities are JSON ["type", value]; people read the value."""
    try:
        return str(json.loads(identity)[1])
    except (ValueError, TypeError, IndexError, KeyError):
        return str(identity)


def number(value):
    return f"{value:,}".replace(",", ".")


def basket(found, spec):
    rules = sorted(found["rules"], key=lambda r: (-r["lift"], -r["support"]))
    groups = sorted(
        (g for g in found["itemsets"] if len(g["items"]) > 1),
        key=lambda g: (-g["count"], len(g["items"])),
    )
    singles = sorted(
        (g for g in found["itemsets"] if len(g["items"]) == 1),
        key=lambda g: -g["count"],
    )
    total = found["transaction_total"]
    if rules:
        best = rules[0]
        left, right = (
            " ve ".join(map(name, best["antecedent"])),
            " ve ".join(map(name, best["consequent"])),
        )
        headline = (
            f"En güçlü birliktelik: “{left}” alanların {ratio(best['confidence'])} "
            f"kadarı aynı sepete “{right}” eklemiş."
        )
    else:
        headline = "Bu oranlarla birlikte görülen ürün bulunmadı. Oranları düşürüp yeniden dene."
    tables = []
    if rules:
        tables.append(
            dict(
                title="Birliktelikler",
                headers=[
                    "Sepette bu varsa",
                    "Bu da var",
                    "Ne sıklıkla?",
                    "Kaç sepette?",
                    "Beklenenin kaç katı?",
                ],
                rows=[
                    [
                        ", ".join(map(name, r["antecedent"])),
                        ", ".join(map(name, r["consequent"])),
                        ratio(r["confidence"]),
                        number(r["count"]),
                        brief(r["lift"]),
                    ]
                    for r in rules[:SHOWN]
                ],
                weights=[2, 2, 1, 1, 1],
                left=2,
            )
        )
    tables.append(
        dict(
            title="En sık görülen gruplar" if groups else "En sık görülen ürünler",
            headers=["Ürünler" if groups else "Ürün", "Kaç sepette?", "Oran"],
            rows=[
                [
                    ", ".join(map(name, g["items"])),
                    number(g["count"]),
                    ratio(g["support"]),
                ]
                for g in (groups or singles)[:SHOWN]
            ],
            weights=[3, 1, 1],
            left=1,
        )
    )
    notes = [
        "Katı 1’den büyükse ürünler beklenenden çok, 1’den küçükse az birlikte görülüyor. Birlikte görülmek, birinin ötekini sattırdığı anlamına gelmez."
    ]
    if found.get("duplicate_rows"):
        notes.append(
            f"Aynı sepette tekrar eden {number(found['duplicate_rows'])} satır bir kez sayıldı."
        )
    if len(rules) > SHOWN:
        notes.append(
            f"{number(len(rules))} birliktelikten en güçlü {SHOWN} tanesi gösteriliyor."
        )
    return dict(
        headline=headline,
        rows=[
            ["Sepet sayısı", number(total)],
            ["Farklı ürün", number(found["distinct_items"])],
            ["Bulunan birliktelik", number(len(rules))],
        ],
        notes=notes,
        tables=tables,
    )


def cohort(found, spec):
    zone = ZoneInfo(spec["timezone"])
    unit = PERIODS[spec["period"]]
    people = found["unit"] == "person"
    groups = {}
    for cell in found["cells"]:
        groups.setdefault(cell["cohort"], []).append(cell)
    width = min(12, max((len(c) for c in groups.values()), default=0))
    rows, firsts = [], []
    for start, cells in sorted(groups.items()):
        day = datetime.fromisoformat(start).astimezone(zone)
        rows.append(
            [
                day.strftime("%m.%Y" if spec["period"] == "month" else "%d.%m.%Y"),
                number(cells[0]["cohort_people"]),
                *[
                    ("–" if c["retention"] is None else ratio(c["retention"]))
                    for c in cells[:width]
                ],
                *[""] * (width - len(cells[:width])),
            ]
        )
        if len(cells) > 1 and cells[1]["retention"] is not None:
            firsts.append((cells[1]["observed_count"], cells[1]["denominator"]))
    back, base = sum(a for a, _ in firsts), sum(b for _, b in firsts)
    who = "kişilerin" if people else "olayların"
    headline = (
        f"Bir sonraki {unit} geri gelen {who} oranı {ratio(back / base)}."
        if base
        else f"Geri gelme oranı için en az iki tamamlanmış {unit} gerekiyor."
    )
    notes = [
        f"Her satır aynı {unit} başlayan kişileri, her sütun aradan geçen süreyi gösterir. Çizgi, o {unit} henüz bitmediği için hesaplanmadı demektir."
    ]
    if found["excluded_entities_without_start"]:
        notes.append(
            f"Başlangıç olayı olmayan {number(len(found['excluded_entities_without_start']))} kişi hesaba katılmadı."
        )
    if max((len(c) for c in groups.values()), default=0) > width:
        notes.append(f"İlk {width} dönem gösteriliyor.")
    return dict(
        headline=headline,
        rows=[["Başlangıç grubu sayısı", number(len(groups))]],
        notes=notes,
        tables=[
            dict(
                title="Geri gelme oranları",
                headers=["Başlangıç", "Kişi", *[f"{i}. {unit}" for i in range(width)]],
                rows=rows,
                weights=[2, 1, *[1] * width],
                left=1,
            )
        ],
    )


def funnel(found, spec):
    stages = found["stages"]
    total = found["denominator"]
    whole = "kişi" if found["unit"] == "person" else "deneme"
    if total:
        drops = [
            (a["count"] - b["count"], a["activity"], b["activity"])
            for a, b in zip(stages, stages[1:])
        ]
        lost, before, after = max(drops)
        headline = (
            f"Başlayan {number(total)} {whole} içinde sona ulaşanların oranı {ratio(stages[-1]['fraction'])}."
            + (
                f" En çok kayıp “{before}” ile “{after}” arasında: {number(lost)} {whole}."
                if lost
                else ""
            )
        )
    else:
        headline = "Süresi dolmuş bir deneme yok; oran hesaplanmadı. Adımlar arasındaki süreyi kısalt."
    return dict(
        headline=headline,
        rows=[],
        notes=[
            f"Süresi henüz dolmamış {number(found['censored_attempts'])} {whole} orana katılmadı."
        ]
        if found["censored_attempts"]
        else [],
        tables=[
            dict(
                title="Adımlar",
                headers=["Adım", "Ulaşan", "Başlayana göre", "Önceki adıma göre"],
                rows=[
                    [
                        s["activity"],
                        number(s["count"]),
                        "–" if s["fraction"] is None else ratio(s["fraction"]),
                        "–"
                        if i == 0 or not stages[i - 1]["count"]
                        else ratio(s["count"] / stages[i - 1]["count"]),
                    ]
                    for i, s in enumerate(stages)
                ],
                weights=[2, 1, 1, 1],
                left=1,
            )
        ],
    )


def broken(violation):
    if violation["kind"] == "start":
        return f"“{violation['activity']}” ile başlamış"
    if violation["kind"] == "end":
        return f"“{violation['activity']}” ile bitmiş"
    return f"{violation['source']} → {violation['target']} beklenmiyordu"


def process(found, spec):
    traces = found["traces"]
    edges = sorted(found["edges"], key=lambda e: -e["count"])
    checked = spec["task"] == "conformance"
    routes = {}
    for trace in traces:
        key = " → ".join(trace["activities"])
        routes[key] = routes.get(key, 0) + 1
    common, count = max(routes.items(), key=lambda r: r[1])
    wrong = [t for t in traces if t["fitting"] is False]
    if checked:
        headline = (
            f"{number(len(traces))} işin {number(len(wrong))} tanesi beklenen yoldan ayrılmış."
            if wrong
            else "Beklenen yoldan ayrılan iş yok."
        )
    else:
        headline = f"En sık izlenen yol: {common} ({number(count)} iş)."
    tables = []
    if wrong:
        tables.append(
            dict(
                title="Beklenen yoldan ayrılanlar",
                headers=["İş", "Ne oldu?"],
                rows=[
                    [name(t["case"]), "; ".join(map(broken, t["violations"]))]
                    for t in wrong[:SHOWN]
                ],
                weights=[1, 3],
                left=2,
            )
        )
    tables += [
        dict(
            title="İzlenen yollar",
            headers=["Yol", "Kaç iş?"],
            rows=[
                [key, number(value)]
                for key, value in sorted(routes.items(), key=lambda r: -r[1])[:10]
            ],
            weights=[4, 1],
            left=1,
        ),
        dict(
            title="En sık geçişler",
            headers=["Önce", "Sonra", "Kaç kez?"],
            rows=[
                [e["source"], e["target"], number(e["count"])] for e in edges[:SHOWN]
            ],
            weights=[2, 2, 1],
            left=2,
        ),
    ]
    rows = [["İş sayısı", number(len(traces))]]
    if checked:
        rows.append(["Beklenen yola uyan", number(found["fitting_complete"])])
    notes = []
    if found["incomplete_traces"]:
        notes.append(
            f"{number(found['incomplete_traces'])} işin bitip bitmediği bilinmiyor"
            + ("; bunlar uyuyor sayılmadı." if checked else ".")
        )
    return dict(headline=headline, rows=rows, notes=notes, tables=tables)


def report(result):
    """Words and tables for a pattern run; empty until a run is complete."""
    if result.get("schema") != "PatternRun/v1" or not result.get("analysis"):
        return {}
    spec, found = result["pattern_spec"], result["analysis"]
    make = dict(cohort=cohort, funnel=funnel, process=process, conformance=process)
    value = make.get(spec["task"], basket)(found, spec)
    value["rows"] = [["Analiz", METHODS[spec["task"]]], *value["rows"]]
    if spec["task"] not in ("apriori", "fp_growth"):
        zone = ZoneInfo(spec["timezone"])
        first, last = (
            datetime.fromtimestamp(spec[k] - shift, zone).strftime("%d.%m.%Y")
            for k, shift in (("observation_start", 0), ("observation_end", 1))
        )
        value["rows"].append(["Tarih aralığı", f"{first} – {last}"])
    return value
