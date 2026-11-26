"""Bootstrap confidence intervals for the core effect sizes (İ-04 sub-path).

Resampling respects the design: groups are resampled inside their own group,
paired rows are resampled together and contingency tables are resampled over
their cells. Every interval comes from the observed rows; nothing is imputed.
"""

import math

import numpy as np
from scipy import stats

MIN_VALID = 50


def bootstrap_effect(path, method, groups, arrays, confidence, resamples, seed):
    """Percentile bootstrap interval for the primary effect of the core path."""
    level = float(confidence)
    rng = np.random.default_rng(int(seed))
    values = []
    invalid = 0
    for _ in range(int(resamples)):
        value = _one(path, method, groups, arrays, rng)
        if value is None or not math.isfinite(value):
            invalid += 1
            continue
        values.append(value)
    if len(values) < MIN_VALID:
        return dict(
            status="unavailable",
            reason=(
                f"Yeterli geçerli önyükleme örneği yok ({len(values)}/{resamples}). "
                "Güven aralığı üretilmedi; uydurulmadı."
            ),
            method="percentile bootstrap",
            resamples=int(resamples),
            valid_resamples=len(values),
            seed=int(seed),
        )
    low, high = np.quantile(values, [(1 - level) / 2, 1 - (1 - level) / 2])
    if method == "fisher":
        low, high = math.exp(low), math.exp(high)
    return dict(
        status="available",
        reason="",
        method="percentile bootstrap",
        low=float(low),
        high=float(high),
        level=level,
        target=_target(method),
        resamples=int(resamples),
        valid_resamples=len(values),
        invalid_resamples=invalid,
        seed=int(seed),
        limitation=(
            "Önyükleme aralığı; analiz tasarımına bağlı, kenar düzeltmeli "
            "(BCa) değildir. Uç değer ve bağımlılık varsayımları aynı kalır."
        ),
    )


def _target(method):
    return {
        "welch_t": "ortalama farkı",
        "paired_t": "ortalama farkı (sonra−önce)",
        "mann_whitney": "sıra biserial korelasyonu",
        "wilcoxon": "eşleştirilmiş sıra biserial korelasyonu",
        "anova": "eta-kare",
        "welch_anova": "eta-kare",
        "kruskal": "epsilon-kare",
        "chi2": "Cramér V",
        "fisher": "odds oranı",
        "pearson": "Pearson r",
        "spearman": "Spearman rho",
    }.get(method, "etki")


def _one(path, method, groups, arrays, rng):
    if path == "categorical":
        table = _resample_table(arrays[0], rng)
        if table is None:
            return None
        if method == "fisher":
            return _log_odds(table)
        return _cramers_v(table)
    if path == "paired":
        a, b = _resample_pairs(groups[0], groups[1], rng)
    elif path == "numeric":
        a, b = _resample_pairs(arrays[0], arrays[1], rng)
    else:
        resampled = [g[rng.integers(0, len(g), len(g))] for g in groups]
        if method in ("welch_t", "paired_t"):
            return float(np.mean(resampled[0]) - np.mean(resampled[1]))
        if method == "mann_whitney":
            return _rank_biserial(resampled[0], resampled[1])
        if method == "wilcoxon":
            return _matched_rank_biserial(resampled[0], resampled[1])
        if method in ("anova", "welch_anova"):
            return _eta_squared(resampled)
        if method == "kruskal":
            return _epsilon_squared(resampled)
        return None
    if method in ("welch_t", "paired_t"):
        return float(np.mean(a) - np.mean(b))
    if method == "pearson":
        return _correlation(a, b, False)
    if method == "spearman":
        return _correlation(a, b, True)
    return None


def _resample_pairs(a, b, rng):
    index = rng.integers(0, len(a), len(a))
    return a[index], b[index]


def _resample_table(table, rng):
    total = int(table.sum())
    if total <= 0:
        return None
    flat = table.reshape(-1).astype(float)
    probability = flat / flat.sum()
    drawn = rng.multinomial(total, probability)
    return drawn.reshape(table.shape).astype(float)


def _rank_biserial(a, b):
    combined = np.concatenate([a, b])
    ranks = stats.rankdata(combined)
    n1, n2 = len(a), len(b)
    u = float(ranks[:n1].sum() - n1 * (n1 + 1) / 2)
    return 2 * u / (n1 * n2) - 1


def _matched_rank_biserial(a, b):
    diff = np.asarray(a, dtype=float) - np.asarray(b, dtype=float)
    active = diff[diff != 0]
    if not len(active):
        return None
    ranks = stats.rankdata(np.abs(active))
    return float(np.sum(ranks * np.sign(active)) / np.sum(ranks))


def _eta_squared(groups):
    stacked = np.concatenate(groups)
    if len(stacked) < 2:
        return None
    mean = float(np.mean(stacked))
    between = sum(len(g) * (float(np.mean(g)) - mean) ** 2 for g in groups)
    total = float(np.sum((stacked - mean) ** 2))
    if total <= 0:
        return None
    return between / total


def _epsilon_squared(groups):
    n = sum(len(g) for g in groups)
    k = len(groups)
    if n <= k:
        return None
    statistic = float(stats.kruskal(*groups).statistic)
    if not math.isfinite(statistic):
        return None
    return max(0.0, (statistic - k + 1) / (n - k))


def _cramers_v(table):
    total = float(table.sum())
    if total <= 0:
        return None
    row = table.sum(axis=1, keepdims=True)
    column = table.sum(axis=0, keepdims=True)
    expected = row @ column / total
    if np.any(expected <= 0):
        return None
    chi2 = float(np.sum((table - expected) ** 2 / expected))
    freedom = min(table.shape[0] - 1, table.shape[1] - 1)
    if freedom <= 0:
        return None
    return math.sqrt(chi2 / (total * freedom))


def _log_odds(table):
    if table.shape != (2, 2):
        return None
    a, b = float(table[0, 0]), float(table[0, 1])
    c, d = float(table[1, 0]), float(table[1, 1])
    if min(a, b, c, d) <= 0:
        return None
    return math.log((a * d) / (b * c))


def _correlation(a, b, rank):
    if len(a) < 3 or float(np.ptp(a)) == 0 or float(np.ptp(b)) == 0:
        return None
    value = (
        float(stats.spearmanr(a, b).statistic)
        if rank
        else float(np.corrcoef(a, b)[0, 1])
    )
    return value if math.isfinite(value) else None
