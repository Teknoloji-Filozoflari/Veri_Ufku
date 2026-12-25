"""Normality support for the core statistics path.

Shapiro-Wilk is reported as *supporting* evidence only. It never decides a
method on its own and no p-value is invented: every value comes from
scipy on the analysed rows.
"""

import math
import warnings

import numpy as np
from scipy import stats

SKEW_THRESHOLD = 0.5
MIN_SHAPIRO_N = 3
MAX_SHAPIRO_N = 5000
SUPPORT = (
    "Shapiro–Wilk yalnız destekleyici kanıttır; tek başına yöntem kararı "
    "verdirmez. Dağılım grafiği, örneklem büyüklüğü, uç değerler ve tasarım "
    "birlikte incelenmelidir."
)


def shape(values):
    """Adjusted Fisher-Pearson skewness (G1) and excess kurtosis (G2)."""
    data = np.asarray(values, dtype=float)
    n = int(data.size)
    if n < 3 or float(np.ptp(data)) == 0.0:
        return dict(
            n=n,
            skewness=None,
            kurtosis=None,
            method="Fisher-Pearson G1 / G2",
            limitation=(
                "En az 3 ve varyanslı gözlem gerekir; çarpıklık/basıklık hesaplanamadı."
            ),
        )
    skew = float(stats.skew(data, bias=False))
    kurt = float(stats.kurtosis(data, fisher=True, bias=False)) if n >= 4 else None
    return dict(
        n=n,
        skewness=skew if math.isfinite(skew) else None,
        kurtosis=kurt if kurt is not None and math.isfinite(kurt) else None,
        method="Fisher-Pearson G1 / G2",
        limitation="Örneklem katsayıları; dağılımın tamamını özetlemez.",
    )


def shapiro(values):
    """Real Shapiro-Wilk computation with an explicit status for every case."""
    data = np.asarray(values, dtype=float)
    n = int(data.size)
    if n < MIN_SHAPIRO_N:
        return dict(
            status="not_computed",
            reason=f"n={n}; Shapiro–Wilk için en az{MIN_SHAPIRO_N} gözlem gerekir.",
            n=n,
            statistic=None,
            p_value=None,
            method="Shapiro–Wilk (W)",
            support=SUPPORT,
        )
    if float(np.ptp(data)) == 0.0:
        return dict(
            status="not_computed",
            reason="Sabit ölçüm: varyans yok, normallik testi tanımsız.",
            n=n,
            statistic=None,
            p_value=None,
            method="Shapiro–Wilk (W)",
            support=SUPPORT,
        )
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        result = stats.shapiro(data)
    statistic, p_value = float(result.statistic), float(result.pvalue)
    if not math.isfinite(statistic) or not math.isfinite(p_value):
        return dict(
            status="not_computed",
            reason="Test istatistiği tanımsız; ölçüm ölçeğini inceleyin.",
            n=n,
            statistic=None,
            p_value=None,
            method="Shapiro–Wilk (W)",
            support=SUPPORT,
        )
    limitation = ""
    if n > MAX_SHAPIRO_N:
        limitation = (
            f"n={n} > {MAX_SHAPIRO_N}: p değeri yaklaşıktır, güvenilirlik düşer."
        )
    return dict(
        status="computed",
        reason="",
        n=n,
        statistic=statistic,
        p_value=p_value,
        method="Shapiro–Wilk (W)",
        support=SUPPORT,
        limitation=limitation,
    )


def center_choice(entries):
    """'Ortalama mı, medyan mı?' — çarpıklığa göre, kural açıkça yazılır."""
    usable = [
        (e.get("label"), e.get("skewness"))
        for e in entries
        if isinstance(e.get("skewness"), float)
    ]
    if not usable:
        return dict(
            recommendation="unknown",
            basis="skewness",
            threshold=SKEW_THRESHOLD,
            max_abs_skewness=None,
            driver="",
            rule="|G1| ≥ 0,5 ise medyan (robust) özet; altında ortalama özeti.",
            reason="Çarpıklık hesaplanamadı; ortalama/medyan önerisi üretilmedi.",
        )
    label, skew = max(usable, key=lambda item: abs(item[1]))
    skewed = abs(skew) >= SKEW_THRESHOLD
    return dict(
        recommendation="median" if skewed else "mean",
        basis="skewness",
        threshold=SKEW_THRESHOLD,
        max_abs_skewness=abs(skew),
        driver=label,
        rule="|G1| ≥ 0,5 ise medyan (robust) özet; altında ortalama özeti.",
        reason=(
            f"En çarpık grup {label}: G1={skew:.3f}. Eşik {SKEW_THRESHOLD}; "
            + (
                "dağılım çarpık olduğu için medyan/robust özet önerilir."
                if skewed
                else "dağılım orta/medyan uyumlu göründüğü için ortalama özeti "
                "önerilir."
            )
        ),
    )


def assess(values, label=""):
    """One group's shape + normality support block."""
    data = np.asarray(values, dtype=float)
    shaped = shape(data)
    return dict(
        label=label,
        n=shaped["n"],
        skewness=shaped["skewness"],
        kurtosis=shaped["kurtosis"],
        shape_method=shaped["method"],
        shapiro=shapiro(data),
    )
