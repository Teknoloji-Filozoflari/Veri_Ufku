"""Read-only Python text for an analysis result. This module never executes it.

The snippet mirrors the engine's own SciPy calls, so a learner can paste it into
a notebook and see the same statistic and p-value. Methods without a faithful
short equivalent say so instead of showing made-up code.
"""

import json

GROUPED = frozenset({"welch_t", "mann_whitney", "anova", "welch_anova", "kruskal"})
PAIRED = frozenset({"paired_t", "wilcoxon"})
CORRELATION = frozenset({"pearson", "spearman"})
TABLE = frozenset({"chi2", "fisher"})
SUPPORTED = GROUPED | PAIRED | CORRELATION | TABLE

_CALL = {
    "welch_t": 'stats.ttest_ind(*groups, equal_var=False, alternative="{alt}")',
    "mann_whitney": 'stats.mannwhitneyu(*groups, alternative="{alt}")',
    "anova": "stats.f_oneway(*groups)",
    "welch_anova": "stats.f_oneway(*groups, equal_var=False)",
    "kruskal": "stats.kruskal(*groups)",
    "paired_t": 'stats.ttest_rel(after, before, alternative="{alt}")',
    "wilcoxon": 'stats.wilcoxon(after - before, zero_method="wilcox", alternative="{alt}")',
    "pearson": 'stats.pearsonr(pair["a"], pair["b"], alternative="{alt}")',
    "spearman": 'stats.spearmanr(pair["a"], pair["b"], alternative="{alt}")',
    "chi2": "stats.chi2_contingency(table, correction=False)",
    "fisher": 'stats.fisher_exact(table, alternative="{alt}")',
}


def statistics_python_snippet(result, columns):
    """Return pandas/SciPy text for one finished analysis result."""
    result = result or {}
    spec = result.get("spec") or {}
    method = str(spec.get("method") or result.get("method") or "")
    if not method:
        return "# Henüz sonuç yok. Kod, analiz bittikten sonra burada görünür.\n"
    if method not in SUPPORTED:
        return (
            f"# {method} yöntemi için kısa bir Python karşılığı henüz yok.\n"
            "# Sahte kod üretilmez; dışa aktarılan analiz paketi tam tarifi taşır.\n"
        )
    names = {
        item.get("id"): item.get("name")
        for item in columns or []
        if item.get("id") and item.get("name")
    }
    x = names.get(spec.get("x") or "", "")
    y = names.get(spec.get("y") or "", "")
    group = names.get(spec.get("group") or "", "")
    key = names.get(spec.get("key") or "", "")
    alt = spec.get("alternative") or "two-sided"
    lines = [
        "import pandas as pd",
        "from scipy import stats",
        "",
        "# Veri_Ufku bu sonucu aşağıdaki SciPy çağrısıyla hesapladı.",
        "# Tablonu CSV olarak kaydet ve dosyanın yolunu yaz:",
        'frame = pd.read_csv("veri.csv")',
        f"# soru: {str(spec.get('question') or '').strip()}"
        if spec.get("question")
        else "",
        f"# yöntem: {result.get('method_label') or method}",
        "",
    ]
    if method in GROUPED:
        if not (x and group):
            return _missing(lines)
        lines += [
            f"data = frame[[{_lit(x)}, {_lit(group)}]].dropna()",
            f"groups = [part[{_lit(x)}].to_numpy() for _, part in data.groupby({_lit(group)})]",
        ]
    elif method in PAIRED:
        if not (x and group and key):
            return _missing(lines)
        before, after = (
            _lit(spec.get("before") or "önce"),
            _lit(spec.get("after") or "sonra"),
        )
        lines += [
            f"wide = frame.pivot(index={_lit(key)}, columns={_lit(group)}, values={_lit(x)}).dropna()",
            f"before, after = wide[{before}].to_numpy(), wide[{after}].to_numpy()",
        ]
    elif method in CORRELATION:
        if not (x and y):
            return _missing(lines)
        lines += [
            f'pair = frame[[{_lit(x)}, {_lit(y)}]].dropna().set_axis(["a", "b"], axis=1)',
        ]
    else:
        if not (x and y):
            return _missing(lines)
        lines += [
            f"table = pd.crosstab(frame[{_lit(x)}], frame[{_lit(y)}]).to_numpy()",
        ]
    lines += [
        f"result = {_CALL[method].format(alt=alt)}",
        "print(result)",
        "",
        "# Not: p-değeri tek başına yetmez; etki büyüklüğünü ve güven aralığını da yorumla.",
    ]
    return (
        "\n".join(line for line in lines if line is not None).replace("\n\n\n", "\n\n")
        + "\n"
    )


def _missing(lines):
    return "\n".join(
        lines[:3]
        + ["", "# Bu yöntem için gerekli sütunlar atanmamış; kod üretilmez.", ""]
    )


def _lit(value):
    return json.dumps(str(value), ensure_ascii=False)
