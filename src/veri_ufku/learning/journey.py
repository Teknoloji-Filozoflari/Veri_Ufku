"""Öğren bölümünün yapısı: yedi adımlık Veri Yolculuğu.

Her adımın kısa bir "başlangıç yolu" (sıralı, 4-6 konu) ve adımın altındaki
tüm konuların gruplanmış listesi vardır. Konu içerikleri `taxonomy.STAGES`
içinde tek bir yerde durur; burada yalnızca hangi grubun hangi adıma ait
olduğu ve yeni başlayan için okuma sırası tanımlanır.
"""

from veri_ufku.learning.taxonomy import STAGES, learning_tree

# (anahtar, numara, ad, soru, ton, başlangıç yolu[(makale, neden okunur)])
STEPS = (
    (
        "veri",
        1,
        "Aktar",
        "Veri nereden geliyor?",
        "cyan",
        (
            ("data", "Veri nedir, hangi türleri vardır?"),
            ("rows-columns", "Bir satır neyi anlatır, bir sütun neyi?"),
            ("data-types", "Sayı, metin, tarih: türü neden önemli?"),
            ("import-csv", "CSV dosyasını doğru okutmak için neye bakılır?"),
        ),
    ),
    (
        "incele",
        2,
        "İlk bakış",
        "Elimde ne var?",
        "cyan",
        (
            ("dataset-profile", "İlk bakışta ekranda ne görürsün?"),
            ("column-role", "Kimlik mi, ölçüm mü, kategori mi?"),
            ("mean-median", "İki tipik değer: ortalama ve medyan"),
            ("profile-quantile", "Yüzdelik ve çeyrekler"),
            ("profile-std", "Değerler ne kadar dağınık?"),
            ("notebook", "Gördüklerini Defterim'e not al"),
        ),
    ),
    (
        "hazirla",
        3,
        "Temizle",
        "Neyi düzeltmeliyim?",
        "violet",
        (
            ("missing", "Eksik değerle ne yapılır?"),
            ("missing-mechanism", "Eksiklik neden oluştu?"),
            ("duplicates", "Tekrar eden kayıt gerçekten hata mı?"),
            ("outliers", "Aykırı değeri silmeden önce"),
            ("operation-preview", "Uygulamadan önce önizle"),
            ("operation-history", "Geri al, yeniden dene"),
        ),
    ),
    (
        "gorsellestir",
        4,
        "Keşfet",
        "Desen var mı?",
        "warm",
        (
            ("chart-histogram", "Bir ölçüm nasıl dağılıyor?"),
            ("chart-box", "Medyan ve yayılım tek bakışta"),
            ("chart-bar", "Kategorileri karşılaştır"),
            ("chart-line", "Zaman içinde değişim"),
            ("chart-scatter", "İki ölçüm birlikte değişiyor mu?"),
            ("correlation", "Korelasyon ne anlatır, ne anlatmaz?"),
        ),
    ),
    (
        "istatistik",
        5,
        "Analiz",
        "Gördüğüm gerçek mi?",
        "violet",
        (
            ("sample", "Örneklemden topluluğa"),
            ("statistics", "Soruyu seç, yöntem ondan gelsin"),
            ("statistics-pvalue", "p değeri ne demek, ne demek değil?"),
            ("statistics-effect", "Fark ne kadar büyük?"),
            ("statistics-ci", "Belirsizliği güven aralığıyla oku"),
            ("statistics-observational", "İlişki neden demek değildir"),
        ),
    ),
    (
        "model",
        6,
        "Model",
        "Tahmin edebilir miyim?",
        "mint",
        (
            ("prediction", "Tahmin nedir, nasıl denenir?"),
            ("model-features", "Özellik ve hedef"),
            ("leakage", "Fazla iyi görünen sonuçtan şüphelen"),
            ("model-validation", "Modeli yeni kayıtlarda sına"),
            ("model-regression", "Bir sayıyı tahmin etmek"),
            ("model-classification", "Bir kategoriyi tahmin etmek"),
        ),
    ),
    (
        "raporla",
        7,
        "Sonuç",
        "Ne buldum?",
        "warm",
        (
            ("report", "Bulgularını rapora dönüştür"),
            ("scientific-report", "Bulgu, yorum ve sınırı ayır"),
            ("figure-readable", "Okunabilir grafik hazırla"),
            ("export", "Veriyi dışa aktar"),
        ),
    ),
)

# taxonomy.STAGES grup kimliği -> yolculuk adımı (1-7). Her grup tek adıma aittir.
GROUP_STEP = {
    "inventory": 2,
    "values": 2,
    "describe": 2,
    "notes": 2,
    "descriptive": 2,
    "advanced-import": 1,
    "contracts": 1,
    "definition": 1,
    "journey": 1,
    "arrays": 1,
    "types": 1,
    "structure": 1,
    "context": 1,
    "collection": 1,
    "cleaning-intro": 3,
    "clean": 3,
    "merge": 3,
    "transform": 3,
    "reduce": 3,
    "diagnostic": 3,
    "distribution": 4,
    "time": 4,
    "association": 4,
    "exploration": 4,
    "exploratory": 4,
    "analysis-intro": 5,
    "interpretation": 5,
    "tests": 5,
    "causal": 5,
    "survival": 5,
    "preparation": 6,
    "regression": 6,
    "classic-linear": 6,
    "deep-learning": 6,
    "neural": 6,
    "text": 6,
    "timeseries": 6,
    "clustering": 6,
    "anomaly": 6,
    "classification": 6,
    "validation": 6,
    "leakage": 6,
    "dimensions": 6,
    "model-families": 6,
    "model-search": 6,
    "model-uncertainty": 6,
    "predictive": 6,
    "prescriptive": 6,
    "model-explanation": 7,
    "outputs": 7,
    "lifecycle": 7,
    "followup": 7,
    "laboratory": 7,
    "batchmonitor": 7,
    "dag": 7,
    "reproducibility": 7,
}


def _short(text, limit=150):
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    cut = text[:limit].rsplit(" ", 1)[0].rstrip(",;:")
    return cut + "…"


def journey(articles, read=frozenset(), bookmarked=frozenset()):
    """Adım listesi: başlangıç yolu + gruplanmış tüm konular.

    `articles` kimlik -> makale (catalog.articles). Eksik bir kimlik sessizce
    atlanmaz; içerik bozuk demektir ve burada hata verir.
    """
    tree = learning_tree(
        [
            dict(id=k, title=a["title"], summary=_short(a["summary"]))
            for k, a in articles.items()
        ],
        include_empty=True,
    )
    groups = {}
    for stage in tree:
        for group in stage["groups"]:
            groups[group["id"]] = group
    steps = []
    for key, number, name, question, tone, path in STEPS:
        items = [
            dict(
                id=ident,
                title=articles[ident]["title"],
                hint=hint,
                read=ident in read,
                bookmarked=ident in bookmarked,
            )
            for ident, hint in path
        ]
        topics = [
            dict(group, topics=[dict(t, read=t["id"] in read) for t in group["topics"]])
            for gid, group in groups.items()
            if GROUP_STEP[gid] == number and group["topics"]
        ]
        steps.append(
            dict(
                key=key,
                number=number,
                name=name,
                question=question,
                tone=tone,
                path=items,
                readCount=sum(item["read"] for item in items),
                groups=topics,
                topicCount=sum(len(g["topics"]) for g in topics),
            )
        )
    return steps


def validate():
    """Test kancası: her grup bir adıma bağlı, yol kimlikleri tekrarsız."""
    group_ids = [g for _, _, groups in STAGES for g, _, _ in groups]
    assert set(group_ids) == set(GROUP_STEP), set(group_ids) ^ set(GROUP_STEP)
    path_ids = [i for *_, path in STEPS for i, _ in path]
    assert len(path_ids) == len(set(path_ids))
    return True
