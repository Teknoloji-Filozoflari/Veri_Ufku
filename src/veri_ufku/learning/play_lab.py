"""Öğren için etkileşimli mini laboratuvarlar: yapay, tohumlu ve yerel hesap.

Hiçbiri proje, kullanıcı verisi ya da ağ kullanmaz; aynı tohum aynı yapay
veriyi üretir. Qt'siz saf NumPy/SciPy işlevleridir.
"""

import numpy as np
from scipy import stats

MAX_K = 6
MAX_PERMUTATIONS = 5000


def _rng(seed):
    return np.random.default_rng(int(seed) & 0x7FFFFFFF)


# --- Regresyon doğrusunu sürükle ---------------------------------------------


def regression_data(seed, n=24):
    """Gerçek doğrusu (eğim, kesen) gizli, gürültülü bir serpme."""
    rng = _rng(seed)
    x = np.sort(rng.uniform(0, 10, n))
    slope = float(rng.uniform(0.6, 2.2))
    intercept = float(rng.uniform(1.0, 6.0))
    y = intercept + slope * x + rng.normal(0, 2.0, n)
    return dict(x=x.round(3).tolist(), y=y.round(3).tolist())


def regression_score(seed, slope, intercept):
    """Kullanıcının doğrusunu en küçük kareler doğrusuyla kıyaslar."""
    data = regression_data(seed)
    x = np.array(data["x"])
    y = np.array(data["y"])
    sse = float(np.sum((y - (intercept + slope * x)) ** 2))
    best_slope, best_intercept = np.polyfit(x, y, 1)
    best_sse = float(np.sum((y - (best_intercept + best_slope * x)) ** 2))
    total = float(np.sum((y - y.mean()) ** 2))
    return dict(
        sse=sse,
        best_sse=best_sse,
        best_slope=float(best_slope),
        best_intercept=float(best_intercept),
        # 1 = en iyi doğruyla aynı hata; büyüdükçe daha kötü.
        ratio=sse / best_sse if best_sse else 1.0,
        r2_user=1 - sse / total if total else 0.0,
        r2_best=1 - best_sse / total if total else 0.0,
    )


# --- k-means'i kendin oyna -----------------------------------------------------


def kmeans_data(seed, n_per_blob=30, blobs=3):
    """Birbirinden ayrık yapay öbekler; gerçek etiket gösterilmez."""
    rng = _rng(seed)
    centers = rng.uniform(1.5, 8.5, (blobs, 2))
    points = np.vstack([c + rng.normal(0, 0.8, (n_per_blob, 2)) for c in centers])
    order = rng.permutation(len(points))
    return dict(points=points[order].round(3).tolist())


def _centroids(raw):
    arr = np.array(raw, dtype=float).reshape(-1, 2)
    if not 1 <= len(arr) <= MAX_K:
        raise ValueError(f"1–{MAX_K} merkez gerekli")
    return arr


def kmeans_assign(seed, centroids):
    """Her noktayı en yakın merkeze atar; eşitlikte düşük indeks."""
    points = np.array(kmeans_data(seed)["points"])
    centers = _centroids(centroids)
    distance = np.linalg.norm(points[:, None, :] - centers[None, :, :], axis=2)
    labels = distance.argmin(axis=1)
    inertia = float(np.sum(distance[np.arange(len(points)), labels] ** 2))
    return dict(labels=labels.tolist(), inertia=inertia)


def kmeans_update(seed, centroids):
    """Merkezleri atanan noktaların ortalamasına taşır; boş öbek yerinde kalır."""
    points = np.array(kmeans_data(seed)["points"])
    centers = _centroids(centroids)
    labels = np.array(kmeans_assign(seed, centers.tolist())["labels"])
    moved = centers.copy()
    empty = []
    for index in range(len(centers)):
        members = points[labels == index]
        if len(members):
            moved[index] = members.mean(axis=0)
        else:
            empty.append(index)
    shift = float(np.linalg.norm(moved - centers, axis=1).max())
    after = kmeans_assign(seed, moved.tolist())
    return dict(
        centroids=moved.tolist(),
        shift=shift,
        converged=shift < 1e-6,
        empty=empty,
        inertia=after["inertia"],
        labels=after["labels"],
    )


# --- p değeri simülasyonu ------------------------------------------------------


def _groups(rng, n, effect):
    return rng.normal(0, 1, n), rng.normal(effect, 1, n)


def pvalue_study(seed, n, effect, permutations=2000):
    """Tek çalışma: gözlenen fark ve 'etki yok' dünyasındaki permütasyon dağılımı."""
    n = int(n)
    if not 5 <= n <= 200:
        raise ValueError("Grup başına 5–200 gözlem")
    permutations = min(int(permutations), MAX_PERMUTATIONS)
    rng = _rng(seed)
    a, b = _groups(rng, n, float(effect))
    observed = float(b.mean() - a.mean())
    pooled = np.concatenate([a, b])
    shuffled = np.array([rng.permutation(pooled) for _ in range(permutations)])
    null = shuffled[:, n:].mean(axis=1) - shuffled[:, :n].mean(axis=1)
    p_value = float((np.sum(np.abs(null) >= abs(observed)) + 1) / (permutations + 1))
    counts, edges = np.histogram(null, bins=30)
    return dict(
        observed=observed,
        p_value=p_value,
        counts=counts.tolist(),
        edges=edges.round(4).tolist(),
        permutations=permutations,
        a=a.round(3).tolist(),
        b=b.round(3).tolist(),
    )


def pvalue_repeat(seed, n, effect, studies=500):
    """Aynı çalışmayı çok kez yinele: p<0,05 payı (etki 0 iken yanlış alarm oranı)."""
    n = int(n)
    if not 5 <= n <= 200:
        raise ValueError("Grup başına 5–200 gözlem")
    studies = min(int(studies), 2000)
    rng = _rng(seed)
    a = rng.normal(0, 1, (studies, n))
    b = rng.normal(float(effect), 1, (studies, n))
    p = stats.ttest_ind(a, b, axis=1, equal_var=False).pvalue
    counts, edges = np.histogram(p, bins=20, range=(0, 1))
    significant = float(np.mean(p < 0.05))
    return dict(
        share_significant=significant,
        counts=counts.tolist(),
        edges=edges.round(3).tolist(),
        studies=studies,
    )
