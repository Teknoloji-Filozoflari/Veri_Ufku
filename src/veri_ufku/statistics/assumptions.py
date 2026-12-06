"""Varsayım denetimi: seçili yöntemin önkoşullarını kartlar halinde sunar.

Her kart gerçek hesaplamadan gelir (Shapiro, Levene, IQR, beklenen frekans);
"tutmazsa ne yap" metni sabit rehberdir, otomatik yöntem değiştirmez. Öneri
yalnız bir sonraki adımı gösterir, sonucu kendiliğinden değiştirmez.
"""

import math
import warnings

import numpy as np
from scipy import stats

ALPHA = 0.05
LARGE_N = 30
QQ_POINTS = 60
RANK_METHODS = frozenset({"mann_whitney", "wilcoxon", "kruskal", "spearman"})
GROUPED = frozenset({"welch_t", "mann_whitney", "anova", "welch_anova", "kruskal"})
ALTERNATIVE = {
    "welch_t": ("mann_whitney", "Mann–Whitney U"),
    "anova": ("kruskal", "Kruskal–Wallis"),
    "welch_anova": ("kruskal", "Kruskal–Wallis"),
    "paired_t": ("wilcoxon", "Wilcoxon işaretli sıralar"),
    "pearson": ("spearman", "Spearman sıra korelasyonu"),
}


def _card(key, title, status, detail, if_violated):
    return dict(
        key=key, title=title, status=status, detail=detail, if_violated=if_violated
    )


def qq_points(values, label):
    """Q-Q noktaları: kuramsal normal kantiller ile sıralı gözlemler (≤60 nokta)."""
    data = np.asarray(values, dtype=float)
    if data.size < 3 or float(np.ptp(data)) == 0.0:
        return dict(label=label, points=[])
    (theory, sample), (slope, intercept, _) = stats.probplot(data, dist="norm")
    keep = np.unique(np.linspace(0, data.size - 1, min(QQ_POINTS, data.size)).round())
    keep = keep.astype(int)
    return dict(
        label=label,
        points=[[float(theory[i]), float(sample[i])] for i in keep],
        slope=float(slope),
        intercept=float(intercept),
    )


def _outliers(groups, labels):
    rows = []
    for label, group in zip(labels, groups):
        data = np.asarray(group, dtype=float)
        q1, q3 = np.quantile(data, [0.25, 0.75])
        spread = q3 - q1
        count = int(np.sum((data < q1 - 1.5 * spread) | (data > q3 + 1.5 * spread)))
        if count:
            rows.append(f"{label}: {count}")
    return rows


def _levene(groups):
    if len(groups) < 2 or any(np.ptp(g) == 0 for g in groups):
        return None
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        result = stats.levene(*groups, center="median")
    p = float(result.pvalue)
    return p if math.isfinite(p) else None


def numeric_checks(method, path, groups, labels, entries, independent):
    series = (
        [np.asarray(groups[0], dtype=float) - np.asarray(groups[1], dtype=float)]
        if path == "paired"
        else [np.asarray(g, dtype=float) for g in groups]
    )
    names = ["Fark (sonra−önce)"] if path == "paired" else list(labels)
    if path == "paired":
        entries = [
            dict(label=names[0], shapiro=_shapiro_of(series[0]), n=len(series[0]))
        ]
    cards, warned = [], False

    smallest = min(len(g) for g in series)
    if smallest >= LARGE_N:
        cards.append(
            _card(
                "size",
                "Örneklem büyüklüğü",
                "ok",
                f"En küçük grupta {smallest} gözlem var.",
                "",
            )
        )
    else:
        cards.append(
            _card(
                "size",
                "Örneklem büyüklüğü",
                "warn",
                f"En küçük grupta yalnız {smallest} gözlem var; sonuç dağılım varsayımlarına daha duyarlıdır.",
                "Mümkünse daha çok gözlem topla; yoksa sıra tabanlı bir yöntemi de dene ve iki sonucu birlikte yorumla.",
            )
        )

    if method in RANK_METHODS:
        cards.append(
            _card(
                "normality",
                "Normal dağılım",
                "na",
                "Bu yöntem sıralara dayanır; normal dağılım şartı aramaz.",
                "",
            )
        )
    else:
        bad = []
        for entry in entries:
            s = entry.get("shapiro") or {}
            if (
                s.get("status") == "computed"
                and s.get("p_value") is not None
                and s["p_value"] < ALPHA
            ):
                bad.append(f"{entry['label']} (p={s['p_value']:.3f})")
        if not bad:
            cards.append(
                _card(
                    "normality",
                    "Normal dağılım",
                    "ok",
                    "Shapiro–Wilk hiçbir grupta belirgin sapma göstermedi (yalnız destekleyici kanıt).",
                    "",
                )
            )
        else:
            warned = True
            soften = (
                " Örneklem büyük olduğu için ortalamalar yine de güvenilir olabilir."
                if smallest >= LARGE_N
                else ""
            )
            cards.append(
                _card(
                    "normality",
                    "Normal dağılım",
                    "warn",
                    "Normalden sapma işareti: " + ", ".join(bad) + "." + soften,
                    "Q-Q grafiğine bak. Sapma belirginse sıra tabanlı karşılığını dene.",
                )
            )

    if method in GROUPED and len(series) >= 2:
        p = _levene(series)
        if p is None:
            cards.append(
                _card(
                    "variance",
                    "Eşit varyans",
                    "na",
                    "Levene testi hesaplanamadı (sabit ölçüm olabilir).",
                    "",
                )
            )
        elif p >= ALPHA:
            cards.append(
                _card(
                    "variance",
                    "Eşit varyans",
                    "ok",
                    f"Levene (Brown–Forsythe) p={p:.3f}: grup yayılımları benzer.",
                    "",
                )
            )
        else:
            fine = method in ("welch_t", "welch_anova")
            if not fine:
                warned = True
            cards.append(
                _card(
                    "variance",
                    "Eşit varyans",
                    "ok" if fine else "warn",
                    f"Levene p={p:.3f}: grupların yayılımı farklı."
                    + (" Seçtiğin Welch yöntemi eşit varyans istemez." if fine else ""),
                    "Welch ANOVA / Welch t kullan; eşit varyans gerektirmez.",
                )
            )

    outliers = _outliers(series, names)
    if outliers:
        cards.append(
            _card(
                "outliers",
                "Uç değerler",
                "warn",
                "1,5×IQR dışında gözlem var: " + "; ".join(outliers) + ".",
                "Veri girişi hatası mı bak (Temizle). Gerçekse sıra tabanlı bir yöntem uç değerlere daha dayanıklıdır.",
            )
        )
    else:
        cards.append(
            _card(
                "outliers",
                "Uç değerler",
                "ok",
                "1,5×IQR kuralına göre uç değer yok.",
                "",
            )
        )

    cards.append(_independence(independent))
    return cards, warned, [qq_points(g, n) for g, n in zip(series, names)]


def _shapiro_of(values):
    from veri_ufku.statistics.normality import shapiro

    return shapiro(values)


def _independence(independent):
    if independent:
        return _card(
            "independence",
            "Bağımsız gözlemler",
            "ok",
            "Her satırın ayrı bir kayıt olduğunu sen onayladın. Bunu veri göstermez, tasarım belirler.",
            "",
        )
    return _card(
        "independence",
        "Bağımsız gözlemler",
        "warn",
        "Satırların bağımsızlığı onaylanmadı.",
        "Aynı kişi/şey tekrar ölçüldüyse eşli yöntem ya da karma model gerekir.",
    )


def table_checks(method, table, independent):
    expected = stats.contingency.expected_freq(table)
    small = int(np.sum(expected < 5))
    total = int(expected.size)
    if method == "fisher":
        first = _card(
            "expected",
            "Beklenen hücre sayıları",
            "na",
            "Fisher exact küçük hücrelerde de geçerlidir.",
            "",
        )
        warned = False
    elif small == 0:
        first = _card(
            "expected",
            "Beklenen hücre sayıları",
            "ok",
            "Tüm beklenen hücre sayıları en az 5.",
            "",
        )
        warned = False
    else:
        warned = True
        first = _card(
            "expected",
            "Beklenen hücre sayıları",
            "warn",
            f"{total} hücreden {small} tanesinde beklenen sayı 5'ten küçük.",
            "2×2 tabloda Fisher exact kullan; büyük tabloda kategorileri birleştir.",
        )
    return [first, _independence(independent)], warned, []


def recommendation(method, warned, cards):
    if not warned:
        return dict(
            status="ok",
            text="Önemli bir varsayım ihlali görünmüyor; seçtiğin yöntemle devam edebilirsin.",
            method="",
        )
    keys = {c["key"] for c in cards if c["status"] == "warn"}
    if "variance" in keys and method == "anova":
        return dict(
            status="switch",
            text="Varyanslar eşit değil: Welch ANOVA daha güvenli.",
            method="welch_anova",
        )
    if "expected" in keys:
        return dict(
            status="switch",
            text="Beklenen sayılar küçük: 2×2 tabloda Fisher exact, büyük tabloda kategori birleştirme düşün.",
            method="fisher",
        )
    if keys & {"normality", "outliers"} and method in ALTERNATIVE:
        key, label = ALTERNATIVE[method]
        return dict(
            status="switch",
            text=f"Dağılım ya da uç değer kaygısı var: {label} yöntemini de dene; iki sonuç uyuşuyorsa sonuca daha çok güvenebilirsin.",
            method=key,
        )
    return dict(
        status="caution",
        text="Uyarıları sonuç yorumunda açıkça yaz; gerekirse daha çok veri topla.",
        method="",
    )


def assumption_check(spec, groups, labels, entries, table=None):
    method = spec.method
    if spec.path == "categorical":
        cards, warned, qq = table_checks(method, table, spec.independent)
    else:
        cards, warned, qq = numeric_checks(
            method, spec.path, groups, labels, entries, spec.independent
        )
    return dict(
        schema="AssumptionCheck/v1",
        method=method,
        cards=cards,
        qq=qq,
        recommendation=recommendation(method, warned, cards),
    )
