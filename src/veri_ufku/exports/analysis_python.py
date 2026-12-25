"""Polars, matplotlib and SciPy text for one saved chart, test or column summary.

Kod, aynı dosyada hazırlanmış bir tablodan başlar ve uygulamanın hesabını izler: aynı
süzgeç, aynı boş değer kuralı, aynı test seçenekleri. Karşılığı olmayan seçenekte
NoTranslation atılır; çağıran bunu kullanıcıya açıkça yazar.
"""

import polars as pl

from veri_ufku.charts.contracts import (
    AGGREGATION_NAMES,
    KIND_NAMES,
    ChartSpec,
    default_title,
)
from veri_ufku.exports.cleaning_python import (
    NoTranslation,
    call,
    names_list,
    plain,
    quote,
    step_filter,
)

OTHER = "Diğer (birleşik)"
NO_CATEGORY = "Eksik kategori (null)"
NO_GROUP = "Eksik grup (null)"

HELPERS = {
    "sonlu": '''
def sonlu(ad):
    """Sütunu sayı olarak okur; sonsuz ve tanımsız değerleri boş sayar."""
    değer = pl.col(ad).cast(pl.Float64)
    return pl.when(değer.is_finite()).then(değer).alias(ad)
''',
    "ölçümler": '''
def ölçümler(tablo, ölçüm, grup):
    """Her grubun dolu ölçümlerini ayrı bir diziye koyar; gruplar ada göre dizilir."""
    dolu = tablo.select(grup=pl.col(grup), değer=sonlu(ölçüm)).drop_nulls()
    adlar = sorted(dolu["grup"].unique().to_list(), key=str)
    return {ad: dolu.filter(pl.col("grup") == ad)["değer"].to_numpy() for ad in adlar}
''',
    "gruplara_ayır": '''
def gruplara_ayır(tablo, ad):
    """Tabloyu sütundaki her değer için bir parçaya böler; boşlar en sonda durur."""
    değerler = tablo[ad].unique().to_list()
    değerler.sort(
        key=lambda d: (d is None, d.casefold() if isinstance(d, str) else d or 0)
    )
    return {
        "Eksik kategori (null)" if d is None else str(d): tablo.filter(
            pl.col(ad).eq_missing(d)
        )
        for d in değerler
    }
''',
}


def shown(value):
    if value is None or isinstance(value, str):
        return value or "hesaplanamadı"
    return f"{value:.6g}".replace(".", ",")


def scoped(table, var, scope, view, sample_rows=0):
    """The rows the app used: (lines, table text)."""
    text = var
    if scope != "full":
        if view.get("row_ids"):
            raise NoTranslation
        filters = [
            dict(column_id=f["column_id"], operator=f["operator"], literal=f)
            for f in view.get("filters") or ()
        ]
        for f in filters:
            f["literal"] = dict(text=f["literal"].get("value", ""))
        if filters:
            spec = dict(filters=filters)
            (text,) = step_filter(table, "SÜZÜLEN", {}, spec, {})
            text = text.replace("SÜZÜLEN = SÜZÜLEN", var)
    if scope == "sample":
        text += f".head({sample_rows})"
    if text == var:
        return [], var
    note = "# Uygulamadaki gibi yalnız süzülen satırlar kullanılıyor."
    if scope == "sample":
        note = "# Uygulamadaki gibi tablonun yalnız ilk satırları kullanılıyor."
    return [note, f"seçim = {text}"], "seçim"


# --- charts -------------------------------------------------------------------


def chart_title(chart, table):
    spec = ChartSpec.from_dict(chart["spec"])
    names = {c["id"]: c["name"] for c in table.columns} if table else {}
    return plain(spec.title or default_title({"column_labels": names}, spec))


def text_of(ident, empty):
    return f'pl.col({quote(ident)}).cast(pl.String).fill_null("{empty}")'


class Chart:
    def __init__(self, chart, table, number):
        self.chart, self.table, self.number = chart, table, number
        self.spec = ChartSpec.from_dict(chart["spec"])
        self.title = chart_title(chart, table)

    def name(self, ident):
        return self.table.name(ident)

    def numeric(self, ident):
        if not self.table.types[ident].is_numeric():
            raise NoTranslation
        return f"sonlu({quote(self.name(ident))})"

    def distinct(self, *idents):
        idents = [i for i in idents if i]
        if len(set(idents)) != len(idents):
            raise NoTranslation

    def lines(self, var):
        s = self.spec
        draw = getattr(self, "draw_" + s.kind, None)
        if (
            not draw
            or s.facet
            or s.weight
            or s.category_order
            or s.bounds
            or s.precision not in ("reject", "approximate")
        ):
            raise NoTranslation
        head, self.source = scoped(self.table, var, s.scope, s.view, s.sample_rows)
        body = draw()
        return [
            *head,
            *body,
            *self.scales(),
            "fig.tight_layout()",
            f'fig.savefig("grafik_{self.number}.png", dpi=120)',
        ]

    def axes(self, x, y):
        s = self.spec
        x = (s.xlabel or x) + (f" ({s.xunit})" if s.xunit else "")
        y = (s.ylabel or y) + (f" ({s.yunit})" if s.yunit else "")
        return call(
            "ax.set(",
            [
                f"title={quote(self.title)}",
                f"xlabel={quote(plain(x))}",
                f"ylabel={quote(plain(y))}",
            ],
        )

    def scales(self):
        lines = []
        for axis, scale in (("x", self.spec.xscale), ("y", self.spec.yscale)):
            if scale == "symlog":
                lines.append(
                    f'ax.set_{axis}scale("symlog", linthresh={self.spec.linthresh!r})'
                )
            elif scale != "linear":
                lines.append(f"ax.set_{axis}scale({quote(scale)})")
        return lines

    def used(self, what="satır"):
        details = self.chart["details"]
        n = details.get("included_n", self.chart["used_n"])
        return f"# Uygulamadaki grafik: {n} {what}"

    def draw_histogram(self):
        s = self.spec
        name, x = quote(self.name(s.x)), self.numeric(s.x)
        label = {
            "count": "Kayıt sayısı",
            "density": "Yoğunluk",
            "percent": "Yüzde",
            "probability": "Olasılık",
        }[s.normalization]
        weight = {"percent": "100 / len(d)", "probability": "1 / len(d)"}.get(
            s.normalization
        )
        if not s.group:
            lines = [
                f"değerler = {self.source}.select({x}).drop_nulls().to_series().to_numpy()",
                "fig, ax = plt.subplots(figsize=(8, 5))",
            ]
            options = ["değerler", f"bins={s.bins}"]
            if weight:
                share = weight.replace("len(d)", "len(değerler)")
                options.append(f"weights=np.full(len(değerler), {share})")
            elif s.normalization == "density":
                options.append("density=True")
            return [
                *lines,
                call("ax.hist(", [*options, 'edgecolor="white"']),
                self.axes(self.name(s.x), label),
                self.used("değer"),
                'print("Çizilen değer:", len(değerler))',
            ]
        self.distinct(s.x, s.group)
        group = quote(self.name(s.group))
        options = ["d", "bins=sınırlar", "alpha=0.55", "label=ad"]
        if weight:
            options.insert(2, f"weights=np.full(len(d), {weight})")
        elif s.normalization == "density":
            options.insert(2, "density=True")
        return [
            f"tablo = {self.source}.select({group}, {x}).drop_nulls({name})",
            f"sınırlar = np.histogram_bin_edges(tablo[{name}].to_numpy(), bins={s.bins})",
            "fig, ax = plt.subplots(figsize=(8, 5))",
            f"for ad, parça in gruplara_ayır(tablo, {group}).items():",
            f"    d = parça[{name}].to_numpy()",
            "    " + call("ax.hist(", options).replace("\n", "\n    "),
            "ax.legend()",
            self.axes(self.name(s.x), label),
            self.used("değer"),
            'print("Çizilen değer:", tablo.height)',
        ]

    def draw_box(self):
        s = self.spec
        name, x = quote(self.name(s.x)), self.numeric(s.x)
        if s.normalization != "count":
            raise NoTranslation
        if not s.group:
            return [
                f"değerler = {self.source}.select({x}).drop_nulls().to_series().to_numpy()",
                "fig, ax = plt.subplots(figsize=(8, 5))",
                f"ax.boxplot([değerler], tick_labels=[{name}])",
                self.axes("Gruplar", self.name(s.x)),
                self.used("değer"),
                'print("Çizilen değer:", len(değerler), " ortanca:", np.median(değerler))',
            ]
        self.distinct(s.x, s.group)
        group = quote(self.name(s.group))
        return [
            f"tablo = {self.source}.select({group}, {x}).drop_nulls({name})",
            f"kutular = gruplara_ayır(tablo, {group})",
            "fig, ax = plt.subplots(figsize=(8, 5))",
            f"ölçümü = [p[{name}].to_numpy() for p in kutular.values()]",
            "ax.boxplot(ölçümü, tick_labels=list(kutular))",
            self.axes(self.name(s.group), self.name(s.x)),
            self.used("değer"),
            f'print("Ortancalar:", {{ad: p[{name}].median() for ad, p in kutular.items()}})',
        ]

    def measure(self):
        s = self.spec
        if s.aggregation == "count" or not s.y:
            return "Kayıt sayısı"
        if s.aggregation == "reject":
            return self.name(s.y)
        return f"{self.name(s.y)} · {AGGREGATION_NAMES[s.aggregation]}"

    def finite(self, *idents):
        """Rows whose own category is a real value; an empty one stays its own group."""
        tests = [
            f"pl.col({quote(self.name(i))}).is_finite().fill_null(True)"
            for i in idents
            if i and self.table.types[i].is_float()
        ]
        return f".filter({', '.join(tests)})" if tests else ""

    def draw_bar(self):
        s = self.spec
        self.distinct(s.x, s.group)
        counted = s.aggregation == "count" or not s.y
        keys = [f"kategori={text_of(self.name(s.x), NO_CATEGORY)}"]
        by = ['"kategori"']
        if s.group:
            keys.insert(0, f"grup={text_of(self.name(s.group), NO_GROUP)}")
            by.insert(0, '"grup"')
        if not counted:
            keys.append(f"değer={self.numeric(s.y)}")
        lines = [call(f"tablo = {self.source}{self.finite(s.x)}.select(", keys)]
        rest = self.chart["details"].get("other_categories")
        if rest:
            lines += [
                f"# En sık {s.top_n} kategori ayrı çizilir, kalanlar tek sütunda birleşir.",
                'sayım = tablo.group_by("kategori", maintain_order=True).len()',
                'sayım = sayım.sort("len", descending=True, maintain_order=True)',
                f'sık = pl.col("kategori").is_in(sayım["kategori"].head({s.top_n}).to_list())',
                "tablo = tablo.with_columns(",
                f'    kategori=pl.when(sık).then("kategori").otherwise(pl.lit("{OTHER}"))',
                ")",
            ]
        method = "drop_nulls().first" if s.aggregation == "reject" else s.aggregation
        value = "pl.len()" if counted else f'pl.col("değer").{method}()'
        lines.append(
            f"özet = tablo.group_by({', '.join(by)}, maintain_order=True)"
            f".agg(değer={value})"
        )
        if rest:
            lines.append(
                f'özet = özet.sort(pl.col("kategori") == "{OTHER}", maintain_order=True)'
            )
        if s.group:
            lines += [
                'özet = özet.pivot(on="grup", index="kategori", values="değer")',
                "yerler = np.arange(özet.height)",
                "seriler = özet.columns[1:]",
                "fig, ax = plt.subplots(figsize=(8, 5))",
                "for i, ad in enumerate(seriler):",
                "    kayma = (i - (len(seriler) - 1) / 2) * 0.8 / len(seriler)",
                "    boy = özet[ad].cast(pl.Float64).to_numpy()",
                "    ax.bar(yerler + kayma, boy, width=0.8 / len(seriler), label=ad)",
                "ax.legend()",
            ]
        else:
            lines += [
                "yerler = np.arange(özet.height)",
                "fig, ax = plt.subplots(figsize=(8, 5))",
                'ax.bar(yerler, özet["değer"].cast(pl.Float64).to_numpy())',
            ]
        return [
            *lines,
            'ax.set_xticks(yerler, özet["kategori"].to_list(), rotation=35, ha="right")',
            self.axes(self.name(s.x), self.measure()),
            self.used(),
            "print(özet)",
        ]

    def draw_line(self):
        s = self.spec
        dtype = self.table.types[s.x]
        if dtype.is_numeric():
            x = self.numeric(s.x)
        elif dtype == pl.Date or isinstance(dtype, pl.Datetime):
            x = self.table.col(s.x)
        else:
            raise NoTranslation
        keys = [f"yatay={x}", f"değer={self.numeric(s.y)}"]
        by = ['"yatay"']
        if s.group:
            keys.insert(0, f"grup={text_of(self.name(s.group), NO_GROUP)}")
            by.insert(0, '"grup"')
        method = "drop_nulls().first" if s.aggregation == "reject" else s.aggregation
        value = (
            "pl.len()" if s.aggregation == "count" else f'pl.col("değer").{method}()'
        )
        lines = [
            call(f"tablo = {self.source}.select(", keys)
            + '.drop_nulls(["yatay", "değer"])',
            f"özet = tablo.group_by({', '.join(by)}).agg(değer={value})",
            f"özet = özet.sort({', '.join(by)})",
            "fig, ax = plt.subplots(figsize=(8, 5))",
        ]
        if s.group:
            lines += [
                'for ad, parça in özet.partition_by("grup", as_dict=True).items():',
                '    x, y = parça["yatay"].to_list(), parça["değer"].to_list()',
                '    ax.plot(x, y, marker="o", label=ad[0])',
                "ax.legend()",
            ]
        else:
            lines.append(
                'ax.plot(özet["yatay"].to_list(), özet["değer"].to_list(), marker="o")'
            )
        if not dtype.is_numeric():
            lines.append("fig.autofmt_xdate()")
        return [
            *lines,
            self.axes(self.name(s.x), self.measure()),
            self.used(),
            'print("Çizilen satır:", tablo.height, " nokta:", özet.height)',
        ]

    def draw_scatter(self):
        s = self.spec
        keys = [f"yatay={self.numeric(s.x)}", f"dikey={self.numeric(s.y)}"]
        if s.group:
            keys.append(f"grup={text_of(self.name(s.group), NO_GROUP)}")
        lines = [
            call(f"tablo = {self.source}.select(", keys)
            + '.drop_nulls(["yatay", "dikey"])'
        ]
        details = self.chart["details"]
        total, size = details["valid_pairs"], ""
        if s.scatter_mode == "grid":
            grid, last = s.grid_bins, s.grid_bins - 1
            by = '"sütun", "satır"' + (', "grup"' if s.group else "")
            size = ', s=parça["boy"].to_numpy()'
            lines += [
                f"# Yakın noktalar {grid}×{grid} hücrede birleşir; nokta, hücrenin ortalamasıdır.",
                "def hücre_no(ad):",
                "    alt, üst = pl.col(ad).min(), pl.col(ad).max()",
                "    oran = (pl.col(ad) - alt) / (üst - alt)",
                f"    return (oran.fill_nan(0) * {grid}).cast(pl.Int64).clip(0, {last})",
                "",
                "",
                call(
                    "tablo = tablo.with_columns(",
                    ['sütun=hücre_no("yatay")', 'satır=hücre_no("dikey")'],
                ),
                call(
                    f"tablo = tablo.group_by({by}, maintain_order=True).agg(",
                    [
                        'pl.col("yatay").mean()',
                        'pl.col("dikey").mean()',
                        "boy=36 * pl.len().sqrt()",
                    ],
                ),
            ]
            note = f"# Uygulamadaki grafik: {total} satırın birleştiği hücreler"
        else:
            take = details["represented_rows"]
            if take < total:
                lines += [
                    f"# {total} satırdan eşit aralıklarla {take} nokta seçilir.",
                    f"tablo = tablo[[i * tablo.height // {take} for i in range({take})]]",
                ]
            note = f"# Uygulamadaki grafik: {take} nokta"
        lines.append("fig, ax = plt.subplots(figsize=(8, 5))")
        plot = f'ax.scatter(parça["yatay"], parça["dikey"], alpha=0.7{size}'
        if s.group:
            lines += [
                'for ad, parça in tablo.partition_by("grup", as_dict=True).items():',
                f"    {plot}, label=ad[0])",
                "ax.legend()",
            ]
        else:
            lines.append(plot.replace("parça", "tablo") + ")")
        return [
            *lines,
            self.axes(self.name(s.x), self.name(s.y)),
            note,
            'print("Çizilen nokta:", tablo.height)',
        ]

    def draw_missing(self):
        columns = names_list(self.name(c) for c in self.spec.columns)
        return [
            f"sütunlar = {columns}",
            f"oranlar = [{self.source}[ad].null_count() / {self.source}.height for ad in sütunlar]",
            "fig, ax = plt.subplots(figsize=(8, 5))",
            "ax.bar(range(len(sütunlar)), oranlar)",
            'ax.set_xticks(range(len(sütunlar)), sütunlar, rotation=35, ha="right")',
            "ax.set_ylim(0, 1)",
            self.axes("Sütun", "Eksik oranı"),
            self.used(),
            "print(dict(zip(sütunlar, oranlar)))",
        ]

    def draw_correlation(self):
        s = self.spec
        by_name = {self.name(c): self.numeric(c) for c in s.columns}
        order = self.chart["details"].get("labels") or list(by_name)
        lines = []
        if self.chart["details"].get("clustered"):
            lines.append("# Sütunlar uygulamadaki gibi benzerliğe göre dizildi.")
        return [
            *lines,
            f"sütunlar = {names_list(order)}",
            f"sayılar = {self.source}.select([sonlu(ad) for ad in sütunlar])",
            "# Her hücre, iki sütunun da dolu olduğu satırlarla hesaplanır.",
            "ilişki = pd.DataFrame(sayılar.to_dict(as_series=False), dtype=float)",
            f"ilişki = ilişki.corr(method={quote(s.correlation)})",
            "fig, ax = plt.subplots(figsize=(8, 6))",
            'resim = ax.imshow(ilişki.to_numpy(), vmin=-1, vmax=1, cmap="BrBG")',
            "fig.colorbar(resim, ax=ax)",
            'ax.set_xticks(range(len(sütunlar)), sütunlar, rotation=35, ha="right")',
            "ax.set_yticks(range(len(sütunlar)), sütunlar)",
            f"ax.set_title({quote(self.title)})",
            self.used(),
            "print(ilişki.round(3))",
        ]


def chart_code(chart, table, var, number):
    return Chart(chart, table, number).lines(var)


def chart_name(chart):
    kind = chart["spec"]["kind"]
    return KIND_NAMES.get(kind, kind)


# --- tests --------------------------------------------------------------------

SHORT = {
    "welch_t": "t",
    "paired_t": "t",
    "mann_whitney": "U",
    "wilcoxon": "W",
    "anova": "F",
    "welch_anova": "F",
    "kruskal": "H",
    "chi2": "Ki-kare",
    "fisher": "Örneklem odds oranı",
    "pearson": "r",
    "spearman": "rho",
}


def welch_t(p, spec):
    return [
        "a, b = gruplar.values()",
        f"sonuç = stats.ttest_ind(a, b, equal_var=False, alternative={p})",
        f"aralık = sonuç.confidence_interval({spec['confidence']!r})",
        "fark = a.mean() - b.mean()",
        "yayılım = np.sqrt(",
        "    ((len(a) - 1) * a.var(ddof=1) + (len(b) - 1) * b.var(ddof=1))",
        "    / (len(a) + len(b) - 2)",
        ")",
    ], [
        ("Ortalama farkı (ilk grup − ikinci grup)", "fark"),
        ("Farkın güven aralığı", "aralık.low, aralık.high"),
        ("Cohen d", "fark / yayılım"),
    ]


def paired_t(p, spec):
    return [
        f"sonuç = stats.ttest_rel(sonra, önce, alternative={p})",
        f"aralık = sonuç.confidence_interval({spec['confidence']!r})",
        "fark = sonra - önce",
    ], [
        ("Ortalama farkı (sonra − önce)", "fark.mean()"),
        ("Farkın güven aralığı", "aralık.low, aralık.high"),
        ("Cohen d", "fark.mean() / fark.std(ddof=1)"),
    ]


def mann_whitney(p, spec, algorithm):
    return [
        "a, b = gruplar.values()",
        f"sonuç = stats.mannwhitneyu(a, b, alternative={p}, method={quote(algorithm)})",
    ], [
        (
            "Sıra biserial korelasyonu",
            "2 * sonuç.statistic / (len(a) * len(b)) - 1",
        )
    ]


def wilcoxon(p, spec, algorithm):
    return [
        "fark = sonra - önce",
        call(
            "sonuç = stats.wilcoxon(",
            [
                "fark",
                'zero_method="wilcox"',
                "correction=False",
                f"alternative={p}",
                f"method={quote(algorithm)}",
            ],
        ),
        "fark = fark[fark != 0]",
        "sıralar = stats.rankdata(abs(fark))",
    ], [
        (
            "Sıra biserial korelasyonu",
            "(sıralar * np.sign(fark)).sum() / sıralar.sum()",
        )
    ]


def anova(p, spec, equal=True):
    return [
        f"sonuç = stats.f_oneway(*gruplar.values(), equal_var={equal})",
        "hepsi = np.concatenate(list(gruplar.values()))",
        "arası = sum(len(g) * (g.mean() - hepsi.mean()) ** 2 for g in gruplar.values())",
        "toplam = ((hepsi - hepsi.mean()) ** 2).sum()",
    ], [("Eta-kare", "arası / toplam")]


def kruskal(p, spec):
    return [
        "sonuç = stats.kruskal(*gruplar.values())",
        "n, k = sum(map(len, gruplar.values())), len(gruplar)",
    ], [("Epsilon-kare", "max(0, (sonuç.statistic - k + 1) / (n - k))")]


def chi2(p, spec, algorithm):
    options = ["çapraz", "correction=False"]
    lines = []
    if algorithm == "monte carlo":
        lines = [
            "# Bazı hücrelerde beklenen sayı 5'ten küçük; p değeri rastgele tablolarla bulunur.",
            "yöntem = stats.MonteCarloMethod(",
            f"    n_resamples=9999, rng=np.random.default_rng({int(spec.get('seed', 42))})",
            ")",
        ]
        options.append("method=yöntem")
    return [
        *lines,
        f"sonuç = stats.chi2_contingency({', '.join(options)})",
        "en_küçük = min(çapraz.shape) - 1",
    ], [("Cramér V", "np.sqrt(sonuç.statistic / (çapraz.sum() * en_küçük))")]


def fisher(p, spec):
    return [
        f"sonuç = stats.fisher_exact(çapraz, alternative={p})",
        'oran = stats.contingency.odds_ratio(çapraz, kind="conditional")',
        call(
            "aralık = oran.confidence_interval(",
            [f"confidence_level={spec['confidence']!r}", f"alternative={p}"],
        ),
    ], [
        ("Koşullu odds oranı", "oran.statistic"),
        ("Oranın güven aralığı", "aralık.low, aralık.high"),
    ]


def pearson(p, spec):
    return [
        f"sonuç = stats.pearsonr(a, b, alternative={p})",
        f"aralık = sonuç.confidence_interval({spec['confidence']!r})",
    ], [("r için güven aralığı", "aralık.low, aralık.high")]


def spearman(p, spec):
    return [f"sonuç = stats.spearmanr(a, b, alternative={p})"], []


def finite_group(table, ident):
    """Text that drops rows whose category itself is not a real number."""
    if table.types[ident].is_float():
        return f".filter({table.col(ident)}.is_finite())"
    return ""


def test_data(spec, table, source):
    """Lines that build the groups, pairs or table of the test."""
    path = spec["path"]
    if path == "categorical":
        a, b = spec["x"], spec["y"]
        if a == b:
            raise NoTranslation
        rows = source + finite_group(table, a) + finite_group(table, b)
        return [
            call(
                f"tablo = {rows}.select(",
                [f"satır={table.col(a)}", f"sütun={table.col(b)}"],
            )
            + ".drop_nulls()",
            'satırlar = sorted(tablo["satır"].unique().to_list(), key=str)',
            'sütunlar = sorted(tablo["sütun"].unique().to_list(), key=str)',
            "çiftler = tablo.rows()",
            "çapraz = [[çiftler.count((s, k)) for k in sütunlar] for s in satırlar]",
            "çapraz = np.array(çapraz)",
            "print(pd.DataFrame(çapraz, index=satırlar, columns=sütunlar))",
        ]
    ölçüm = f"sonlu({quote(table.name(spec['x']))})"
    if path == "numeric":
        return [
            call(
                f"tablo = {source}.select(",
                [f"a={ölçüm}", f"b=sonlu({quote(table.name(spec['y']))})"],
            )
            + ".drop_nulls()",
            'a, b = tablo["a"].to_numpy(), tablo["b"].to_numpy()',
        ]
    if path == "paired":
        phase = f"{table.col(spec['group'])}.cast(pl.String)"
        if not (
            table.types[spec["group"]] == pl.String
            or table.types[spec["group"]].is_integer()
        ):
            raise NoTranslation
        return [
            f"kişi, evre = {table.col(spec['key'])}, {phase}",
            call(
                f"önceki = {source}.filter(evre == {quote(spec['before'])}).select(",
                ["kişi=kişi", f"önce={ölçüm}"],
            ),
            call(
                f"sonraki = {source}.filter(evre == {quote(spec['after'])}).select(",
                ["kişi=kişi", f"sonra={ölçüm}"],
            ),
            "# Yalnız iki ölçümü de dolu olan kişiler karşılaştırılır.",
            'çiftler = önceki.join(sonraki, on="kişi", maintain_order="left").drop_nulls()',
            'önce, sonra = çiftler["önce"].to_numpy(), çiftler["sonra"].to_numpy()',
        ]
    rows = source + finite_group(table, spec["group"])
    return [
        call(
            "gruplar = ölçümler(",
            [rows, quote(table.name(spec["x"])), quote(table.name(spec["group"]))],
        )
    ]


METHODS = {
    "welch_t": welch_t,
    "paired_t": paired_t,
    "mann_whitney": mann_whitney,
    "wilcoxon": wilcoxon,
    "anova": anova,
    "welch_anova": lambda p, spec: anova(p, spec, False),
    "kruskal": kruskal,
    "chi2": chi2,
    "fisher": fisher,
    "pearson": pearson,
    "spearman": spearman,
}


def interval(ci):
    return f"{shown(ci['low'])} ile {shown(ci['high'])} arası"


def test_code(analysis, table, var):
    spec = analysis["spec"]
    method = spec["method"]
    if method not in METHODS or spec["path"] not in (
        "independent",
        "paired",
        "groups",
        "categorical",
        "numeric",
    ):
        raise NoTranslation
    head, source = scoped(
        table, var, "full" if spec["scope"] != "view" else "view", spec["view"]
    )
    primary = analysis["primary"]
    extra = []
    if method in ("mann_whitney", "wilcoxon", "chi2"):
        extra = [primary["details"]["p_algorithm"]]
    body, effects = METHODS[method](quote(spec["alternative"]), spec, *extra)
    effect = primary["effect"]
    told = [
        f"{SHORT[method]} = {shown(primary['statistic'])}",
        f"p = {shown(primary['p_value'])}",
    ]
    if effect["name"].split()[0] not in ("Pearson", "Spearman"):
        told.append(f"{effect['name']} = {shown(effect['value'])}")
    if effect.get("confidence_interval"):
        told.append("güven aralığı " + interval(effect["confidence_interval"]))
    lines = [
        *head,
        *test_data(spec, table, source),
        *body,
        "# Uygulamadaki sonuç: " + plain("; ".join(told)),
        f'print("{SHORT[method]} =", sonuç.statistic, " p =", sonuç.pvalue)',
        *[f'print("{name}:", {code})' for name, code in effects],
    ]
    if analysis.get("comparisons"):
        lines += ["", *pairwise(analysis)]
    if effect.get("bootstrap"):
        lines.append(
            "# Uygulamadaki önyükleme (bootstrap) güven aralığının kodu burada yok."
        )
    return lines


def pairwise(analysis):
    """Every pair of groups, with the chosen correction."""
    spec = analysis["spec"]
    rank = spec["method"] == "kruskal"
    lines = [
        "# Gruplar ikişer ikişer karşılaştırılıyor.",
        "çiftler, p_değerleri = list(combinations(gruplar, 2)), []",
        "for ilk, ikinci in çiftler:",
        "    a, b = gruplar[ilk], gruplar[ikinci]",
    ]
    if rank:
        lines += [
            "    eşitsiz = len(np.unique(np.concatenate([a, b]))) == len(a) + len(b)",
            "    kesin = eşitsiz and min(len(a), len(b)) <= 8",
            '    yol = "exact" if kesin else "asymptotic"',
            "    p_değerleri.append(stats.mannwhitneyu(a, b, method=yol).pvalue)",
        ]
    else:
        lines.append(
            "    p_değerleri.append(stats.ttest_ind(a, b, equal_var=False).pvalue)"
        )
    lines.append("p_değerleri = np.array(p_değerleri)")
    correction = spec["correction"]
    if correction == "bonferroni":
        lines.append("p_değerleri = np.minimum(1, p_değerleri * len(p_değerleri))")
    elif correction == "bh":
        lines.append("p_değerleri = stats.false_discovery_control(p_değerleri)")
    elif correction != "none":
        lines += [
            "# Holm düzeltmesi: en küçük p en çok sayıyla çarpılır.",
            "sıra = np.argsort(p_değerleri)",
            "katlar = np.arange(len(sıra), 0, -1)",
            "artan = np.maximum.accumulate(p_değerleri[sıra] * katlar)",
            "p_değerleri[sıra] = np.minimum(1, artan)",
        ]
    told = ", ".join(shown(c["p_adjusted"]) for c in analysis["comparisons"])
    return [
        *lines,
        f"# Uygulamadaki p değerleri: {told}",
        "for (ilk, ikinci), p in zip(çiftler, p_değerleri):",
        '    print(ilk, "ile", ikinci, "p =", p)',
    ]


# --- column summary -----------------------------------------------------------


def profile_code(profile, table, var):
    ident = profile["column_id"]
    if ident not in table.names or table.types[ident].is_nested():
        raise NoTranslation
    scope = "sample" if profile["scope"] == "sample" else "view"
    head, source = scoped(
        table,
        var,
        scope,
        dict(filters=profile.get("filters") or ()),
        profile["used_n"],
    )
    name = quote(table.name(profile["column_id"]))
    counts, numeric = profile["counts"], profile.get("numeric") or {}
    told = f"{counts['valid']} dolu, {counts['null']} boş"
    count = 'print("Dolu:", sütun.count(), " boş:", sütun.null_count())'
    if table.types[ident].is_float():
        told += f", {counts['nan'] + counts['positive_infinity'] + counts['negative_infinity']} tanımsız ya da sonsuz"
        count = (
            'print("Dolu:", sütun.is_finite().sum(), " boş:", sütun.null_count())\n'
            'print("Tanımsız ya da sonsuz:", (~sütun.is_finite()).sum())'
        )
    lines = [
        *head,
        f"sütun = {source}[{name}]",
        f"# Uygulamadaki sonuç: {told}, {profile['unique']} farklı değer",
        *count.split("\n"),
        'print("Farklı değer:", sütun.drop_nulls().n_unique())',
    ]
    if not numeric or numeric.get("suppressed") or numeric.get("mean") is None:
        return [*lines, "print(sütun.value_counts(sort=True).head(10))"]

    def told(key):
        value = numeric.get(key)
        return shown(None if value is None else float(value))

    return [
        *lines,
        f"değerler = {source}.select(sonlu({name})).drop_nulls().to_series()",
        "özet = {",
        '    "ortalama": değerler.mean(),',
        f'    "standart sapma": değerler.std(ddof={int(numeric["ddof"])}),',
        '    "en küçük": değerler.min(),',
        *[
            f'    "{label}": değerler.quantile({q}, "linear"),'
            for label, q in (
                ("alt çeyrek", 0.25),
                ("ortanca", 0.5),
                ("üst çeyrek", 0.75),
            )
        ],
        '    "en büyük": değerler.max(),',
        "}",
        f"# Uygulamadaki sonuç: ortalama {told('mean')}, standart sapma {told('std')}, ortanca {told('median')}",
        "print(özet)",
    ]
