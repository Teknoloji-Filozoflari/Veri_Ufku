"""İleri analizler: ölçek güvenilirliği, faktör analizi, meta-analiz, uydurma,
kontrol grafikleri ve mevsimsel ayrıştırma.

Salt okunur; veri sürümünü değiştirmez. Her sonuç düz Türkçe özet, tablolar ve
çizim belirtimi (`panels`) taşır; yorum sınırı (`caution`) her zaman yazılır.
"""

import math

import numpy as np
import polars as pl
from scipy import optimize, stats

from veri_ufku.addons.lazy import require
from veri_ufku.analytics.contracts import ViewSpec
from veri_ufku.analytics.dataset import checked, filtered
from veri_ufku.storage.project_model import ProjectError

KINDS = (
    "reliability",
    "factor",
    "meta",
    "curve",
    "distribution",
    "control",
    "decompose",
    "bayes",
    "cfa",
    "diagnose",
)
MAX_ROWS = 200_000
MAX_POINTS = 400
CURVES = ("linear", "quadratic", "exponential", "power", "logistic")
DISTRIBUTIONS = {
    "normal": ("Normal", stats.norm),
    "lognormal": ("Log-normal", stats.lognorm),
    "exponential": ("Üstel", stats.expon),
    "gamma": ("Gamma", stats.gamma),
    "weibull": ("Weibull", stats.weibull_min),
}


def validate(parameters, columns):
    ids = {c["id"] for c in columns}
    kind = parameters.get("kind")
    if kind not in KINDS:
        raise ProjectError("İleri analiz türü geçersiz.")
    chosen = parameters.get("columns")
    if (
        not isinstance(chosen, list)
        or not 1 <= len(chosen) <= 64
        or any(c not in ids for c in chosen)
        or len(set(chosen)) != len(chosen)
    ):
        raise ProjectError("Sütun seçimi geçersiz.")
    options = parameters.get("options", {})
    if not isinstance(options, dict) or len(options) > 8:
        raise ProjectError("Seçenekler geçersiz.")
    need = dict(
        reliability=(2, 64),
        factor=(3, 64),
        meta=(2, 2),
        curve=(2, 2),
        distribution=(1, 1),
        control=(1, 1),
        decompose=(1, 1),
        bayes=(2, 2),
        cfa=(4, 64),
        diagnose=(1, 1),
    )[kind]
    if not need[0] <= len(chosen) <= need[1]:
        raise ProjectError(f"Bu analiz için {need[0]}–{need[1]} sütun seçin.")


def numeric_matrix(request, view, column_ids, control):
    """Seçili sütunlar için tam gözlemli (liste bazında) sayısal matris."""
    query, schema, names = filtered(request, view)
    ordered = [names[c] for c in column_ids]
    population = query.select(pl.len()).collect(engine="streaming").item()
    frame = query.select(ordered).head(MAX_ROWS).collect(engine="streaming")
    control.check()
    for name in ordered:
        if not (schema[name].is_numeric() or schema[name] == pl.Boolean):
            raise ProjectError(f"'{name}' sayısal değil; yalnız sayısal sütun seçin.")
    data = np.column_stack(
        [frame[name].cast(pl.Float64, strict=False).to_numpy() for name in ordered]
    )
    keep = np.isfinite(data).all(axis=1)
    return (
        ordered,
        data[keep],
        dict(
            population_n=int(population),
            loaded_n=int(frame.height),
            used_n=int(keep.sum()),
        ),
    )


def group_matrix(request, view, column_ids, control):
    """Ölçüm sütunu + iki düzeyli grup sütunu: (ölçüm dizisi, etiket dizisi)."""
    query, schema, names = filtered(request, view)
    value_name, group_name = (names[c] for c in column_ids)
    population = query.select(pl.len()).collect(engine="streaming").item()
    frame = (
        query.select([value_name, group_name])
        .head(MAX_ROWS)
        .collect(engine="streaming")
    )
    control.check()
    if not (schema[value_name].is_numeric()):
        raise ProjectError(
            f"'{value_name}' sayısal değil; ölçüm sütunu sayısal olmalı."
        )
    values = frame[value_name].cast(pl.Float64, strict=False).to_numpy()
    labels = frame[group_name].cast(pl.String, strict=False).to_list()
    keep = [
        i
        for i, (v, g) in enumerate(zip(values, labels))
        if np.isfinite(v) and g is not None
    ]
    values = values[keep]
    labels = np.array([labels[i] for i in keep])
    return (
        [value_name, group_name],
        values,
        labels,
        dict(
            population_n=int(population),
            loaded_n=int(frame.height),
            used_n=len(keep),
        ),
    )


def _line(x, y, color="accent", label=""):
    return dict(kind="line", x=_f(x), y=_f(y), color=color, label=label)


def _points(x, y, color="data", label=""):
    return dict(kind="points", x=_f(x), y=_f(y), color=color, label=label)


def _f(values):
    return [None if not math.isfinite(v) else float(v) for v in np.asarray(values)]


def _table(title, columns, rows):
    return dict(
        title=title,
        columns=columns,
        rows=[[_cell(v) for v in row] for row in rows],
    )


def _cell(value):
    if isinstance(value, (float, np.floating)):
        return "—" if not math.isfinite(value) else f"{value:.3f}"
    return str(value)


# --- 3.1 Ölçek güvenilirliği ve faktör analizi --------------------------------


def reliability(names, data, options):
    n, k = data.shape
    if n < 10:
        raise ProjectError("Güvenilirlik için en az 10 tam gözlem gerekir.")
    variances = data.var(axis=0, ddof=1)
    total = data.sum(axis=1)
    if variances.sum() == 0 or total.var(ddof=1) == 0:
        raise ProjectError("Maddelerde değişkenlik yok; α hesaplanamaz.")
    alpha = k / (k - 1) * (1 - variances.sum() / total.var(ddof=1))
    corr = np.corrcoef(data, rowvar=False)
    mean_r = (corr.sum() - k) / (k * (k - 1))
    rows = []
    for index, name in enumerate(names):
        rest = np.delete(data, index, axis=1)
        rest_total = rest.sum(axis=1)
        item_total = float(np.corrcoef(data[:, index], rest_total)[0, 1])
        rest_var = rest.var(axis=0, ddof=1).sum()
        dropped = (
            (k - 1) / (k - 2) * (1 - rest_var / rest_total.var(ddof=1))
            if k > 2 and rest_total.var(ddof=1) > 0
            else float("nan")
        )
        rows.append([name, item_total, dropped])
    label = (
        "çok yüksek (madde fazlalığı olabilir)"
        if alpha > 0.95
        else "iyi"
        if alpha >= 0.8
        else "kabul edilebilir"
        if alpha >= 0.7
        else "zayıf"
    )
    weak = [r[0] for r in rows if r[1] < 0.3]
    summary = [
        f"Cronbach α = {alpha:.2f} ({label}); {k} madde, {n} tam gözlem.",
        f"Maddeler arası ortalama korelasyon {mean_r:.2f}.",
    ]
    if weak:
        summary.append("Toplamla zayıf ilişkili maddeler (r<0,30): " + ", ".join(weak))
    return dict(
        summary=summary,
        tables=[
            _table(
                "Madde ayrıntısı",
                ["Madde", "Düzeltilmiş madde-toplam r", "Madde çıkarılırsa α"],
                rows,
            )
        ],
        panels=[
            dict(
                title="Madde çıkarılırsa α",
                kind="bars",
                labels=names,
                values=_f([r[2] for r in rows]),
                reference=float(alpha),
            )
        ],
        metrics=dict(alpha=float(alpha), mean_inter_item_r=float(mean_r), items=k),
        caution="α, maddelerin tek bir yapıyı ölçtüğünü kanıtlamaz; madde sayısı arttıkça yükselir. Ters kodlu maddeleri önce çevirin.",
    )


def _kmo(corr):
    inverse = np.linalg.pinv(corr)
    d = np.sqrt(np.outer(np.diag(inverse), np.diag(inverse)))
    partial = -inverse / d
    np.fill_diagonal(partial, 0)
    r = corr.copy()
    np.fill_diagonal(r, 0)
    return float((r**2).sum() / ((r**2).sum() + (partial**2).sum()))


def factor(names, data, options):
    from sklearn.decomposition import FactorAnalysis

    n, k = data.shape
    if n < max(30, 3 * k):
        raise ProjectError(
            f"Faktör analizi için en az {max(30, 3 * k)} tam gözlem gerekir (şu an {n})."
        )
    z = (data - data.mean(axis=0)) / data.std(axis=0, ddof=1)
    corr = np.corrcoef(z, rowvar=False)
    if not np.isfinite(corr).all():
        raise ProjectError("Sabit sütun var; faktör analizi yapılamaz.")
    eigen = np.sort(np.linalg.eigvalsh(corr))[::-1]
    requested = options.get("factors")
    count = int(requested) if requested else max(1, int(np.sum(eigen > 1)))
    if not 1 <= count <= min(k - 1, 6):
        raise ProjectError(
            "Faktör sayısı 1 ile en fazla 6 (ve sütun sayısı−1) olabilir."
        )
    kmo = _kmo(corr)
    chi = -(n - 1 - (2 * k + 5) / 6) * math.log(max(np.linalg.det(corr), 1e-300))
    df = k * (k - 1) / 2
    bartlett_p = float(stats.chi2.sf(chi, df))
    model = FactorAnalysis(n_components=count, rotation="varimax", random_state=0)
    model.fit(z)
    loadings = model.components_.T
    communality = (loadings**2).sum(axis=1)
    rows = [
        [names[i]] + [loadings[i, j] for j in range(count)] + [communality[i]]
        for i in range(k)
    ]
    explained = (loadings**2).sum(axis=0) / k
    kmo_label = (
        "çok iyi"
        if kmo >= 0.8
        else "iyi"
        if kmo >= 0.7
        else "orta"
        if kmo >= 0.6
        else "zayıf"
    )
    summary = [
        f"KMO = {kmo:.2f} ({kmo_label}); Bartlett p {'< 0,001' if bartlett_p < 0.001 else f'= {bartlett_p:.3f}'}.",
        f"{count} faktör çıkarıldı (özdeğeri 1'den büyük sayısı {int(np.sum(eigen > 1))}); varimax döndürme.",
        "Açıklanan varyans payı: "
        + ", ".join(f"F{j + 1} %{explained[j] * 100:.0f}" for j in range(count))
        + f" (toplam %{explained.sum() * 100:.0f}).",
    ]
    if kmo < 0.6 or bartlett_p >= 0.05:
        summary.append("Uyarı: veri faktör analizine pek uygun görünmüyor.")
    return dict(
        summary=summary,
        tables=[
            _table(
                "Faktör yükleri (|yük| ≥ 0,40 anlamlı sayılır)",
                ["Madde"] + [f"F{j + 1}" for j in range(count)] + ["Ortaklık"],
                rows,
            )
        ],
        panels=[
            dict(
                title="Yamaç grafiği (özdeğerler)",
                kind="xy",
                series=[
                    _line(range(1, k + 1), eigen),
                    _points(range(1, k + 1), eigen),
                ],
                hlines=[dict(y=1.0, label="1")],
            )
        ],
        metrics=dict(kmo=kmo, bartlett_p=bartlett_p, factors=count),
        caution="Bu keşfedici (EFA) bir analizdir; doğrulayıcı (CFA/SEM) değildir. Faktörlerin adlandırılması yoruma bağlıdır; sıralı anket maddelerinde polikorik korelasyon daha uygun olabilir.",
    )


# --- 3.2 Meta-analiz -----------------------------------------------------------


def meta(names, data, options):
    effect, se = data[:, 0], data[:, 1]
    k = len(effect)
    if k < 3:
        raise ProjectError("Meta-analiz için en az 3 çalışma gerekir.")
    if (se <= 0).any():
        raise ProjectError("Standart hata sütunu pozitif olmalı.")
    labels = options.get("labels") or [f"Çalışma {i + 1}" for i in range(k)]
    w = 1 / se**2
    fixed = float((w * effect).sum() / w.sum())
    fixed_se = float(math.sqrt(1 / w.sum()))
    q = float((w * (effect - fixed) ** 2).sum())
    df = k - 1
    q_p = float(stats.chi2.sf(q, df))
    c = w.sum() - (w**2).sum() / w.sum()
    tau2 = max(0.0, (q - df) / c)
    i2 = max(0.0, (q - df) / q) * 100 if q > 0 else 0.0
    wr = 1 / (se**2 + tau2)
    rand = float((wr * effect).sum() / wr.sum())
    rand_se = float(math.sqrt(1 / wr.sum()))
    z = 1.959964
    rows = [
        [
            labels[i],
            effect[i],
            effect[i] - z * se[i],
            effect[i] + z * se[i],
            wr[i] / wr.sum() * 100,
        ]
        for i in range(k)
    ]
    forest = dict(
        title="Orman grafiği",
        kind="forest",
        labels=[str(label) for label in labels] + ["Rastgele etkili toplam"],
        effects=_f(list(effect) + [rand]),
        lows=_f(list(effect - z * se) + [rand - z * rand_se]),
        highs=_f(list(effect + z * se) + [rand + z * rand_se]),
        weights=_f(list(wr / wr.sum()) + [1.0]),
        reference=0.0,
    )
    funnel = dict(
        title="Huni grafiği (yayın yanlılığı için bakış)",
        kind="xy",
        series=[_points(effect, se)],
        vlines=[dict(x=rand, label="toplam")],
        invert_y=True,
        xlabel="Etki",
        ylabel="Standart hata",
    )
    summary = [
        f"{k} çalışma. Rastgele etkili toplam etki {rand:.3f} "
        f"(%95 GA {rand - z * rand_se:.3f} … {rand + z * rand_se:.3f}).",
        f"Sabit etkili toplam {fixed:.3f} (SE {fixed_se:.3f}).",
        f"Heterojenlik: Q = {q:.2f}, p {'< 0,001' if q_p < 0.001 else f'= {q_p:.3f}'}; I² = %{i2:.0f}; τ² = {tau2:.3f}.",
    ]
    if i2 > 50:
        summary.append(
            "Çalışmalar arası değişim yüksek: tek toplam sayıya dikkatle bakın."
        )
    if k < 10:
        summary.append(
            "10'dan az çalışmada huni grafiği ve yanlılık yorumu güvenilir değildir."
        )
    return dict(
        summary=summary,
        tables=[
            _table(
                "Çalışmalar (%95 GA)",
                ["Çalışma", "Etki", "Alt", "Üst", "Ağırlık %"],
                rows,
            )
        ],
        panels=[forest, funnel],
        metrics=dict(random=rand, fixed=fixed, q=q, i2=i2, tau2=tau2, k=k),
        caution="Etki ölçüsü (ör. ortalama fark, log oran) ve standart hata her çalışma için aynı ölçekte olmalı. Toplam sonuç, çalışmaların kalitesinden daha iyi olamaz.",
    )


# --- 3.5 Eğri/dağılım uydurma ---------------------------------------------------


def _curve_fn(name):
    return {
        "linear": (lambda x, a, b: a * x + b, [1.0, 0.0], "y = a·x + b"),
        "quadratic": (
            lambda x, a, b, c: a * x**2 + b * x + c,
            [0.1, 1.0, 0.0],
            "y = a·x² + b·x + c",
        ),
        "exponential": (lambda x, a, b: a * np.exp(b * x), [1.0, 0.1], "y = a·e^(b·x)"),
        "power": (lambda x, a, b: a * np.power(x, b), [1.0, 1.0], "y = a·x^b"),
        "logistic": (
            lambda x, cap, k, x0: cap / (1 + np.exp(-k * (x - x0))),
            [1.0, 1.0, 0.0],
            "y = L / (1 + e^(−k(x−x0)))",
        ),
    }[name]


def _fit_one(name, x, y):
    fn, start, formula = _curve_fn(name)
    if name == "power" and (x <= 0).any():
        raise ProjectError("Kuvvet eğrisi için x pozitif olmalı.")
    if name == "logistic":
        start = [float(y.max()), 1.0 / max(np.ptp(x), 1e-9) * 4, float(np.median(x))]
    if name in ("exponential", "power") and (y > 0).all():
        # Başlangıç: log-doğrusal uyum.
        slope, intercept = np.polyfit(
            x if name == "exponential" else np.log(x), np.log(y), 1
        )
        start = [float(math.exp(intercept)), float(slope)]
    popt, pcov = optimize.curve_fit(fn, x, y, p0=start, maxfev=20000)
    fitted = fn(x, *popt)
    resid = y - fitted
    sse = float((resid**2).sum())
    n = len(x)
    p = len(popt)
    tss = float(((y - y.mean()) ** 2).sum())
    aic = n * math.log(max(sse / n, 1e-300)) + 2 * p
    se = np.sqrt(np.diag(pcov)) if np.isfinite(pcov).all() else np.full(p, np.nan)
    return dict(
        name=name,
        formula=formula,
        params=[float(v) for v in popt],
        se=[float(v) for v in se],
        r2=1 - sse / tss if tss else float("nan"),
        rmse=math.sqrt(sse / n),
        aic=float(aic),
        fn=fn,
    )


def curve(names, data, options):
    x, y = data[:, 0], data[:, 1]
    if len(x) < 8:
        raise ProjectError("Eğri uydurma için en az 8 tam gözlem gerekir.")
    wanted = options.get("model")
    models = [wanted] if wanted in CURVES else list(CURVES)
    fits, failed = [], []
    for name in models:
        try:
            fits.append(_fit_one(name, x, y))
        except (RuntimeError, ProjectError, ValueError, FloatingPointError):
            failed.append(name)
    if not fits:
        raise ProjectError("Hiçbir eğri yakınsamadı; veriyi ya da modeli değiştirin.")
    fits.sort(key=lambda f: f["aic"])
    best = fits[0]
    grid = np.linspace(x.min(), x.max(), 120)
    rows = [[f["name"], f["formula"], f["r2"], f["rmse"], f["aic"]] for f in fits]
    param_rows = [
        [f"p{i + 1}", v, s] for i, (v, s) in enumerate(zip(best["params"], best["se"]))
    ]
    sample = np.random.default_rng(0).permutation(len(x))[:MAX_POINTS]
    summary = [
        f"En uygun eğri (AIC en düşük): {best['name']} — {best['formula']}; R² {best['r2']:.3f}, RMSE {best['rmse']:.3f}.",
        f"{len(fits)} aday eğri denendi"
        + (f"; yakınsamayan: {', '.join(failed)}." if failed else "."),
    ]
    return dict(
        summary=summary,
        tables=[
            _table(
                "Eğri kıyası (AIC küçük iyi)",
                ["Eğri", "Formül", "R²", "RMSE", "AIC"],
                rows,
            ),
            _table(
                f"{best['name']} parametreleri",
                ["Parametre", "Tahmin", "SE"],
                param_rows,
            ),
        ],
        panels=[
            dict(
                title="Veri ve uydurulan eğri",
                kind="xy",
                series=[
                    _points(x[sample], y[sample]),
                    _line(grid, best["fn"](grid, *best["params"])),
                ],
                xlabel=names[0],
                ylabel=names[1],
            )
        ],
        metrics=dict(best=best["name"], r2=best["r2"], aic=best["aic"]),
        caution="İyi uyum nedensel ya da kuramsal doğruluk değildir; veri aralığı dışına tahmin yapmayın. Çok parametreli eğri daha iyi uyar ama aşırı uyum yapabilir (AIC bunu cezalandırır).",
    )


def distribution(names, data, options):
    values = data[:, 0]
    if len(values) < 20:
        raise ProjectError("Dağılım uydurma için en az 20 gözlem gerekir.")
    rows, fitted = [], []
    for key, (label, dist) in DISTRIBUTIONS.items():
        if (
            key in ("lognormal", "gamma", "weibull", "exponential")
            and (values <= 0).any()
        ):
            if key != "exponential" or (values < 0).any():
                continue
        try:
            params = dist.fit(values) if key == "normal" else dist.fit(values, floc=0)
            loglik = float(np.sum(dist.logpdf(values, *params)))
            if not math.isfinite(loglik):
                continue
            ks = stats.kstest(values, dist.cdf, args=params)
            k = len(params) - (0 if key == "normal" else 1)
            aic = 2 * k - 2 * loglik
        except (RuntimeError, ValueError, FloatingPointError):
            continue
        fitted.append((aic, label, dist, params))
        rows.append([label, aic, float(ks.statistic), float(ks.pvalue)])
    if not fitted:
        raise ProjectError("Hiçbir dağılım uydurulamadı.")
    fitted.sort(key=lambda f: f[0])
    rows.sort(key=lambda r: r[1])
    best = fitted[0]
    counts, edges = np.histogram(values, bins=24, density=True)
    mids = (edges[:-1] + edges[1:]) / 2
    grid = np.linspace(values.min(), values.max(), 150)
    return dict(
        summary=[
            f"En uygun dağılım (AIC en düşük): {best[1]}.",
            "KS p değeri küçükse (<0,05) o dağılım veriyle uyuşmuyor demektir; büyük n'de küçük sapmalar bile anlamlı çıkar.",
        ],
        tables=[_table("Dağılım kıyası", ["Dağılım", "AIC", "KS D", "KS p"], rows)],
        panels=[
            dict(
                title="Yoğunluk: histogram ve en iyi dağılım",
                kind="xy",
                series=[
                    _points(mids, counts),
                    _line(grid, best[2].pdf(grid, *best[3])),
                ],
                xlabel=names[0],
            )
        ],
        metrics=dict(best=best[1], aic=float(best[0])),
        caution="Aday dağılımlar sınırlıdır; hiçbiri uygun olmayabilir. Uydurulan dağılım verinin üretim sürecini kanıtlamaz.",
    )


# --- Kontrol grafikleri ---------------------------------------------------------


def control(names, data, options):
    values = data[:, 0]
    n = len(values)
    if n < 12:
        raise ProjectError("Kontrol grafiği için en az 12 gözlem gerekir (sıralı).")
    kind = options.get("chart", "imr")
    index = np.arange(1, n + 1)
    if kind == "run":
        center = float(np.median(values))
        above = values > center
        usable = values != center
        signs = above[usable]
        runs = 1 + int(np.sum(signs[1:] != signs[:-1])) if len(signs) > 1 else 1
        n1, n2 = int(signs.sum()), int((~signs).sum())
        expected = 1 + 2 * n1 * n2 / max(n1 + n2, 1)
        var = (
            2
            * n1
            * n2
            * (2 * n1 * n2 - n1 - n2)
            / (max(n1 + n2, 2) ** 2 * max(n1 + n2 - 1, 1))
        )
        z = (runs - expected) / math.sqrt(var) if var > 0 else 0.0
        p = float(2 * stats.norm.sf(abs(z)))
        summary = [
            f"Medyan {center:.3f}; {runs} ardışık dizi (beklenen ≈ {expected:.1f}), p = {p:.3f}.",
            "p küçükse (<0,05) süreçte tesadüf dışı bir kayma, trend ya da döngü olabilir."
            if p < 0.05
            else "Tesadüf dışı bir desen işareti görünmüyor.",
        ]
        panel = dict(
            title="Çalışma grafiği (run chart)",
            kind="xy",
            series=[_line(index, values), _points(index, values)],
            hlines=[dict(y=center, label="medyan")],
            xlabel="Gözlem sırası",
        )
        return dict(
            summary=summary,
            tables=[],
            panels=[panel],
            metrics=dict(runs=runs, p=p, median=center),
            caution="Gözlemler zaman/üretim sırasında olmalı. Bu test yalnızca desen arar; nedenini söylemez.",
        )
    mr = np.abs(np.diff(values))
    mean = float(values.mean())
    mr_bar = float(mr.mean())
    sigma = mr_bar / 1.128
    ucl, lcl = mean + 3 * sigma, mean - 3 * sigma
    beyond = [int(i) + 1 for i in np.where((values > ucl) | (values < lcl))[0]]
    side = np.sign(values - mean)
    long_run = []
    streak = 1
    for i in range(1, n):
        streak = streak + 1 if side[i] == side[i - 1] and side[i] != 0 else 1
        if streak >= 8:
            long_run.append(i + 1)
    summary = [
        f"Ortalama {mean:.3f}; kontrol sınırları {lcl:.3f} … {ucl:.3f} (hareketli aralıktan, 3σ).",
        f"Sınır dışı nokta: {', '.join(map(str, beyond)) if beyond else 'yok'}.",
        f"Aynı yanda 8+ ardışık nokta: {'var (gözlem ' + str(long_run[0]) + ' civarı)' if long_run else 'yok'}.",
    ]
    return dict(
        summary=summary,
        tables=[],
        panels=[
            dict(
                title="Bireysel değerler (I) grafiği",
                kind="xy",
                series=[
                    _line(index, values),
                    _points(index, values),
                    _points(
                        index[[b - 1 for b in beyond]],
                        values[[b - 1 for b in beyond]],
                        "alert",
                    ),
                ],
                hlines=[
                    dict(y=mean, label="merkez"),
                    dict(y=ucl, label="UCL", dashed=True),
                    dict(y=lcl, label="LCL", dashed=True),
                ],
                xlabel="Gözlem sırası",
            ),
            dict(
                title="Hareketli aralık (MR)",
                kind="xy",
                series=[_line(index[1:], mr), _points(index[1:], mr)],
                hlines=[
                    dict(y=mr_bar, label="MR ort."),
                    dict(y=3.267 * mr_bar, label="UCL", dashed=True),
                ],
            ),
        ],
        metrics=dict(mean=mean, ucl=ucl, lcl=lcl, beyond=len(beyond)),
        caution="Sınırlar sürecin kendi değişkenliğinden gelir, şartnameden değil. Bireysel değer grafiği ardışık, bağımsız gözlem varsayar; sınır dışı nokta 'neden araştırılmalı' demektir.",
    )


# --- Mevsimsel ayrıştırma -------------------------------------------------------


def decompose(names, data, options):
    try:
        _mod = require("statsmodels.tsa.seasonal")
        STL = _mod.STL
    except ImportError as error:
        raise ProjectError(
            "Mevsimsel ayrıştırma için “İleri istatistik” eklentisi gerekir (yaklaşık 11 MB). Modüller ekranından indirin."
        ) from error
    values = data[:, 0]
    period = int(options.get("period", 12))
    if not 2 <= period <= 366:
        raise ProjectError("Dönem uzunluğu 2–366 olmalı.")
    if len(values) < 2 * period + 2:
        raise ProjectError(
            f"En az {2 * period + 2} gözlem gerekir (iki dönem ve fazlası)."
        )
    result = STL(values, period=period, robust=True).fit()
    var_resid = float(np.var(result.resid))
    trend_strength = max(
        0.0, 1 - var_resid / float(np.var(result.trend + result.resid))
    )
    season_strength = max(
        0.0, 1 - var_resid / float(np.var(result.seasonal + result.resid))
    )
    index = np.arange(1, len(values) + 1)
    step = max(1, len(values) // MAX_POINTS)
    pick = slice(None, None, step)
    panels = [
        dict(title=title, kind="xy", series=[_line(index[pick], series[pick])])
        for title, series in (
            ("Gözlenen", values),
            ("Eğilim", result.trend),
            ("Mevsimsel", result.seasonal),
            ("Artık", result.resid),
        )
    ]
    return dict(
        summary=[
            f"STL ayrıştırma (dönem {period}): eğilim gücü {trend_strength:.2f}, mevsimsellik gücü {season_strength:.2f} (0–1).",
            "Mevsimsellik gücü 0,64'ten büyükse belirgin mevsimsel desen vardır (Hyndman)."
            if season_strength > 0.64
            else "Belirgin bir mevsimsel desen görünmüyor.",
        ],
        tables=[],
        panels=panels,
        metrics=dict(
            trend_strength=trend_strength,
            seasonal_strength=season_strength,
            period=period,
        ),
        caution="Gözlemler eşit aralıklı ve eksiksiz olmalı; dönem uzunluğunu sen seçersin (ör. aylık veride 12). Ayrıştırma tahmin değil, betimlemedir.",
    )


# --- Klasik + Bayes yan yana ------------------------------------------------------


def jzs_bf10(t, n_eff, df, scale=0.7071):
    """Tek örneklem/eşli t için JZS Bayes faktörü (Rouder ve ark., 2009)."""
    n = float(n_eff)

    def integrand(g):
        a = 1 + n * g
        return (
            a**-0.5
            * (1 + t**2 / (a * df)) ** (-(df + 1) / 2)
            * (2 * math.pi) ** -0.5
            * scale
            * g**-1.5
            * math.exp(-(scale**2) / (2 * g))
        )

    numerator = (1 + t**2 / df) ** (-(df + 1) / 2)
    integral, _ = __import__("scipy.integrate", fromlist=["quad"]).quad(
        integrand, 0, math.inf
    )
    return integral / numerator


def evidence_label(bf10):
    strength = max(bf10, 1 / bf10) if bf10 > 0 else float("inf")
    side = "H1 (fark/ilişki var)" if bf10 >= 1 else "H0 (fark/ilişki yok)"
    if strength < 3:
        return "belirsiz: veri iki yanı da neredeyse eşit destekliyor"
    word = (
        "orta"
        if strength < 10
        else "güçlü"
        if strength < 30
        else "çok güçlü"
        if strength < 100
        else "aşırı güçlü"
    )
    return f"{side} lehine {word} kanıt"


def bayes_groups(names, values, labels, options):
    levels = sorted(set(labels.tolist()))
    if len(levels) != 2:
        raise ProjectError(
            f"Grup sütunu tam iki düzey içermeli (şu an {len(levels)}); "
            "ikiden fazla grup için ANOVA kullanın."
        )
    a, b = values[labels == levels[0]], values[labels == levels[1]]
    if min(len(a), len(b)) < 4:
        raise ProjectError("Her grupta en az 4 gözlem gerekir.")
    n1, n2 = len(a), len(b)
    pooled = math.sqrt(
        ((n1 - 1) * a.var(ddof=1) + (n2 - 1) * b.var(ddof=1)) / (n1 + n2 - 2)
    )
    if pooled == 0:
        raise ProjectError("Gruplarda değişkenlik yok; test yapılamaz.")
    t = float((b.mean() - a.mean()) / (pooled * math.sqrt(1 / n1 + 1 / n2)))
    df = n1 + n2 - 2
    welch = stats.ttest_ind(b, a, equal_var=False)
    d = float((b.mean() - a.mean()) / pooled)
    n_eff = n1 * n2 / (n1 + n2)
    bf10 = float(jzs_bf10(t, n_eff, df))
    sensitivity = [
        [f"{sc:g}", jzs_bf10(t, n_eff, df, sc)] for sc in (0.5, 0.7071, 1.0, 1.414)
    ]
    summary = [
        f"Bayes faktörü BF₁₀ = {bf10:.3g} (JZS, Cauchy ölçeği 0,707) → {evidence_label(bf10)}.",
        f"Klasik: Welch t = {welch.statistic:.2f}, p {'< 0,001' if welch.pvalue < 0.001 else f'= {welch.pvalue:.3f}'}; d = {d:.2f}.",
        f"Gruplar: {levels[0]} (n={n1}, ort. {a.mean():.3g}) ve {levels[1]} (n={n2}, ort. {b.mean():.3g}).",
        "BF₁₀ > 1: veri H1'i (grup farkı var) destekler; < 1: H0'ı. BF, eşit varyanslı (Student) t üzerinden hesaplanır; Welch p yalnız klasik yanındadır.",
    ]
    return dict(
        summary=summary,
        tables=[
            _table("Önsel duyarlılığı (Cauchy ölçeği)", ["Ölçek", "BF₁₀"], sensitivity)
        ],
        panels=[
            dict(
                title="Gruplar (kutu özeti: ortalama ± 1 SD)",
                kind="bars",
                labels=[str(levels[0]), str(levels[1])],
                values=[float(a.mean()), float(b.mean())],
                reference=0.0,
            )
        ],
        metrics=dict(bf10=bf10, method="JZS, bağımsız gruplar", n=n1 + n2, d=d),
        caution="BF önsel seçimine duyarlıdır (tabloya bakın) ve normallik ile bağımsızlık varsayar; BF eşit varyans varsayar, varyanslar çok farklıysa dikkatli yorumlayın. Rastgele atama yoksa fark nedensel değildir.",
    )


def bayes(names, data, options):
    n = len(data)
    mode = options.get("mode", "paired")
    if n < 8:
        raise ProjectError("Bayes bakışı için en az 8 tam gözlem gerekir.")
    a, b = data[:, 0], data[:, 1]
    if mode == "correlation":
        r, p = stats.pearsonr(a, b)
        # BIC yaklaşımı (Wagenmakers, 2007): BF01 = √n · (1−r²)^(n/2)
        log_bf10 = -(0.5 * math.log(n) + (n / 2) * math.log(max(1 - r**2, 1e-300)))
        bf10 = math.exp(max(min(log_bf10, 700), -700))
        classical = [
            f"Klasik: Pearson r = {r:.3f}, p {'< 0,001' if p < 0.001 else f'= {p:.3f}'}.",
        ]
        method = "BIC yaklaşımı"
        sensitivity = []
    else:
        diff = b - a
        sd = diff.std(ddof=1)
        if sd == 0:
            raise ProjectError("Farkta değişkenlik yok; test yapılamaz.")
        t = float(diff.mean() / (sd / math.sqrt(n)))
        p = float(2 * stats.t.sf(abs(t), n - 1))
        d = float(diff.mean() / sd)
        classical = [
            f"Klasik: eşli t = {t:.2f} (sd {n - 1}), p {'< 0,001' if p < 0.001 else f'= {p:.3f}'}; etki büyüklüğü d = {d:.2f}.",
        ]
        bf10 = jzs_bf10(t, n, n - 1)
        method = "JZS (Cauchy ölçeği 0,707)"
        sensitivity = [
            [f"{sc:g}", jzs_bf10(t, n, n - 1, sc)] for sc in (0.5, 0.7071, 1.0, 1.414)
        ]
    bf10 = float(bf10)
    summary = [
        f"Bayes faktörü BF₁₀ = {bf10:.3g} ({method}) → {evidence_label(bf10)}.",
        *classical,
        "BF₁₀ > 1: veri H1'i destekler; < 1: H0'ı. p değeri 'H0 doğruyken bu kadar uç veri ne sıklıkta' sorusunu yanıtlar; BF ise iki açıklamayı doğrudan kıyaslar.",
    ]
    tables = []
    if sensitivity:
        tables.append(
            _table("Önsel duyarlılığı (Cauchy ölçeği)", ["Ölçek", "BF₁₀"], sensitivity)
        )
    panel = dict(
        title="Kanıt ölçeği (log₁₀ BF₁₀)",
        kind="bars",
        labels=["H0 lehine", "BF₁₀"],
        values=[0.0, float(math.log10(max(bf10, 1e-300)))],
        reference=0.0,
    )
    return dict(
        summary=summary,
        tables=tables,
        panels=[panel],
        metrics=dict(bf10=bf10, method=method, n=n),
        caution="Bayes faktörü önsel seçimine duyarlıdır (tabloya bakın) ve yöntem varsayımlarını (normallik, bağımsızlık) taşır. 'Kanıt' bir olasılık değil, iki açıklamanın göreli desteğidir.",
    )


# --- Doğrulayıcı faktör analizi (CFA) ---------------------------------------------


def parse_cfa_model(text, names):
    """'Faktör: sütun, sütun' satırlarını sütun indekslerine çevirir."""
    lookup = {name: i for i, name in enumerate(names)}
    factors, seen = [], {}
    for line in str(text or "").splitlines():
        if not line.strip():
            continue
        if ":" not in line:
            raise ProjectError(
                f"Satır 'Ad: sütun, sütun' biçiminde olmalı: {line.strip()[:40]}"
            )
        label, members = line.split(":", 1)
        items = [m.strip() for m in members.replace(";", ",").split(",") if m.strip()]
        for item in items:
            if item not in lookup:
                raise ProjectError(f"'{item}' seçili sütunlar arasında değil.")
            if item in seen:
                raise ProjectError(
                    f"'{item}' birden fazla faktörde; her madde tek faktöre bağlanır."
                )
            seen[item] = label.strip()
        factors.append(
            (label.strip() or f"F{len(factors) + 1}", [lookup[i] for i in items])
        )
    if not factors:
        raise ProjectError("En az bir faktör tanımlayın (örn. 'Kaygı: m1, m2, m3').")
    if len(factors) > 8:
        raise ProjectError("En fazla 8 faktör.")
    for label, items in factors:
        minimum = 3 if len(factors) == 1 else 2
        if len(items) < minimum:
            raise ProjectError(f"'{label}' faktörü için en az {minimum} madde gerekir.")
    return factors


def cfa(names, data, options):
    n, p = data.shape
    factors = parse_cfa_model(options.get("model"), names)
    in_model = sorted(i for _, items in factors for i in items)
    if in_model != list(range(p)):
        missing = [names[i] for i in range(p) if i not in in_model]
        raise ProjectError("Seçili ama modelde olmayan sütun: " + ", ".join(missing))
    if n < max(50, 5 * p):
        raise ProjectError(
            f"CFA için en az {max(50, 5 * p)} tam gözlem gerekir (şu an {n})."
        )
    k = len(factors)
    s_mat = np.corrcoef(data, rowvar=False)
    if not np.isfinite(s_mat).all():
        raise ProjectError("Sabit sütun var; CFA yapılamaz.")
    owner = np.zeros(p, dtype=int)
    for f_index, (_, items) in enumerate(factors):
        owner[items] = f_index
    pairs = [(i, j) for i in range(k) for j in range(i)]
    n_params = p + len(pairs) + p
    df = p * (p + 1) // 2 - n_params
    if df <= 0:
        raise ProjectError(
            "Model tanımsız (serbestlik derecesi ≤ 0); madde ekleyin ya da faktör sayısını azaltın."
        )

    def build(theta):
        loads = np.zeros((p, k))
        loads[np.arange(p), owner] = theta[:p]
        phi = np.eye(k)
        for index, (i, j) in enumerate(pairs):
            phi[i, j] = phi[j, i] = theta[p + index]
        unique = np.diag(theta[p + len(pairs) :])
        return loads, phi, loads @ phi @ loads.T + unique

    sign, logdet_s = np.linalg.slogdet(s_mat)

    def discrepancy(theta):
        _, phi, sigma = build(theta)
        if np.linalg.eigvalsh(phi).min() <= 1e-6:
            return 1e6
        sign_m, logdet = np.linalg.slogdet(sigma)
        if sign_m <= 0:
            return 1e6
        return float(logdet + np.trace(s_mat @ np.linalg.inv(sigma)) - logdet_s - p)

    start = np.concatenate([np.full(p, 0.7), np.full(len(pairs), 0.3), np.full(p, 0.5)])
    bounds = [(-1.5, 1.5)] * p + [(-0.99, 0.99)] * len(pairs) + [(1e-3, 3.0)] * p
    fit = optimize.minimize(
        discrepancy, start, method="L-BFGS-B", bounds=bounds, options=dict(maxiter=2000)
    )
    if not fit.success and fit.fun > 1e5:
        raise ProjectError("CFA yakınsamadı; modeli sadeleştirin.")
    loads, phi, sigma = build(fit.x)
    chi2 = float((n - 1) * fit.fun)
    p_value = float(stats.chi2.sf(chi2, df))
    chi2_null = float((n - 1) * -logdet_s)
    df_null = p * (p - 1) / 2
    rmsea = math.sqrt(max(chi2 - df, 0) / (df * (n - 1)))
    denominator = max(chi2_null - df_null, chi2 - df, 1e-12)
    cfi = 1 - max(chi2 - df, 0) / denominator
    ratio_null = chi2_null / df_null
    tli = (
        (ratio_null - chi2 / df) / (ratio_null - 1) if ratio_null > 1 else float("nan")
    )
    residual = s_mat - sigma
    srmr = math.sqrt(float((residual[np.tril_indices(p)] ** 2).mean()))
    heywood = [names[i] for i in range(p) if fit.x[p + len(pairs) + i] < 0.005]
    good = rmsea <= 0.06 and cfi >= 0.95 and srmr <= 0.08
    summary = [
        f"Uyum: χ²({df}) = {chi2:.1f}, p {'< 0,001' if p_value < 0.001 else f'= {p_value:.3f}'}; RMSEA = {rmsea:.3f}, CFI = {cfi:.3f}, TLI = {tli:.3f}, SRMR = {srmr:.3f}.",
        "Ölçüt (Hu ve Bentler, 1999): RMSEA ≤ 0,06, CFI/TLI ≥ 0,95, SRMR ≤ 0,08 → "
        + (
            "model veriyle uyumlu görünüyor."
            if good
            else "uyum yetersiz olabilir; modeli gözden geçirin."
        ),
        f"{k} faktör, {p} madde, {n} tam gözlem; faktör varyansları 1'e sabit, maddeler tek faktöre bağlı.",
    ]
    if heywood:
        summary.append(
            "Uyarı: çok küçük hata varyansı (Heywood durumu): " + ", ".join(heywood)
        )
    rows = [
        [names[i], factors[owner[i]][0], loads[i, owner[i]], fit.x[p + len(pairs) + i]]
        for i in range(p)
    ]
    tables = [
        _table(
            "Standartlaştırılmış yükler",
            ["Madde", "Faktör", "Yük", "Hata varyansı"],
            rows,
        )
    ]
    if pairs:
        tables.append(
            _table(
                "Faktörler arası korelasyon",
                ["Faktör çifti", "r"],
                [[f"{factors[i][0]} – {factors[j][0]}", phi[i, j]] for i, j in pairs],
            )
        )
    return dict(
        summary=summary,
        tables=tables,
        panels=[
            dict(
                title="Standartlaştırılmış yükler",
                kind="bars",
                labels=[names[i] for i in range(p)],
                values=[float(loads[i, owner[i]]) for i in range(p)],
                reference=0.4,
            )
        ],
        metrics=dict(
            chi2=chi2,
            df=df,
            p=p_value,
            rmsea=rmsea,
            cfi=cfi,
            tli=float(tli),
            srmr=srmr,
            factors=k,
        ),
        caution="Uyum indeksleri modelin 'yanlış olmadığını' kanıtlamaz; aynı veriyle kurulup sınanan model aşırı iyimser olabilir. Ordinal anket maddelerinde (az kategori) normal kuramlı ML yanlı olabilir; bu bir ML tahminidir, SEM yol modelleri kapsam dışıdır.",
    )


RUNNERS = dict(
    reliability=reliability,
    factor=factor,
    meta=meta,
    curve=curve,
    distribution=distribution,
    control=control,
    decompose=decompose,
    bayes=bayes,
    cfa=cfa,
)


# --- Teşhis analizi: "bu ölçüm neden böyle?" ----------------------------------

DIAGNOSE_MAX_COLUMNS = 60
DIAGNOSE_MAX_LEVELS = 30
DIAGNOSE_MIN_GROUP = 5


def diagnose(request, view, target_id, control):
    """Seçilen ölçümün hangi sütunla ve hangi gruplarda birlikte değiştiğini sıralar.

    Nedensellik kanıtı değildir: yalnız birlikte değişmeyi ve grup kırılımını
    gösterir; aday açıklamaları sıralar, çoklu karşılaştırma için BH düzeltmesi
    uygular.
    """
    query, schema, names = filtered(request, view)
    target = names[target_id]
    if not schema[target].is_numeric():
        raise ProjectError(f"'{target}' sayısal değil; sonuç sütunu sayısal olmalı.")
    others = [n for n in names.values() if n != target and not schema[n].is_nested()][
        :DIAGNOSE_MAX_COLUMNS
    ]
    population = query.select(pl.len()).collect(engine="streaming").item()
    frame = query.select([target, *others]).head(MAX_ROWS).collect(engine="streaming")
    control.check()
    y_all = frame[target].cast(pl.Float64, strict=False).to_numpy()
    ok_y = np.isfinite(y_all)
    rows = []
    breakdowns = {}
    for name in others:
        control.check()
        dtype = schema[name]
        col = frame[name]
        if dtype.is_numeric() and dtype != pl.Boolean:
            x = col.cast(pl.Float64, strict=False).to_numpy()
            keep = ok_y & np.isfinite(x)
            if keep.sum() < 8 or len(np.unique(x[keep])) < 3:
                continue
            if np.ptp(x[keep]) == 0 or np.ptp(y_all[keep]) == 0:
                continue
            rho, p = stats.spearmanr(x[keep], y_all[keep])
            if not math.isfinite(rho):
                continue
            rows.append(
                dict(
                    name=name,
                    kind="sayısal",
                    strength=abs(float(rho)),
                    p=float(p),
                    n=int(keep.sum()),
                    detail=f"Spearman ρ={rho:+.2f}"
                    + (" (arttıkça artar)" if rho > 0 else " (arttıkça azalır)"),
                )
            )
        elif dtype in (pl.String, pl.Categorical, pl.Boolean) or str(dtype).startswith(
            "Enum"
        ):
            labels = col.cast(pl.String, strict=False).to_list()
            keep_idx = [
                i for i, lab in enumerate(labels) if lab is not None and ok_y[i]
            ]
            if len(keep_idx) < 8:
                continue
            lab = np.array([labels[i] for i in keep_idx])
            y = y_all[keep_idx]
            levels, counts = np.unique(lab, return_counts=True)
            usable = [lv for lv, c in zip(levels, counts) if c >= DIAGNOSE_MIN_GROUP]
            if not 2 <= len(usable) <= DIAGNOSE_MAX_LEVELS or len(levels) == len(lab):
                continue
            mask = np.isin(lab, usable)
            lab, y = lab[mask], y[mask]
            groups = [y[lab == lv] for lv in usable]
            total = float(((y - y.mean()) ** 2).sum())
            if total <= 0:
                continue
            between = sum(len(g) * (g.mean() - y.mean()) ** 2 for g in groups)
            eta = math.sqrt(max(0.0, between / total))
            try:
                p = float(stats.kruskal(*groups).pvalue)
            except ValueError:
                continue
            order = sorted(range(len(usable)), key=lambda i: groups[i].mean())
            low, high = order[0], order[-1]
            rows.append(
                dict(
                    name=name,
                    kind="grup",
                    strength=eta,
                    p=p,
                    n=int(len(y)),
                    detail=f"η={eta:.2f}; en yüksek: {usable[high]} "
                    f"(ort. {groups[high].mean():.3g}), en düşük: {usable[low]} "
                    f"(ort. {groups[low].mean():.3g})",
                )
            )
            breakdowns[name] = [
                [
                    usable[i],
                    int(len(groups[i])),
                    f"{groups[i].mean():.4g}",
                    f"{np.median(groups[i]):.4g}",
                ]
                for i in reversed(order)
            ]
    if not rows:
        raise ProjectError(
            "Karşılaştırılabilir sütun bulunamadı: yeterli dolu değer, "
            "en az 5 kayıtlı gruplar veya değişen sayısal sütun gerekir."
        )
    p_values = np.array([r["p"] for r in rows])
    q_values = (
        stats.false_discovery_control(p_values, method="bh")
        if len(rows) > 1
        else p_values
    )
    for r, q in zip(rows, q_values):
        r["q"] = float(q)
    rows.sort(key=lambda r: (-r["strength"], r["name"]))
    top = rows[:10]
    tables = [
        _table(
            "Hangi sütunlar bu ölçümle birlikte değişiyor? (güçlüden zayıfa)",
            ["Sütun", "Tür", "Güç (0–1)", "Ayrıntı", "n", "Düzeltilmiş p (BH)"],
            [
                [r["name"], r["kind"], r["strength"], r["detail"], r["n"], r["q"]]
                for r in top
            ],
        )
    ]
    for r in top:
        if r["name"] in breakdowns and len(tables) < 4:
            tables.append(
                _table(
                    f"Kırılım: {r['name']} gruplarına göre {target}",
                    ["Grup", "n", "Ortalama", "Medyan"],
                    breakdowns[r["name"]],
                )
            )
    best = top[0]
    summary = [
        f"{target} ile en güçlü birlikte değişen sütun: {best['name']} "
        f"({best['detail']}).",
        f"{len(rows)} sütun karşılaştırıldı; ilk {len(top)} gösteriliyor. "
        "Bu bir aday açıklama listesidir, neden-sonuç kanıtı değildir.",
    ]
    return dict(
        summary=summary,
        tables=tables,
        panels=[],
        caution=(
            "Birlikte değişme nedensellik değildir; üçüncü bir etken ikisini birden "
            "etkiliyor olabilir. Çok sayıda sütun denendiği için tesadüf eşleşmeleri "
            "çıkabilir; düzeltilmiş p değerine bakın ve bulguyu başka veride veya "
            "bilgiyle doğrulayın. Gruplar en az "
            f"{DIAGNOSE_MIN_GROUP} kayıtlıdır; sütunlar {DIAGNOSE_MAX_COLUMNS} ile sınırlıdır."
        ),
        population_n=int(population),
        loaded_n=int(frame.height),
        used_n=int(ok_y.sum()),
    )


def calculate(request, parameters, workspace, control_handle):
    """Çalışan işlem girişi: seçili sütunları okur ve ilgili analizi yürütür."""
    checked(request, control_handle)
    view = ViewSpec.from_dict(parameters["view"])
    validate(parameters, request["columns"])
    if parameters["kind"] == "diagnose":
        result = diagnose(request, view, parameters["columns"][0], control_handle)
        return dict(
            result,
            kind="diagnose",
            columns=[parameters["columns"][0]],
            scope="görünüm" if view.filters or view.row_ids else "tam veri",
            dataset_version=request["version_id"],
        )
    if (
        parameters["kind"] == "bayes"
        and parameters.get("options", {}).get("mode") == "groups"
    ):
        names, values, labels, scope = group_matrix(
            request, view, parameters["columns"], control_handle
        )
        if scope["used_n"] == 0:
            raise ProjectError("Seçili sütunlarda tam gözlem yok.")
        result = bayes_groups(
            names, values, labels, dict(parameters.get("options", {}))
        )
        return dict(
            result,
            kind="bayes",
            columns=names,
            scope="görünüm" if view.filters or view.row_ids else "tam veri",
            dataset_version=request["version_id"],
            **scope,
        )
    names, data, scope = numeric_matrix(
        request, view, parameters["columns"], control_handle
    )
    if scope["used_n"] == 0:
        raise ProjectError("Seçili sütunlarda tam gözlem yok.")
    options = dict(parameters.get("options", {}))
    result = RUNNERS[parameters["kind"]](names, data, options)
    return dict(
        result,
        kind=parameters["kind"],
        columns=names,
        scope="görünüm" if view.filters or view.row_ids else "tam veri",
        dataset_version=request["version_id"],
        **scope,
    )
