"""scikit-learn script for one saved model run: same rows, same split, same settings.

Uygulama bu kodu çalıştırmaz; kullanıcı kopyalar ya da kaydeder. Metin yalnız yerel ekranda
gösterilir, paylaşım paketine girmez. Betik, uygulamanın ölçtüğü değerleri yanına yorum
olarak yazar; kullanıcı iki sonucu karşılaştırabilir.
"""

from veri_ufku.analytics.text_contracts import STOPWORDS, TextSpec
from veri_ufku.exports.cleaning_python import (
    NoTranslation,
    bare,
    call,
    has,
    listing,
    names_list,
    plain,
    quote,
)
from veri_ufku.modeling.family_contracts import (
    HIST_GRADIENT_DEFAULT_LEAF,
    OPTIONAL_FAMILIES,
    SCALED_FAMILIES,
    FamilyOptions,
)
from veri_ufku.operations.types import dtype_of

NATIVE = ("hist_gradient", *OPTIONAL_FAMILIES)
ENSEMBLES = ("bagging", "voting", "stacking")
SKLEARN = {
    "compose": ("ColumnTransformer",),
    "dummy": ("DummyClassifier", "DummyRegressor"),
    "ensemble": (
        "ExtraTreesClassifier",
        "ExtraTreesRegressor",
        "GradientBoostingClassifier",
        "GradientBoostingRegressor",
        "HistGradientBoostingClassifier",
        "HistGradientBoostingRegressor",
        "RandomForestClassifier",
        "RandomForestRegressor",
    ),
    "feature_extraction.text": ("TfidfVectorizer",),
    "feature_selection": ("VarianceThreshold",),
    "impute": ("IterativeImputer", "KNNImputer", "SimpleImputer"),
    "linear_model": (
        "ElasticNet",
        "Lasso",
        "LinearRegression",
        "LogisticRegression",
        "Ridge",
        "SGDClassifier",
        "SGDRegressor",
    ),
    "metrics": (
        "accuracy_score",
        "balanced_accuracy_score",
        "f1_score",
        "mean_absolute_error",
        "precision_recall_fscore_support",
        "r2_score",
        "root_mean_squared_error",
    ),
    "model_selection": (
        "GroupKFold",
        "GroupShuffleSplit",
        "KFold",
        "StratifiedKFold",
        "train_test_split",
    ),
    "naive_bayes": ("GaussianNB", "MultinomialNB"),
    "neighbors": ("KNeighborsClassifier", "KNeighborsRegressor"),
    "pipeline": ("Pipeline", "make_pipeline"),
    "preprocessing": (
        "FunctionTransformer",
        "MinMaxScaler",
        "OneHotEncoder",
        "OrdinalEncoder",
        "StandardScaler",
    ),
    "svm": ("SVC", "SVR"),
    "tree": ("DecisionTreeClassifier", "DecisionTreeRegressor"),
    "utils.class_weight": ("compute_sample_weight",),
}

HELPERS = {
    "sayı": '''
def sayı(sütun):
    """Sayı sütunu; boş ya da sonsuz değer NaN olur."""
    değerler = sütun.cast(pl.Float64).to_numpy().astype(float)
    return np.where(np.isfinite(değerler), değerler, np.nan)
''',
    "kategori": '''
def kategori(sütun):
    """Kategori sütunu; boş değer NaN olur."""
    değerler = [np.nan if v is None else str(v) for v in sütun.to_list()]
    return pd.Series(değerler, dtype=object)
''',
    "boş_mu": '''
def boş_mu(sütun):
    """Hücre boşsa 1, doluysa 0."""
    boş = sütun.is_null()
    if sütun.dtype.is_float():
        boş = boş | ~sütun.is_finite().fill_null(False)
    return boş.to_numpy().astype(float)
''',
    "UçDeğerİşareti": '''
class UçDeğerİşareti(BaseEstimator, TransformerMixin):
    """Uç değeri 1 ile işaretler; sınırları yalnız eğitim satırlarından öğrenir."""

    def __init__(self, çarpan=1.5):
        self.çarpan = çarpan

    def fit(self, X, y=None):
        değerler = np.asarray(X, dtype=float)
        q1, q3 = np.quantile(değerler[np.isfinite(değerler)], [0.25, 0.75])
        self.alt_ = q1 - self.çarpan * (q3 - q1)
        self.üst_ = q3 + self.çarpan * (q3 - q1)
        return self

    def transform(self, X):
        değerler = np.asarray(X, dtype=float)
        return ((değerler < self.alt_) | (değerler > self.üst_)).astype(float)
''',
    "KategoriTablosu": '''
class KategoriTablosu(BaseEstimator, TransformerMixin):
    """Kategori numaralarını modelin beklediği kategori sütunlarına çevirir."""

    def __init__(self, sütunlar):
        self.sütunlar = sütunlar

    def fit(self, X, y=None):
        self.adet_ = {i: int(np.nanmax(X[:, i])) + 1 for i in self.sütunlar}
        return self

    def transform(self, X):
        tablo = pd.DataFrame(X, columns=[f"f_{i}" for i in range(X.shape[1])])
        for i, adet in self.adet_.items():
            tablo[f"f_{i}"] = pd.Categorical(tablo[f"f_{i}"], categories=range(adet))
        return tablo
''',
    "KategoriMetni": '''
class KategoriMetni(BaseEstimator, TransformerMixin):
    """CatBoost kategoriyi yazı olarak ister."""

    def __init__(self, sütunlar):
        self.sütunlar = sütunlar

    def fit(self, X, y=None):
        return self

    def transform(self, X):
        tablo = pd.DataFrame(X)
        for i in self.sütunlar:
            tablo[i] = pd.Series(
                ["boş" if np.isnan(v) else f"kategori_{int(v)}" for v in X[:, i]],
                dtype=object,
            )
        return tablo
''',
    "SözcükTablosu": '''
class SözcükTablosu(BaseEstimator, TransformerMixin):
    """En sık sözcükleri yalnız eğitim satırlarından öğrenir, TF-IDF ağırlığı verir."""

    def __init__(self, en_çok):
        self.en_çok = en_çok

    def fit(self, X, y=None):
        sayım = Counter(s for metin in X for s in sözcükler(metin))
        seçilen = sorted(sayım, key=lambda s: (-sayım[s], s))[: self.en_çok]
        self.tablo_ = TfidfVectorizer(analyzer=sözcükler, vocabulary=sorted(seçilen))
        self.tablo_.fit(X)
        return self

    def transform(self, X):
        return self.tablo_.transform(X)
''',
}


def number(value):
    return repr(float(value)) if isinstance(value, float) else str(value)


def shown(value):
    return "hesaplanamadı" if value is None else f"{value:.6g}".replace(".", ",")


class ModelScript:
    def __init__(self, run, columns, path="", source=""):
        self.run = run
        # Tek başına betik dosyayı okur; bütün projenin betiğinde tablo zaten hazırdır.
        self.source = source or f"pl.read_parquet({quote(path)})"
        self.names = {c["id"]: c["name"] for c in columns}
        self.types = {c["id"]: dtype_of(c["type"]) for c in columns}
        self.prep = run["preparation_spec"]
        self.split = run["spec"]
        self.classification = self.prep["purpose"] == "classification"
        self.config = run.get("classification") or run.get("regression") or {}
        self.scored = bool(self.config)
        self.model = run.get("selected_model") or "baseline"
        options = self.config.get("family_options")
        self.options = FamilyOptions.from_dict(options) if options else None
        self.family = self.model not in (
            "baseline",
            "linear",
            "ridge",
            "forest",
            "logistic",
        )
        self.coded = self.classification and self.model in OPTIONAL_FAMILIES
        self.balanced = bool(
            self.classification
            and self.options
            and self.options.class_balance == "balanced"
        )
        self.weight = self.options.weight_column if self.options else ""
        self.classes = run.get("classes") or []
        self.binary = bool(run.get("classification")) and len(self.classes) == 2
        self.joint = None
        self.probability = self.model != "svm"
        cost = run["estimated_cost"]
        self.small = (
            min(
                [
                    *cost["fold_train_n"],
                    cost["train_n"],
                    cost["development_n"],
                ]
            )
            < 200
        )
        self.sized = self.small and self.model in ("hist_gradient", "lightgbm")

    # --- Girdiler ve hazırlık -------------------------------------------------

    def features(self):
        """[(column names in X, code lines, treatment)] in the order the model sees them."""
        steps = self.run["pipeline"]["steps"]
        native, out = self.model in NATIVE, []
        joint = next((s for s in steps if s["kind"] == "impute_joint"), None)
        for ident in self.prep["features"]:
            name = self.names[ident]
            cell = f"tablo[{quote(name)}]"
            own = [s for s in steps if ident in s["input_column_ids"]]
            kinds = {s["kind"]: s["parameters"] for s in own}
            fill = next(
                (
                    kinds[k]["strategy"]
                    for k in ("impute_numeric", "impute_category")
                    if k in kinds
                ),
                None,
            )
            scale = next(
                (k for k in ("standard_scale", "minmax_scale") if k in kinds), None
            )
            category = "encode_onehot" in kinds or "encode_ordinal" in kinds
            if self.family:
                fill = self.prep.get(
                    "categorical_imputation" if category else "numeric_imputation"
                )
                fill = None if fill == "none" or native else fill
                scale = self.family_scale()
            if category:
                order = kinds.get("encode_ordinal", {}).get("order")
                how = (
                    ("kod",)
                    if native
                    else ("sıra", tuple(str(v) for v in order))
                    if "encode_ordinal" in kinds
                    else ("sütun",)
                )
                out.append(
                    ([name], [f"kategori({cell})"], ("kategori", fill, *how)),
                )
            elif "calendar" in kinds:
                parts = [
                    ("yıl", "year"),
                    ("ay", "month"),
                    ("haftanın günü", "weekday"),
                ]
                minus = {"weekday": " - 1"}
                out.append(
                    (
                        [f"{name} · {label}" for label, _ in parts],
                        [
                            f"sayı({cell}.dt.{part}(){minus.get(part, '')})"
                            for _, part in parts
                        ],
                        ("sayı", "ortak" if joint else fill, scale),
                    )
                )
            else:
                out.append(
                    (
                        [name],
                        [f"sayı({cell})"],
                        ("sayı", "ortak" if joint else fill, scale),
                    )
                )
            # Ek işaret sütunları, plandaki sırayla ve ilgili sütunun hemen ardından gelir.
            for s in own:
                if s["kind"] == "outlier_iqr_mark":
                    label = f"{name} · uç değer"
                    out.append(
                        (
                            [label],
                            [f"sayı({cell})"],
                            ("uç", number(float(s["parameters"]["multiplier"]))),
                        )
                    )
                elif s["kind"] == "missing_indicator":
                    out.append(([f"{name} · boş mu"], [f"boş_mu({cell})"], ("aynen",)))
        self.joint = joint
        return out

    def family_scale(self):
        o = self.options
        if self.model in NATIVE or self.model == "multinomial_nb":
            return None
        if o.scaling == "minmax":
            return "minmax_scale"
        if o.scaling == "standard" or o.scaling == "auto" and self.scaled(self.model):
            return "standard_scale"
        return None

    @staticmethod
    def scaled(method):
        return method in SCALED_FAMILIES

    def treatment(self, kind, group):
        """Transformer code for one group of columns."""
        parts = []
        if kind[0] == "aynen":
            return '"passthrough"'
        if kind[0] == "uç":
            return f"UçDeğerİşareti({kind[1]})"
        fill = kind[1]
        if fill == "ortak":
            p = self.joint["parameters"]
            parts.append(
                f"KNNImputer(n_neighbors={p['neighbors']})"
                if p["strategy"] == "knn"
                else f"IterativeImputer(max_iter={p['iterations']}, random_state={p['seed']})"
            )
        elif fill:
            parts.append(f"SimpleImputer(strategy={quote(fill)})")
        if kind[0] == "sayı":
            if kind[2] == "standard_scale":
                sparse = self.family and self.options.matrix == "sparse"
                parts.append(f"StandardScaler({'with_mean=False' if sparse else ''})")
            elif kind[2] == "minmax_scale":
                parts.append("MinMaxScaler()")
        elif kind[2] == "sütun":
            parts.append('OneHotEncoder(handle_unknown="ignore", sparse_output=False)')
        elif kind[2] == "sıra":
            orders = [names_list(g[3]) for g in group]
            parts.append(f"OrdinalEncoder(categories={listing(orders)})")
        else:
            parts.append(
                call(
                    "OrdinalEncoder(",
                    [
                        'handle_unknown="use_encoded_value"',
                        "unknown_value=np.nan",
                    ],
                )
            )
        if not parts:
            return '"passthrough"'
        return parts[0] if len(parts) == 1 else call("make_pipeline(", parts)

    def grouped(self, features):
        """Neighbours with the same treatment share one line; order is kept."""
        groups = []
        for columns, _, kind in features:
            key = kind[:3] if kind[0] == "kategori" else kind
            if self.linear_order() or key[1:2] == ("ortak",):
                found = next((g for g in groups if g[0] == key), None)
            else:
                found = groups[-1] if groups and groups[-1][0] == key else None
            if found is None:
                groups.append((key, list(columns), [kind]))
            else:
                found[1].extend(columns)
                found[2].append(kind)
        for key, columns, _ in groups:
            if key[1:2] == ("ortak",):
                # Komşu uzaklıkları uygulamadaki sütun sırasıyla toplanır.
                columns.sort(key=self.joint_position)
        return groups

    def joint_position(self, column):
        order = [self.names[i] for i in self.joint["input_column_ids"]]
        return order.index(column if column in order else column.rsplit(" · ", 1)[0])

    def linear_order(self):
        """Column order cannot change these models beyond rounding."""
        return self.model in ("baseline", "linear", "ridge", "logistic")

    def reordered(self, features, groups):
        return not self.linear_order() and [c for f in features for c in f[0]] != [
            c for g in groups for c in g[1]
        ]

    # --- Model ----------------------------------------------------------------

    def estimator(self, method, seed="TOHUM"):
        c, o, cls = self.config, self.options, self.classification
        kind = "Classifier" if cls else "Regressor"
        if method == "baseline":
            strategy = f"strategy={quote(self.run['baseline'])}"
            extra = [f"random_state={seed}"] if cls else []
            return call(f"Dummy{kind}(", [strategy, *extra])
        if method == "linear":
            return "LinearRegression()"
        if method == "ridge":
            return f"Ridge(alpha={number(c['alpha'])})"
        if method == "logistic":
            penalty = c.get("penalty", "l2")
            extra = (
                ["l1_ratio=1.0", 'solver="saga"', "max_iter=2000"]
                if penalty == "l1"
                else ["max_iter=500"]
            )
            strength = "np.inf" if penalty == "none" else number(c["C"])
            return call(
                "LogisticRegression(", [f"C={strength}", *extra, f"random_state={seed}"]
            )
        if method == "forest":
            return call(
                f"RandomForest{kind}(",
                [
                    f"n_estimators={c['trees']}",
                    f"max_depth={c['depth']}",
                    "min_samples_leaf=2",
                    f"random_state={seed}",
                ],
            )
        state = f"random_state={seed}"
        ratio = f"l1_ratio={number(o.l1_ratio)}"
        steps = f"max_iter={o.max_iter}"
        if method in ("elasticnet", "lasso"):
            if cls:
                share = ratio if method == "elasticnet" else "l1_ratio=1.0"
                return call(
                    "LogisticRegression(",
                    [f"C={number(o.C)}", share, 'solver="saga"', steps, state],
                )
            return call(
                "ElasticNet(" if method == "elasticnet" else "Lasso(",
                [
                    f"alpha={number(o.alpha)}",
                    *([ratio] if method == "elasticnet" else []),
                    steps,
                    state,
                ],
            )
        if method == "sgd":
            return call(
                f"SGD{kind}(",
                [
                    *(['loss="log_loss"'] if cls else []),
                    'penalty="elasticnet"',
                    f"alpha={number(o.alpha)}",
                    ratio,
                    steps,
                    "tol=1e-4",
                    state,
                ],
            )
        depth = f"max_depth={o.depth}"
        rate = f"learning_rate={number(o.learning_rate)}"
        trees = f"n_estimators={o.trees}"
        if method == "decision_tree":
            return call(f"DecisionTree{kind}(", [depth, "min_samples_leaf=2", state])
        if method == "random_forest":
            share = "None" if o.max_features == "all" else quote(o.max_features)
            return call(
                f"RandomForest{kind}(",
                [trees, depth, f"max_features={share}", "min_samples_leaf=2", state],
            )
        if method == "extra_trees":
            return call(
                f"ExtraTrees{kind}(", [trees, depth, "min_samples_leaf=2", state]
            )
        if method == "gradient_boosting":
            return call(f"GradientBoosting{kind}(", [trees, depth, rate, state])
        leaf = (
            "max(2, min(20, satır_sayısı // 10))"
            if self.sized
            else str(HIST_GRADIENT_DEFAULT_LEAF)
        )
        if method == "hist_gradient":
            return call(
                f"HistGradientBoosting{kind}(",
                [
                    f"max_iter={o.trees}",
                    "max_leaf_nodes=15",
                    depth,
                    f"min_samples_leaf={leaf}",
                    rate,
                    f"categorical_features={self.categories}"
                    if self.categories
                    else "categorical_features=None",
                    "early_stopping=False",
                    state,
                ],
            )
        if method == "svm":
            shape = [
                f"C={number(o.C)}",
                f"kernel={quote(o.kernel)}",
                f"gamma={quote(o.gamma)}",
                steps,
            ]
            return call("SVC(", [*shape, state]) if cls else call("SVR(", shape)
        if method == "knn":
            return f'KNeighbors{kind}(n_neighbors={o.neighbors}, algorithm="brute")'
        if method == "gaussian_nb":
            return "GaussianNB()"
        if method == "multinomial_nb":
            return f"MultinomialNB(alpha={number(o.alpha)})"
        if method == "xgboost":
            return call(
                f"XGB{kind}(",
                [
                    trees,
                    depth,
                    rate,
                    state,
                    "n_jobs=1",
                    'tree_method="hist"',
                    "enable_categorical=True",
                ],
            )
        if method == "lightgbm":
            return call(
                f"LGBM{kind}(",
                [
                    trees,
                    depth,
                    rate,
                    f"min_child_samples={leaf}",
                    state,
                    "n_jobs=1",
                    "verbosity=-1",
                ],
            )
        if method == "catboost":
            return call(
                f"CatBoost{kind}(",
                [
                    f"iterations={o.trees}",
                    f"depth={o.depth}",
                    rate,
                    f"random_seed={seed}",
                    "thread_count=1",
                    f"cat_features={self.categories}",
                    "verbose=False",
                    "allow_writing_files=False",
                ],
            )
        raise NoTranslation

    def pipeline(self, method, features):
        """Pipeline(...) text for one learner, preparation included."""
        steps = []
        if self.prep.get("text"):
            steps.append(
                f'("sözcükler", SözcükTablosu(en_çok={self.text.max_features}))'
            )
        else:
            groups = self.grouped(features)
            rows = []
            for i, (_, columns, kinds) in enumerate(groups, 1):
                code = self.treatment(kinds[0], kinds)
                rows.append(
                    call("(", [quote(f"grup {i}"), code, names_list(columns)], ")")
                )
            steps.append(
                call(
                    "(",
                    [
                        '"hazırlık"',
                        "ColumnTransformer(" + block(rows) + ")",
                    ],
                )
            )
            if self.prep.get("selection") == "variance":
                steps.append('("sabit sütunları at", VarianceThreshold())')
            if self.family and self.options.matrix == "sparse":
                steps.append('("seyrek tablo", FunctionTransformer(csr_matrix))')
            if self.categories and method in ("xgboost", "lightgbm"):
                steps.append(f'("kategoriler", KategoriTablosu({self.categories}))')
            if self.categories and method == "catboost":
                steps.append(f'("kategoriler", KategoriMetni({self.categories}))')
        seed = "tohum" if self.model in ENSEMBLES else "TOHUM"
        steps.append(call("(", ['"model"', self.estimator(method, seed)]))
        return "Pipeline(" + block(steps) + ")"

    # --- Bölümler -------------------------------------------------------------

    def data(self, features):
        spec, names = self.prep, self.names
        target = names[spec["target"]]
        cell = f"pl.col({quote(target)})"
        keep = [f"{cell}.is_not_null()"]
        if self.types[spec["target"]].is_float():
            keep.append(f"{cell}.is_finite()")
        lines = [
            "# 1. Veri: modelin eğitildiği tablo",
            f"tablo = {self.source}",
            "# Hedefi boş olan satırlar eğitime girmez.",
            "tablo = tablo.filter(" + ", ".join(keep) + ")",
            "",
        ]
        lines += [
            "",
            "def girdiler(tablo):",
            '    """Modelin gördüğü sütunlar. Hedef burada yoktur."""',
        ]
        if spec.get("text"):
            name = quote(names[self.text.column])
            lines.append(
                f'    return pd.Series([v or "" for v in tablo[{name}].to_list()], dtype=object)'
            )
        else:
            lines += ["    return pd.DataFrame(", "        {"]
            for columns, code, _ in features:
                lines += [
                    f"            {quote(c)}: {v}," for c, v in zip(columns, code)
                ]
            lines += ["        }", "    )"]
        lines += ["", "", "X = girdiler(tablo)"]
        if not self.classification:
            lines.append(f"y = sayı(tablo[{quote(target)}])")
        elif self.coded:
            lines += [
                f"etiketler = np.array([str(v) for v in tablo[{quote(target)}].to_list()])",
                "SINIFLAR, y = np.unique(etiketler, return_inverse=True)  # y: sınıfın sıra numarası",
            ]
        else:
            lines += [
                f"y = np.array([str(v) for v in tablo[{quote(target)}].to_list()])",
                "SINIFLAR = np.unique(y)",
            ]
        if self.weight:
            lines.append(f"ağırlıklar = sayı(tablo[{quote(names[self.weight])}])")
        return lines

    def splits(self):
        s, method = self.split, self.run["plan"]["method"]
        test, val, folds = s["test_fraction"], s["validation_fraction"], s["folds"]
        share = f"{number(val)} / (1 - {number(test)})"
        head = ["", "# 2. Bölme: uygulamadaki satırların aynısı"]
        if method in ("random", "stratified"):
            strat = method == "stratified"
            a = ", stratify=y" if strat else ""
            b = ", stratify=y[geliştirme]" if strat else ""
            fold = "StratifiedKFold" if strat else "KFold"
            return head + [
                "geliştirme, son_sınav = train_test_split(",
                f"    np.arange(len(y)), test_size={number(test)}, random_state=TOHUM{a}",
                ")",
                "eğitim, doğrulama = train_test_split(",
                f"    geliştirme, test_size={share}, random_state=TOHUM{b}",
                ")",
                f"parçalayıcı = {fold}({folds}, shuffle=True, random_state=TOHUM)",
                "parçalar = [",
                "    (geliştirme[a], geliştirme[b])",
                "    for a, b in parçalayıcı.split(geliştirme, y[geliştirme])",
                "]",
            ]
        if method == "group":
            name = quote(self.names[self.prep["group"]])
            return head + [
                "# Aynı grubun satırları hep aynı bölümde kalır.",
                f"gruplar = np.array(tablo[{name}].to_list(), dtype=object)",
                "",
                "",
                "def gruplu_böl(satırlar, pay):",
                "    bölücü = GroupShuffleSplit(1, test_size=pay, random_state=TOHUM)",
                "    a, b = next(bölücü.split(satırlar, groups=gruplar[satırlar]))",
                "    return satırlar[a], satırlar[b]",
                "",
                "",
                f"geliştirme, son_sınav = gruplu_böl(np.arange(len(y)), {number(test)})",
                f"eğitim, doğrulama = gruplu_böl(geliştirme, {share})",
                "parçalar = [",
                "    (geliştirme[a], geliştirme[b])",
                f"    for a, b in GroupKFold({folds}).split(",
                "        geliştirme, groups=gruplar[geliştirme]",
                "    )",
                "]",
            ]
        name = quote(self.names[self.prep["time"]])
        lines = head + [
            "# Eski satırlarla öğrenilir, yeni satırlarla sınanır.",
            f'zaman = tablo[{name}].cast(pl.Datetime("us")).dt.timestamp("us").to_numpy() / 1e6',
            f"UFUK = {number(s['horizon_seconds'])}  # saniye: tahminin kaç saniye sonrası için yapıldığı",
            "",
        ]
        if method == "time":
            lines += [
                "# Aynı andaki satırlar birbirinden ayrılmaz.",
                'sıra = np.argsort(zaman, kind="stable")',
                "_, başlangıç = np.unique(zaman[sıra], return_index=True)",
                "birimler = np.split(sıra, başlangıç[1:])",
            ]
        else:
            group = quote(self.names[self.prep["group"]])
            lines += [
                "# Tarihleri çakışan gruplar birbirinden ayrılmaz.",
                "satırlar = {}",
                f"for i, grup in enumerate(tablo[{group}].to_list()):",
                "    satırlar.setdefault(grup, []).append(i)",
                "aralıklar = sorted(",
                "    (min(zaman[s]), max(zaman[s]) + UFUK, str(grup), grup)",
                "    for grup, s in satırlar.items()",
                ")",
                "birimler, bitiş = [], None",
                "for ilk, son, _, grup in aralıklar:",
                "    if bitiş is None or ilk > bitiş:",
                "        birimler.append([])",
                "        bitiş = son",
                "    birimler[-1].extend(satırlar[grup])",
                "    bitiş = max(bitiş, son)",
                "birimler = [np.array(b) for b in birimler]",
            ]
        return lines + [
            "",
            "",
            "def geçmiş(satırlar, sınanan):",
            '    """Sonucu, sınanan ilk andan önce belli olan satırlar."""',
            "    return satırlar[zaman[satırlar] + UFUK < zaman[sınanan].min()]",
            "",
            "",
            f"sınav_adedi = max(1, int(np.ceil(len(birimler) * {number(test)})))",
            f"doğrulama_adedi = max(1, int(np.ceil(len(birimler) * {number(val)})))",
            "kalan = birimler[:-sınav_adedi]",
            "son_sınav = np.concatenate(birimler[-sınav_adedi:])",
            "geliştirme = geçmiş(np.concatenate(kalan), son_sınav)",
            "doğrulama = np.concatenate(kalan[-doğrulama_adedi:])",
            "eğitim = geçmiş(np.concatenate(kalan[:-doğrulama_adedi]), doğrulama)",
            "doğrulama = doğrulama[np.isin(doğrulama, geliştirme)]",
            "parçalar = []",
            f"dilimler = np.array_split(np.arange(len(kalan)), {folds} + 1)",
            "for dilim in dilimler[1:]:",
            "    b = np.concatenate([kalan[i] for i in dilim])",
            "    a = geçmiş(np.concatenate(kalan[: dilim[0]]), b)",
            "    parçalar.append((a[np.isin(a, geliştirme)], b[np.isin(b, geliştirme)]))",
        ]

    def weights(self, rows, target):
        """Sample weight expression, or empty text."""
        parts = []
        if self.weight:
            parts.append(f"ağırlıklar[{rows}]")
        if self.balanced:
            parts.append(f'compute_sample_weight("balanced", {target})')
        return " * ".join(parts)

    def training(self, features):
        size = "satır_sayısı" if self.sized else ""
        weight = self.weights("satırlar", "y[satırlar]")
        fit = "X.iloc[satırlar], y[satırlar]"
        if self.model not in ENSEMBLES:
            built = self.pipeline(self.model, features).replace("\n", "\n    ")
            call_size = "len(satırlar)" if self.sized else ""
            lines = [
                "",
                "",
                "# 3. Model: hazırlık ayarları da yalnız eğitim satırlarından öğrenilir",
                f"def model_kur({size}):",
                f"    return {built}",
                "",
                "",
                "def eğit(satırlar):",
                f"    model = model_kur({call_size})",
            ]
            if weight:
                lines += [
                    f"    ağırlık = {weight}",
                    f"    return model.fit({fit}, model__sample_weight=ağırlık)",
                ]
            else:
                lines.append(f"    return model.fit({fit})")
            return [*lines, *self.prediction()]
        return [*self.ensemble(features, weight, fit), *self.prediction()]

    def ensemble(self, features, weight, fit):
        cls = self.classification
        members = (
            [("ağaç_kur", "decision_tree")]
            if self.model == "bagging"
            else [("doğrusal_kur", "elasticnet"), ("ağaç_kur", "decision_tree")]
        )
        lines = [
            "",
            "",
            "# 3. Model: hazırlık ayarları da yalnız eğitim satırlarından öğrenilir",
        ]
        chosen = self.model
        for name, method in members:
            # Bileşenler, tek başına kullanıldıklarındaki hazırlığı kullanır.
            self.model = method
            own = self.features()
            text = self.member(method, own).replace("\n", "\n    ")
            lines += [f"def {name}(tohum):", f"    return {text}", "", ""]
        self.model = chosen
        lines += ["def üye_eğit(kur, satırlar, tohum):"]
        if weight:
            lines += [
                f"    ağırlık = {weight}",
                f"    return kur(tohum).fit({fit}, model__sample_weight=ağırlık)",
            ]
        else:
            lines.append(f"    return kur(tohum).fit({fit})")
        if cls:
            lines += [
                "",
                "",
                "def üye_tahmini(üye, girdi):",
                '    """Sınıf olasılıkları; üyenin görmediği sınıf 0 alır."""',
                "    sonuç = np.zeros((len(girdi), len(SINIFLAR)))",
                "    sonuç[:, np.searchsorted(SINIFLAR, üye.classes_)] = üye.predict_proba(girdi)",
                "    return sonuç",
            ]
        member = "üye_tahmini({0}, {1})" if cls else "{0}.predict({1})"
        lines += ["", ""]
        if chosen == "bagging":
            return lines + [
                "def eğit(satırlar):",
                '    """Her biri satırların farklı bir çekilişini gören 10 ağaç."""',
                "    rastgele = np.random.default_rng(TOHUM)",
                "    üyeler = []",
                "    for i in range(10):",
                "        çekiliş = rastgele.integers(0, len(satırlar), len(satırlar))",
                "        üyeler.append(üye_eğit(ağaç_kur, satırlar[çekiliş], TOHUM + i + 1))",
                "    return üyeler",
                *self.mean(member),
            ]
        kinds = "(doğrusal_kur, ağaç_kur)"
        train = [
            f"        üye_eğit(kur, satırlar, TOHUM + i + 1) for i, kur in enumerate({kinds})",
        ]
        if chosen == "voting":
            return lines + [
                "def eğit(satırlar):",
                "    return [",
                *train,
                "    ]",
                *self.mean(member),
            ]
        k = self.options.inner_folds
        if self.split["structure"] == "group":
            inner = f"GroupKFold({k})"
            groups = ", groups=gruplar[satırlar]"
        else:
            inner = f"{'StratifiedKFold' if cls else 'KFold'}({k}, shuffle=True, random_state=TOHUM)"
            groups = ""
        meta = (
            "LogisticRegression(max_iter=5000, random_state=TOHUM)"
            if cls
            else "Ridge(alpha=1.0)"
        )
        part = member.format("üye_eğit(kur, a, TOHUM + kat + 1)", "X.iloc[b]")
        width = "2 * len(SINIFLAR)" if cls else "2"
        out = "predict_proba" if cls else "predict"
        name = "olasılıklar" if cls else "tahmin_et"
        return lines + [
            "def eğit(satırlar):",
            '    """Son model, üyelerin görmediği satırlardaki tahminlerinden öğrenir."""',
            f"    ara = np.zeros((len(satırlar), {width}))",
            f"    bölücü = {inner}",
            f"    for kat, (i, j) in enumerate(bölücü.split(satırlar, y[satırlar]{groups})):",
            "        a, b = satırlar[i], satırlar[j]",
            "        ara[j] = np.column_stack(",
            f"            [{part} for kur in {kinds}]",
            "        )",
            f"    son = {meta}.fit(ara, y[satırlar])",
            "    üyeler = [",
            *train,
            "    ]",
            "    return üyeler, son",
            "",
            "",
            f"def {name}(model, girdi):",
            "    üyeler, son = model",
            f"    ara = np.column_stack([{member.format('ü', 'girdi')} for ü in üyeler])",
            f"    return son.{out}(ara)",
        ]

    def member(self, method, features):
        """One ensemble member keeps the seed argument of its builder."""
        text = self.pipeline(method, features)
        return text.replace("random_state=TOHUM", "random_state=tohum")

    def mean(self, member):
        name = "olasılıklar" if self.classification else "tahmin_et"
        return [
            "",
            "",
            f"def {name}(model, girdi):",
            f"    return np.mean([{member.format('ü', 'girdi')} for ü in model], axis=0)",
        ]

    def prediction(self):
        """tahmin_et(model, girdi) for every kind of target."""
        ensemble = self.model in ENSEMBLES
        if not self.classification:
            return (
                []
                if ensemble
                else [
                    "",
                    "",
                    "def tahmin_et(model, girdi):",
                    "    return model.predict(girdi)",
                ]
            )
        source = (
            "olasılıklar(model, girdi)" if ensemble else "model.predict_proba(girdi)"
        )
        if self.binary and self.probability:
            positive = self.run["decision"]["positive_class"]
            other = next(c for c in self.classes if c != positive)
            label = plain(positive).replace("\\", "/").replace('"', "'")
            if self.coded:
                column = str(self.classes.index(positive))
                pair = f"{column}, {self.classes.index(other)}"
            else:
                column = str(self.classes.index(positive))
                pair = f"{quote(positive)}, {quote(other)}"
            return [
                "",
                "",
                "def tahmin_et(model, girdi, eşik=0.5):",
                f'    """Olasılığı eşiğe ulaşan satır “{label}” sayılır."""',
                f"    olasılık = {source}[:, {column}]",
                f"    return np.where(olasılık >= eşik, {pair})",
            ]
        body = (
            f"    return SINIFLAR[np.argmax({source}, axis=1)]"
            if ensemble
            else "    return np.asarray(model.predict(girdi)).ravel()"
        )
        return ["", "", "def tahmin_et(model, girdi):", body]

    def scores(self):
        """Function that prints the same measures as the app."""
        lines = ["", "", "# 4. Ölçüm"]
        threshold = self.binary and self.probability
        extra = ", eşik=0.5" if threshold else ""
        use = ", eşik" if threshold else ""
        lines += [
            f"def değerlendir(eğitilen, sınanan{extra}):",
            "    model = eğit(eğitilen)",
            f"    tahmin = tahmin_et(model, X.iloc[sınanan]{use})",
            "    gerçek = y[sınanan]",
        ]
        if not self.classification:
            lines += [
                "    return {",
                '        "Ortalama mutlak hata (MAE)": mean_absolute_error(gerçek, tahmin),',
                '        "Tipik hata (RMSE)": root_mean_squared_error(gerçek, tahmin),',
                *(
                    ['        "Açıklanan pay (R²)": r2_score(gerçek, tahmin),']
                    if self.scored
                    else []
                ),
                "    }",
            ]
            return lines
        if not self.scored:
            return lines + [
                "    return {",
                '        "Doğruluk": accuracy_score(gerçek, tahmin),',
                '        "Dengeli doğruluk": balanced_accuracy_score(gerçek, tahmin),',
                '        "F1": f1_score(gerçek, tahmin, average="macro", zero_division=0),',
                "    }",
            ]
        averaging = self.config["averaging"]
        labels = "range(len(SINIFLAR))" if self.coded else "SINIFLAR"
        args = ["gerçek", "tahmin", f"average={quote(averaging)}", "zero_division=0"]
        if averaging == "binary":
            positive = self.run["decision"]["positive_class"]
            args.insert(
                2,
                "pos_label="
                + (
                    str(self.classes.index(positive)) if self.coded else quote(positive)
                ),
            )
        else:
            args.insert(2, f"labels={labels}")
        measured = call("precision_recall_fscore_support(", args).replace(
            "\n", "\n    "
        )
        return lines + [
            f"    kesinlik, duyarlılık, f1, _ = {measured}",
            "    return {",
            '        "Doğruluk": accuracy_score(gerçek, tahmin),',
            '        "Kesinlik": kesinlik,',
            '        "Duyarlılık": duyarlılık,',
            '        "F1": f1,',
            "    }",
        ]

    def results(self):
        run = self.run
        final = run["mode"] == "final"
        names = (
            ["Doğruluk", "Kesinlik", "Duyarlılık", "F1"]
            if self.classification and self.scored
            else ["Doğruluk", "Dengeli doğruluk", "F1"]
            if self.classification
            else ["MAE", "RMSE", "R²"]
        )

        def told(metrics, key="value"):
            return ", ".join(
                f"{n} {shown(m[key])}" for n, m in zip(names, metrics) if m is not None
            )

        lines = ["", ""]
        threshold = (run.get("decision") or {}).get("threshold", 0.5)
        chosen = self.binary and self.probability and threshold != 0.5
        cut = f", eşik={number(float(threshold))}" if chosen else ""
        if final:
            lines += [
                "# Son sınav: model geliştirme satırlarının tamamıyla eğitilir.",
                f"# Uygulamadaki sonuç: {told(run['evaluations'][0]['metrics'])}",
                f'print("Son sınav:", değerlendir(geliştirme, son_sınav{cut}))',
                "",
                "model = eğit(geliştirme)",
            ]
        else:
            held = run["evaluations"][0]["metrics"]
            by_name = {m["metric"]: m for m in run["cv_summary"]}
            means = [by_name.get(m["metric"]) for m in held]
            lines += [
                "sonuçlar = pd.DataFrame([değerlendir(a, b) for a, b in parçalar])",
                f"# Uygulamadaki sonuç: {told(means, 'mean')}",
                'print("Parçaların ortalaması:", sonuçlar.mean().to_dict())',
                "",
                f"# Uygulamadaki sonuç: {told(held)}",
                'print("Doğrulama kısmı:", değerlendir(eğitim, doğrulama))',
            ]
            if chosen:
                tuned = run["decision_validation"]["metrics"]
                lines += [
                    f"# Karar eşiği {shown(threshold)} ile uygulamadaki sonuç: {told(tuned)}",
                    f'print("Seçilen eşikle:", değerlendir(eğitim, doğrulama{cut}))',
                ]
            lines += [
                "",
                "# Son sınav bir kez yapılır; model seçimi bitince alttaki satırı aç.",
                f'# print("Son sınav:", değerlendir(geliştirme, son_sınav{cut}))',
                "",
                "model = eğit(eğitim)",
            ]
        use = f"tahmin_et(model, girdiler(yeni){cut})"
        if self.coded:
            use = f"SINIFLAR[{use}]"
        return [
            *lines,
            "",
            "# 5. Yeni veride tahmin: aynı sütunları taşıyan bir dosya oku",
            '# yeni = pl.read_csv("yeni.csv", try_parse_dates=True)',
            f"# print({use})",
            "",
        ]

    def text_helper(self):
        """sözcükler(metin): the app's own tokenizer, with this run's settings."""
        t = self.text
        stops = [*STOPWORDS[t.stopwords], *t.custom_stopwords.split()]
        lines = [
            "def parçala(metin):",
            '    """Metni küçük harfli sözcüklere ayırır."""',
            f"    metin = unicodedata.normalize({quote(t.normalization)}, metin)",
        ]
        if t.lowercase:
            if t.language == "tr":
                lines.append(
                    '    metin = metin.replace("I", "ı").replace("İ", "i").casefold()'
                )
            else:
                lines.append("    metin = metin.casefold()")
        else:
            lines[1] = '    """Metni sözcüklere ayırır."""'
        kinds = "LMN" if t.numbers else "LM"
        lines += [
            "    harfler = [",
            f'        h if unicodedata.category(h)[0] in "{kinds}" else " " for h in metin',
            "    ]",
            '    return "".join(harfler).split(" ")',
            "",
            "",
        ]
        if stops:
            lines.append(
                "ATLANANLAR = {s for v in "
                + names_list(stops)
                + " for s in parçala(v)}"
            )
            lines += ["", ""]
        rule = "s and s not in ATLANANLAR" if stops else "s"
        lines += [
            "def sözcükler(metin):",
            f"    liste = [s for s in parçala(metin) if {rule}]",
        ]
        if (t.ngram_min, t.ngram_max) == (1, 1):
            lines[-1] = lines[-1].replace("liste =", "return")
        else:
            lines += [
                "    return [",
                '        " ".join(liste[i : i + n])',
                f"        for n in range({t.ngram_min}, {t.ngram_max} + 1)",
                "        for i in range(len(liste) - n + 1)",
                "    ]",
            ]
        return "\n".join(lines)

    def parts(self):
        """(comments, helper text or "", [data, splits, training, scores, results])."""
        self.text = (
            TextSpec.from_dict(self.prep["text"]) if self.prep.get("text") else None
        )
        features = [] if self.text else self.features()
        self.categories = (
            [i for i, f in enumerate(features) if f[2][0] == "kategori"]
            if self.model in NATIVE
            else []
        )
        parts = [
            self.data(features),
            self.splits(),
            self.training(features),
            self.scores(),
            self.results(),
        ]
        notes = []
        if self.joint and self.joint["parameters"]["strategy"] == "knn":
            notes.append(
                "# Bir boşluğun eşit uzaklıkta birçok komşusu varsa sonuç biraz değişebilir."
            )
        if (
            features
            and self.model not in ENSEMBLES
            and self.reordered(features, self.grouped(features))
        ):
            notes.append(
                "# Sütunlar modele uygulamadakinden farklı sırayla girer; sonuç biraz değişebilir."
            )
        return notes, self.text_helper() if self.text else "", parts

    def seed(self):
        return f"TOHUM = {self.split['seed']}  # rastgelelik numarası: sonuç her çalıştırmada aynı çıkar"

    def script(self):
        notes, words, parts = self.parts()
        body = "\n".join([*notes, *(line for part in parts for line in part)])
        code = bare(body)
        used = [text.strip("\n") for name, text in HELPERS.items() if has(code, name)]
        if words:
            used.insert(0, words)
        helpers = "\n\n\n".join(used)
        first, third, packages = model_imports(bare(helpers) + "\n" + code)
        head = [
            "# Veri_Ufku'da eğitilen modelin Python karşılığı.",
            "# Gerekli paketler: pip install " + " ".join(packages),
            *first,
            *([""] if first else []),
            "import numpy as np",
            "import pandas as pd",
            "import polars as pl",
            *third,
            "",
            self.seed(),
        ]
        return "\n".join(head) + "\n\n\n" + helpers + "\n\n\n" + body


def model_imports(code):
    """(standard library lines, other lines, packages) this model code needs."""
    first = [f"import {m}" for m in ("unicodedata",) if has(code, m)]
    if has(code, "Counter"):
        first.append("from collections import Counter")
    third, packages = [], ["polars", "pandas", "scikit-learn"]
    for module, prefix in (
        ("catboost", "CatBoost"),
        ("lightgbm", "LGBM"),
        ("xgboost", "XGB"),
    ):
        found = [
            prefix + kind
            for kind in ("Classifier", "Regressor")
            if has(code, prefix + kind)
        ]
        if found:
            third.append(f"from {module} import " + ", ".join(found))
            packages.append(module)
    if has(code, "csr_matrix"):
        third.append("from scipy.sparse import csr_matrix")
    base = [n for n in ("BaseEstimator", "TransformerMixin") if has(code, n)]
    if base:
        third.append("from sklearn.base import " + ", ".join(base))
    if has(code, "IterativeImputer"):
        third.append(
            "from sklearn.experimental import enable_iterative_imputer  # noqa: F401"
        )
    for module, wanted in SKLEARN.items():
        found = [n for n in wanted if has(code, n)]
        if found:
            line = f"from sklearn.{module} import " + ", ".join(found)
            if len(line) > 88:
                line = (
                    f"from sklearn.{module} import (\n"
                    + "".join(f"    {n},\n" for n in found)
                    + ")"
                )
            third.append(line)
    return first, third, packages


def block(items):
    """[\n    item,\n] with nested lines indented."""
    return (
        "[\n" + "".join("    " + i.replace("\n", "\n    ") + ",\n" for i in items) + "]"
    )


def model_python(run, columns, path):
    """Whole script for one saved run; empty text when the run has no short equivalent."""
    if run.get("uncertainty"):
        return ""
    try:
        return ModelScript(run, columns, path).script()
    except NoTranslation:
        return ""
