"""Readable recommendation trials and lists."""

import json
from datetime import UTC, datetime

from veri_ufku.ui.explanations import ratio

METHODS = {
    "popularity": "En çok seçilenler (popülerlik)",
    "content": "Benzer özellikli ürünler (içerik)",
    "factorization": "Benzer zevkler (ALS)",
    "ranker": "Listeyi sıralamayı öğren (LTR)",
}
REASONS = {
    "popularity": "Çok seçiliyor",
    "unknown_item_zero_popularity": "Yeni ürün, bilgi yok",
    "pairwise_query_score": "Özellikleri öne çıkarıyor",
    "unknown_user_popularity": "Yeni kişi; çok seçilen ürün",
    "unknown_user_item_zero_popularity": "Kişi de ürün de yeni",
    "latent_dot_product": "Benzer kişiler seçmiş",
    "content_cosine": "Seçtiklerine benziyor",
    "empty_content_profile_popularity": "Özelliği yok; çok seçilen ürün",
}
MEASURES = (
    ("precision", "Önerilerin tutma oranı (kesinlik)"),
    ("recall", "Yakalanan ürün oranı (duyarlılık)"),
    ("ndcg", "Sıralama kalitesi (NDCG)"),
    ("ap", "Üst sıralarda tutma (MAP)"),
)


def name(identity):
    try:
        return str(json.loads(identity)[1])
    except (ValueError, TypeError, IndexError, KeyError):
        return str(identity)


def mean(queries, key, measure):
    values = [q[key][measure] for q in queries if q[key][measure] is not None]
    return sum(values) / len(values) if values else None


def report(result):
    """Words and tables for a trial; empty until it is complete."""
    if result.get("schema") != "RecommendationRun/v1" or not result.get("queries"):
        return {}
    if result["status"] != "completed":
        return {}
    spec, queries = result["recommendation_spec"], result["queries"]
    count = spec["k"]
    mine, common = (
        mean(queries, "metrics", "recall"),
        mean(queries, "baseline", "recall"),
    )
    if mine is None:
        headline = "Deneme döneminde beğenilen ürün yok; başarı ölçülemedi."
    else:
        headline = f"İlk {count} öneri, sonradan seçilen ürünlerin {ratio(mine)} kadarını yakaladı."
        if spec["task"] != "popularity":
            headline += (
                " Herkese en çok seçilenleri önermek de aynı sonucu veriyor."
                if ratio(mine) == ratio(common)
                else f" Herkese en çok seçilenleri önermek {ratio(common)} yakalıyor."
            )
    cut = datetime.fromtimestamp(max(q["time"] for q in queries), UTC)
    notes = [
        "Bu bir geçmiş veri denemesidir; gerçek kişilere gösterildiğinde sonuç değişebilir."
    ]
    if any(q["unknown_user"] for q in queries):
        notes.append(
            f"{sum(q['unknown_user'] for q in queries)} kişi eski veride yoktu; onlara en çok seçilenler önerildi."
        )
    if result["metrics"]["cold_item_relevant"]:
        notes.append(
            f"Sonradan seçilen {result['metrics']['cold_item_relevant']} ürün eski veride olmadığı için önerilemedi."
        )
    if spec["seen_filter"] and result["metrics"]["seen_relevant"]:
        notes.append(
            "Kişinin daha önce seçtiği ürünler önerilmedi; yeniden seçtiyse kaçırılmış sayıldı."
        )
    if spec["candidates"] == "sampled":
        notes.append(
            "Ürünlerin bir kısmı denendi. Sonucu bütün ürünlerle yapılan denemeyle karşılaştırma."
        )
    tables = [
        dict(
            title="Ne kadar iyi?",
            headers=["Ölçü", "Bu yöntem", "En çok seçilenler"],
            rows=[
                [
                    label,
                    ratio(mean(queries, "metrics", key)),
                    ratio(mean(queries, "baseline", key)),
                ]
                for key, label in MEASURES
            ],
            weights=[3, 1, 1],
            left=1,
        ),
        dict(
            title="Kişi kişi öneriler",
            headers=["Kişi", "Önerilen", "Sonradan seçtiği", "Tutan"],
            rows=[
                [
                    name(q["user"]),
                    ", ".join(name(r["item"]) for r in q["recommendations"]) or "–",
                    ", ".join(map(name, q["relevant_ids"])) or "–",
                    str(
                        len(
                            {r["item"] for r in q["recommendations"]}
                            & set(q["relevant_ids"])
                        )
                    ),
                ]
                for q in queries
            ],
            weights=[1, 3, 2, 1],
            left=3,
        ),
    ]
    return dict(
        headline=headline,
        rows=[
            ["Yöntem", METHODS[spec["task"]]],
            ["Denenen kişi", str(len({q["user"] for q in queries}))],
            [
                "Öğrenmede kullanılan satır",
                str(len(result["plan"]["membership"]["train"])),
            ],
            [
                "Deneme başlangıcı",
                cut.strftime("%d.%m.%Y")
                if spec["split"] == "temporal"
                else "Her kişinin son seçimi",
            ],
        ],
        notes=notes,
        tables=tables,
    )


def listing(prediction):
    """One finished list for a single person."""
    if prediction.get("schema") != "RecommendationList/v1":
        return {}
    found = prediction["recommendations"]
    return dict(
        title=f"{name(prediction['user'])} için öneriler",
        empty="" if found else "Bu kişiye önerilecek yeni ürün kalmadı.",
        headers=["Sıra", "Ürün", "Neden?"],
        rows=[
            [str(i + 1), name(r["item"]), REASONS.get(r["reason"], "–")]
            for i, r in enumerate(found)
        ],
        weights=[1, 3, 3],
        left=3,
    )
