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


# --- Karmaşıklık eğrisi: eksik ve aşırı öğrenme ----------------------------------

MAX_DEGREE = 12


def complexity_data(seed, n=36):
    """Gürültülü sinüs benzeri eğri; veri eğitim ve doğrulama olarak yarıya bölünür."""
    rng = _rng(seed)
    x = rng.uniform(0, 10, n)
    y = 3 * np.sin(x * 0.7 + rng.uniform(0, 1)) + 0.15 * x + rng.normal(0, 0.9, n)
    order = rng.permutation(n)
    train, valid = order[: n // 2], order[n // 2 :]
    return dict(
        train_x=x[train].round(3).tolist(),
        train_y=y[train].round(3).tolist(),
        valid_x=x[valid].round(3).tolist(),
        valid_y=y[valid].round(3).tolist(),
    )


def complexity_study(seed, degree):
    """Derece 1..12: eğitim ve doğrulama hatası eğrisi ile seçili derecenin uydurması."""
    degree = int(degree)
    if not 1 <= degree <= MAX_DEGREE:
        raise ValueError(f"Derece 1–{MAX_DEGREE} olmalı")
    data = complexity_data(seed)
    tx, ty = np.array(data["train_x"]), np.array(data["train_y"])
    vx, vy = np.array(data["valid_x"]), np.array(data["valid_y"])
    train_errors, valid_errors, models = [], [], {}
    for d in range(1, MAX_DEGREE + 1):
        model = np.polynomial.Polynomial.fit(tx, ty, d)
        models[d] = model
        train_errors.append(float(np.mean((ty - model(tx)) ** 2)))
        valid_errors.append(float(np.mean((vy - model(vx)) ** 2)))
    best = int(np.argmin(valid_errors)) + 1
    grid = np.linspace(0, 10, 120)
    curve = np.clip(models[degree](grid), -12, 12)
    return dict(
        degree=degree,
        best_degree=best,
        train_errors=train_errors,
        valid_errors=valid_errors,
        # Çizimde taşan hatalar kırpılır; gerçek değerler yukarıdadır.
        display_max=float(min(max(valid_errors), 4 * valid_errors[0])),
        grid=grid.round(3).tolist(),
        curve=curve.round(3).tolist(),
        train_error=train_errors[degree - 1],
        valid_error=valid_errors[degree - 1],
        points=data,
    )


# --- Kaç küme? Dirsek ve siluet ----------------------------------------------------

MAX_SWEEP_K = 8


def cluster_count_data(seed):
    """Gerçek küme sayısı (2–5) gizlidir; kullanıcı dirsek ve siluetten tahmin eder."""
    blobs = 2 + int(seed) % 4
    return dict(points=kmeans_data(seed, 30, blobs)["points"], hidden_blobs=blobs)


def cluster_count_study(seed, k):
    """k=1..8 için kümeleme içi kare toplamı (inertia) ve siluet; seçili k'nın etiketleri."""
    from sklearn.cluster import KMeans
    from sklearn.metrics import silhouette_score

    k = int(k)
    if not 1 <= k <= MAX_SWEEP_K:
        raise ValueError(f"k 1–{MAX_SWEEP_K} olmalı")
    data = cluster_count_data(seed)
    points = np.array(data["points"])
    inertia, silhouette, labels = [], [None], None
    for count in range(1, MAX_SWEEP_K + 1):
        model = KMeans(n_clusters=count, n_init=10, random_state=0).fit(points)
        inertia.append(float(model.inertia_))
        if count >= 2:
            silhouette.append(float(silhouette_score(points, model.labels_)))
        if count == k:
            labels = model.labels_.tolist()
    best = int(np.argmax(silhouette[1:])) + 2
    return dict(
        k=k,
        best_k=best,
        hidden_blobs=data["hidden_blobs"],
        inertia=inertia,
        silhouette=silhouette,
        labels=labels,
        points=data["points"],
    )


# --- Sinir ağını kendin eğit (yalnız NumPy; torch gerekmez) -----------------------

NN_SHAPES = ("moons", "circles", "xor")
MAX_HIDDEN = 16
MAX_EPOCHS = 600


def nn_data(seed, shape="moons", n=120):
    """İki sınıflı yapay 2B veri; sınıflar doğrusal olarak her zaman ayrılamaz."""
    if shape not in NN_SHAPES:
        raise ValueError("Şekil moons, circles ya da xor olmalı")
    rng = _rng(seed)
    half = n // 2
    if shape == "moons":
        t = rng.uniform(0, np.pi, half)
        a = np.column_stack([np.cos(t), np.sin(t)])
        b = np.column_stack([1 - np.cos(t), 0.4 - np.sin(t)])
        x = np.vstack([a, b]) + rng.normal(0, 0.12, (2 * half, 2))
    elif shape == "circles":
        t = rng.uniform(0, 2 * np.pi, (2, half))
        x = np.vstack(
            [
                0.5 * np.column_stack([np.cos(t[0]), np.sin(t[0])]),
                1.0 * np.column_stack([np.cos(t[1]), np.sin(t[1])]),
            ]
        ) + rng.normal(0, 0.08, (2 * half, 2))
    else:
        x = rng.uniform(-1, 1, (2 * half, 2))
    y = (
        (x[:, 0] * x[:, 1] > 0).astype(float)
        if shape == "xor"
        else np.r_[np.zeros(half), np.ones(half)]
    )
    x = (x - x.mean(axis=0)) / x.std(axis=0)
    return dict(points=x.round(3).tolist(), labels=y.astype(int).tolist())


def _sigmoid(z):
    return 1 / (1 + np.exp(-np.clip(z, -30, 30)))


def nn_train(seed, shape, hidden, epochs, lr, grid=24):
    """Düz gradyan inişi. hidden=0 lojistik regresyondur; >0 tek gizli katman (tanh).

    Kayıp ikili çapraz entropidir: y·log(a) + (1−y)·log(1−a). İkinci terim
    unutulursa model sınıf 0 örneklerini hiç cezalandırmaz.
    """
    hidden, epochs, lr = int(hidden), int(epochs), float(lr)
    if not 0 <= hidden <= MAX_HIDDEN:
        raise ValueError(f"Gizli birim 0–{MAX_HIDDEN} olmalı")
    if not 1 <= epochs <= MAX_EPOCHS:
        raise ValueError(f"Dönem sayısı 1–{MAX_EPOCHS} olmalı")
    if not 0 < lr <= 5:
        raise ValueError("Öğrenme hızı 0–5 arasında olmalı")
    data = nn_data(seed, shape)
    x, y = np.array(data["points"]), np.array(data["labels"], dtype=float)
    rng = _rng(seed + 17)
    n = len(x)

    def init(rows, cols):
        return rng.normal(0, 1 / np.sqrt(rows), (rows, cols))

    if hidden:
        w1, b1 = init(2, hidden), np.zeros(hidden)
        w2, b2 = init(hidden, 1), np.zeros(1)
    else:
        w2, b2 = init(2, 1), np.zeros(1)

    def forward(inputs):
        if hidden:
            h = np.tanh(inputs @ w1 + b1)
            return h, _sigmoid(h @ w2 + b2).ravel()
        return inputs, _sigmoid(inputs @ w2 + b2).ravel()

    def loss_of(prob):
        eps = 1e-9
        return float(
            -np.mean(y * np.log(prob + eps) + (1 - y) * np.log(1 - prob + eps))
        )

    losses = []
    for _ in range(epochs):
        h, prob = forward(x)
        losses.append(loss_of(prob))
        grad = ((prob - y) / n)[:, None]
        g_w2, g_b2 = h.T @ grad, grad.sum(axis=0)
        if hidden:
            back = (grad @ w2.T) * (1 - h**2)
            g_w1, g_b1 = x.T @ back, back.sum(axis=0)
            w1, b1 = w1 - lr * g_w1, b1 - lr * g_b1
        w2, b2 = w2 - lr * g_w2, b2 - lr * g_b2
    _, prob = forward(x)
    axis = np.linspace(-2.4, 2.4, int(grid))
    gx, gy = np.meshgrid(axis, axis)
    _, cell = forward(np.column_stack([gx.ravel(), gy.ravel()]))
    return dict(
        shape=shape,
        hidden=hidden,
        losses=[round(v, 5) for v in losses],
        final_loss=loss_of(prob),
        accuracy=float(np.mean((prob > 0.5) == (y > 0.5))),
        grid=axis.round(3).tolist(),
        surface=cell.reshape(len(axis), len(axis)).round(3).tolist(),
        points=data["points"],
        labels=data["labels"],
    )


# --- Z-skoru ve normal dağılım ---------------------------------------------------


def zscore_study(seed, mean, sd, value, n=200):
    """Bir değerin z-skoru, kendinden küçük pay ve örneklemin z-skorlarla standartlaşması."""
    mean, sd, value = float(mean), float(sd), float(value)
    if not sd > 0:
        raise ValueError("Standart sapma 0'dan büyük olmalı")
    z = (value - mean) / sd
    rng = _rng(seed)
    sample = rng.normal(mean, sd, int(n))
    scores = (sample - sample.mean()) / sample.std()
    grid = np.linspace(-4, 4, 161)
    return dict(
        z=z,
        below=float(stats.norm.cdf(z)),
        above=float(stats.norm.sf(z)),
        within_one=float(stats.norm.cdf(1) - stats.norm.cdf(-1)),
        within_two=float(stats.norm.cdf(2) - stats.norm.cdf(-2)),
        within_three=float(stats.norm.cdf(3) - stats.norm.cdf(-3)),
        grid=grid.round(3).tolist(),
        density=stats.norm.pdf(grid).round(5).tolist(),
        sample_share_within_two=float(np.mean(np.abs(scores) <= 2)),
        score_mean=float(scores.mean()),
        score_sd=float(scores.std()),
    )
