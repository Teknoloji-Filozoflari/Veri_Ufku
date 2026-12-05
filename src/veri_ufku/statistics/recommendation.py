"""Test öneri kartı (İ-05): soru ve veri yapısı → gerekçeli öneri → varsayımlar.

The card is a pure function of an analysis/preflight result. It never invents
counts, never selects a method by p-value and always produces a rationale, a
violation list and a selection record that can travel with the result.
"""

from veri_ufku.statistics.contracts import LABELS

PATHS = frozenset({"independent", "paired", "groups", "categorical", "numeric"})
SCHEMA = "StatisticsRecommendation/v1"

DEPENDENCE_QUESTION = (
    "Aynı kayıtlar tekrar ölçülmüş mü? (aynı kişi/kayıt birden fazla kez ölçüldü mü)"
)
DEPENDENCE_ANSWERS = {
    "no": "Hayır — her kayıt bağımsız gözlem birimi",
    "yes": "Evet — aynı kayıtlar tekrar ölçülmüş",
    "unsure": "Belirsiz — kullanıcı doğrulamadı",
}
NO_AUTOMATIC_TEST = (
    "Bağımlılık otomatik test edilemez; bağımsızlık otomatik test edilmedi. "
    "Yanıtınız yöntem seçimini belirler."
)


def build(result):
    """Recommendation record for a preflight or finished analysis."""
    result = result or {}
    spec = result.get("spec") or {}
    path = spec.get("path")
    used = result.get("used_rows")
    if path not in PATHS or not isinstance(used, int):
        return _empty("Önkontrol yok. Öneri uydurulmaz.")
    if path == "independent":
        body = _independent(result, used)
    elif path == "paired":
        body = _paired(result, used)
    elif path == "groups":
        body = _groups(result, used)
    elif path == "categorical":
        body = _categorical(result, used)
    else:
        body = _numeric(result, used)
    if body is None:
        return _empty("Bu önkontrol şablona uymadı. Öneri uydurulmaz.")
    question = _clip(spec.get("question")) or "Soru metni yok"
    body["ready"] = True
    end = "" if question.endswith(("?", ".", "!")) else "."
    body["question"] = f"Soru: {question}{end} Kullanılan kayıt {used}."
    body["selection"] = _selection(spec, used)
    body["selection_record"] = _selection_record(spec, result, used)
    body["dependence"] = _dependence(spec)
    body["violations"] = _violations(spec, result, used, body)
    body["schema"] = SCHEMA
    return body


def _empty(text):
    return {
        "ready": False,
        "question": text,
        "structure": "",
        "suggestion": "",
        "rationale": "",
        "assumption": "",
        "selection": "",
        "violations": [],
        "recommended_methods": [],
        "dependence": {
            "question": DEPENDENCE_QUESTION,
            "answer": DEPENDENCE_ANSWERS["unsure"],
            "automatically_testable": False,
            "note": NO_AUTOMATIC_TEST,
        },
        "selection_record": {},
        "schema": SCHEMA,
    }


def _clip(value):
    return str(value or "").replace("\n", " ").strip()[:200]


def _counts(result):
    raw = result.get("n")
    if not isinstance(raw, list) or not raw:
        return None
    if not all(isinstance(item, int) for item in raw):
        return None
    return raw


def _labels(result):
    raw = result.get("group_labels")
    if not isinstance(raw, list):
        return []
    return [str(item) for item in raw]


def _selection(spec, used):
    method = spec.get("method") or ""
    label = LABELS.get(method, method or "yöntem seçilmedi")
    mark = "işaretli" if spec.get("independent") else "işaretsiz"
    return (
        f"Seçiminiz: {label}. Bağımsızlık kutusu {mark}. "
        f"Kullanılan kayıt {used}. Bağımsızlık otomatik test edilmedi."
    )


def _selection_record(spec, result, used):
    method = spec.get("method") or ""
    return {
        "method": method,
        "method_label": LABELS.get(method, method or "yöntem seçilmedi"),
        "path": spec.get("path"),
        "question": _clip(spec.get("question")),
        "hypothesis": _clip(spec.get("hypothesis")),
        "unit": _clip(spec.get("unit")),
        "observation_unit": _clip(spec.get("observation_unit")),
        "independent": bool(spec.get("independent")),
        "measurement_confirmed": bool(spec.get("measurement_confirmed")),
        "assumptions_confirmed": bool(spec.get("assumptions_confirmed")),
        "repeated_measures": spec.get("repeated_measures") or "unsure",
        "alternative": spec.get("alternative"),
        "confidence": spec.get("confidence"),
        "posthoc": spec.get("posthoc"),
        "correction": spec.get("correction"),
        "bootstrap": bool(spec.get("bootstrap")),
        "used_rows": used,
        "n": result.get("n"),
        "group_labels": _labels(result),
    }


def _dependence(spec):
    answer = spec.get("repeated_measures") or "unsure"
    return {
        "question": DEPENDENCE_QUESTION,
        "answer": DEPENDENCE_ANSWERS.get(answer, DEPENDENCE_ANSWERS["unsure"]),
        "answer_code": answer if answer in DEPENDENCE_ANSWERS else "unsure",
        "automatically_testable": False,
        "note": NO_AUTOMATIC_TEST,
    }


def _violations(spec, result, used, body):
    """Violation risks; every entry is derived from the result or the spec."""
    items = []
    dependence = body["dependence"]
    path = spec.get("path")
    if dependence["answer_code"] == "unsure":
        items.append(
            dict(
                code="dependence_unclear",
                severity="warning",
                message=(
                    "Bağımlılık belirsiz: aynı kayıtların tekrar ölçülüp ölçülmediği "
                    "doğrulanmadı. Bağımlılık otomatik test edilemez."
                ),
            )
        )
    if dependence["answer_code"] == "yes" and path in ("independent", "groups"):
        items.append(
            dict(
                code="dependence_claimed_independent_path",
                severity="error",
                message=(
                    "Aynı kayıtların tekrar ölçüldüğü beyan edildi ama bağımsız "
                    "grup yolu seçildi; eşleştirilmiş yol gerekir."
                ),
            )
        )
    if dependence["answer_code"] == "yes" and path == "paired":
        items.append(
            dict(
                code="paired_path_matches_dependence",
                severity="info",
                message=(
                    "Aynı kayıtların tekrar ölçüldüğü beyanı eşleştirilmiş yolla "
                    "uyumlu; kişi anahtarı eşleşmesi yine de incelenmelidir."
                ),
            )
        )
    if not spec.get("independent"):
        items.append(
            dict(
                code="independence_not_confirmed",
                severity="error",
                message=(
                    "Bağımsız gözlem birimi onaylanmadı; p değeri yorumu eksik "
                    "varsayımla yapılır."
                ),
            )
        )
    counts = _counts(result)
    if counts:
        small = min(counts)
        if small < 30:
            items.append(
                dict(
                    code="small_sample",
                    severity="warning",
                    message=(
                        f"En küçük grup n={small}. Parametrik varsayımlar kırılgan; "
                        "sıra tabanlı alternatif ayrıca düşünülmeli."
                    ),
                )
            )
    if path == "categorical":
        lowest = _lowest_expected(result)
        if lowest is not None and lowest < 5:
            items.append(
                dict(
                    code="sparse_expected_cells",
                    severity="warning",
                    message=(
                        f"En küçük beklenen frekans {lowest:.4g}. Ki-kare önkoşulu "
                        "sağlanmıyor; Fisher/kesin/Monte Carlo yolu gerekir."
                    ),
                )
            )
    comparisons = result.get("comparisons")
    if isinstance(comparisons, list) and len(comparisons) > 1:
        if spec.get("correction") == "none":
            items.append(
                dict(
                    code="multiple_comparisons_uncorrected",
                    severity="warning",
                    message=(
                        f"{len(comparisons)} grup çifti karşılaştırıldı ama düzeltme "
                        "seçilmedi; aile hata oranı kontrol edilmiyor."
                    ),
                )
            )
    elif spec.get("correction") == "none":
        items.append(
            dict(
                code="correction_not_selected",
                severity="info",
                message=(
                    "Çoklu karşılaştırma düzeltmesi seçilmedi; bu çalıştırma tek "
                    "aile olarak sayılır."
                ),
            )
        )
    normality = result.get("normality")
    if isinstance(normality, dict):
        for entry in normality.get("groups") or []:
            shap = entry.get("shapiro") or {}
            if shap.get("status") == "computed" and isinstance(
                shap.get("p_value"), float
            ):
                if shap["p_value"] < 0.05:
                    items.append(
                        dict(
                            code="normality_rejected",
                            severity="warning",
                            message=(
                                f"{entry.get('label')} için Shapiro–Wilk p="
                                f"{shap['p_value']:.4g}: normallikten uzaklaşma "
                                "gösteriyor. Bu yalnız destekleyici kanıttır."
                            ),
                        )
                    )
        center = normality.get("center") or {}
        if center.get("recommendation") == "median":
            items.append(
                dict(
                    code="skewed_center_choice",
                    severity="warning",
                    message=(
                        "Çarpıklık yüksek: ortalama yerine medyan/robust özet "
                        "değerlendirilmeli."
                    ),
                )
            )
    if not items:
        items.append(
            dict(
                code="no_violation_detected",
                severity="info",
                message=(
                    "Kayıtlı seçim için otomatik ihlal bulunmadı; bu yine de "
                    "varsayım denetimi değildir."
                ),
            )
        )
    return items


def _lowest_expected(result):
    expected = result.get("expected")
    flat = _flat(expected)
    if not flat:
        return None
    return min(flat)


def _independent(result, used):
    counts = _counts(result)
    if counts is None or len(counts) != 2:
        return None
    small = min(counts)
    extra = ""
    reasons = []
    if small < 30:
        extra = (
            f" Küçük grup n={small}. Mann-Whitney ayrıca düşünülür; "
            "Welch yerine geçmez."
        )
        reasons.append(f"En küçük grup n={small}: sıra tabanlı test ayrıca düşünülür.")
    else:
        reasons.append("Her iki grupta n≥30; Welch varsayımları daha güçlü.")
    listed = " ve ".join(str(item) for item in counts)
    labels = _labels(result)
    if labels:
        reasons.append("Grup etiketleri: " + " / ".join(labels) + ".")
    return {
        "structure": f"İki grup. n={listed}. Kullanılan kayıt {used}.",
        "suggestion": (
            "Ortalama sorusu için Welch t-testi önerilir. "
            "Mann-Whitney farklı sorudur: dağılımların sıra karşılaştırması. "
            f"Yöntem p değeriyle seçilmedi.{extra}"
        ),
        "rationale": (
            "Welch eşit varyans varsayımı istemediği için iki bağımsız grubun "
            "ortalama farkı sorusunda varsayılan seçimdir. " + " ".join(reasons)
        ),
        "assumption": (
            f"{NO_AUTOMATIC_TEST} Kullanılan kayıt {used}. "
            "Varyans eşitliği Welch için şart değildir."
        ),
        "recommended_methods": [
            dict(
                method="welch_t",
                label=LABELS["welch_t"],
                reason="Ortalama farkı; eşit varyans gerekmez; varsayılan.",
            ),
            dict(
                method="mann_whitney",
                label=LABELS["mann_whitney"],
                reason=(
                    "Dağılım/sıra karşılaştırması; küçük örneklem veya sıra "
                    "ölçümünde uygunsa ayrıca düşünülür; ortalama sorusunun "
                    "yerine geçmez."
                ),
            ),
        ],
    }


def _paired(result, used):
    diff = result.get("difference_summary") or {}
    n = diff.get("n")
    if not isinstance(n, int):
        n = used
    return {
        "structure": f"Eş sayısı {n}. Kullanılan kayıt {used}.",
        "suggestion": (
            "Aynı kayıtların tekrarı tasarım sorusudur. Eşleştirilmiş t ortalama "
            f"değişimini sorar. Wilcoxon farklı sorudur. Eş sayısı {n}."
        ),
        "rationale": (
            "Aynı kayıtlar tekrar ölçülmüşse gözlemler bağımsız değildir; "
            "kişi içi farklar üzerinden eşleştirilmiş yol doğrudur."
        ),
        "assumption": (
            f"{NO_AUTOMATIC_TEST} Kullanılan kayıt {used}. "
            "Kişi anahtarı eşleşmesi satır sırasıyla yapılmaz."
        ),
        "recommended_methods": [
            dict(
                method="paired_t",
                label=LABELS["paired_t"],
                reason="Kişi içi ortalama değişimi; varsayılan.",
            ),
            dict(
                method="wilcoxon",
                label=LABELS["wilcoxon"],
                reason="Simetrik kişi içi farkların merkezi; ortalama yerine geçmez.",
            ),
        ],
    }


def _groups(result, used):
    counts = _counts(result)
    if counts is None or len(counts) < 3:
        return None
    labels = _labels(result)
    listed = ", ".join(str(item) for item in counts)
    pairs = len(counts) * (len(counts) - 1) // 2
    spec = result.get("spec") or {}
    correction = spec.get("correction") or "none"
    posthoc = spec.get("posthoc")
    if posthoc == "pairwise":
        comparison_text = (
            f"{pairs} grup çifti ayrıca karşılaştırılır; düzeltme: {correction}."
        )
    else:
        comparison_text = (
            f"{pairs} grup çifti vardır; post-hoc açık seçilmediği için grup "
            "karşılaştırmaları ayrı çalıştırılmalıdır."
        )
    group_text = "Grup etiketleri: " + " / ".join(labels) + ". " if labels else ""
    return {
        "structure": (
            f"Grup sayısı {len(counts)}. n={listed}. Kullanılan kayıt {used}."
        ),
        "suggestion": (
            "ANOVA, Welch ANOVA ve Kruskal-Wallis tek p değerine göre seçilmez. "
            f"Grup karşılaştırmaları ayrıdır. Grup sayısı {len(counts)}. "
            + comparison_text
        ),
        "rationale": (
            "Omnibus test yalnız 'gruplar arasında fark var mı' sorusunu yanıtlar; "
            "hangi grubun farklılaştığı ayrıca gösterilmelidir. "
            + group_text
            + "Eşit varyans varsayımı Welch ANOVA ile gevşetilir."
        ),
        "assumption": (
            f"{NO_AUTOMATIC_TEST} Kullanılan kayıt {used}. "
            "Grup içi dağılım ve uç değerler incelenmelidir."
        ),
        "recommended_methods": [
            dict(
                method="anova",
                label=LABELS["anova"],
                reason="Eşit varyans varsayımı varsa grup ortalamaları.",
            ),
            dict(
                method="welch_anova",
                label=LABELS["welch_anova"],
                reason="Varyanslar eşit değilse grup ortalamaları.",
            ),
            dict(
                method="kruskal",
                label=LABELS["kruskal"],
                reason="Sıra tabanlı; dağılım şekli şüpheliyse.",
            ),
        ],
    }


def _categorical(result, used):
    expected = result.get("expected")
    flat = _flat(expected)
    if not flat:
        return None
    rows = len(expected)
    cols = len(expected[0])
    lowest = min(flat)
    lowest_text = f"{lowest:.4g}" if isinstance(lowest, float) else str(lowest)
    if rows == 2 and cols == 2 and lowest < 5:
        suggestion = (
            f"En küçük beklenen {lowest_text}. 2×2 tabloda Fisher önerilir. "
            "Ki-kare önkoşulu sağlanmıyor."
        )
        methods = [
            dict(
                method="fisher",
                label=LABELS["fisher"],
                reason="2×2 ve seyrek hücre; kesin çıkarım.",
            )
        ]
    elif rows == 2 and cols == 2:
        suggestion = (
            f"En küçük beklenen {lowest_text}. 2×2 tabloda ki-kare beklenen "
            "frekans önkoşulu tutuluyor. Fisher ayrıca durur."
        )
        methods = [
            dict(
                method="chi2",
                label=LABELS["chi2"],
                reason="Beklenen frekans önkoşulu tutuyor.",
            ),
            dict(
                method="fisher",
                label=LABELS["fisher"],
                reason="2×2 için kesin alternatif.",
            ),
        ]
    elif lowest < 5:
        suggestion = (
            f"En küçük beklenen {lowest_text}. {rows}×{cols} tabloda kesin "
            "(exact) test hesaplanmaz. Büyük ve seyrek tabloda Monte Carlo "
            "p-değeri hesaplanır."
        )
        methods = [
            dict(
                method="chi2",
                label=LABELS["chi2"],
                reason="Seyrek hücrede asimptotik ki-kare yerine Monte Carlo.",
            )
        ]
    else:
        suggestion = (
            f"En küçük beklenen {lowest_text}. {rows}×{cols} tablo. "
            "Yöntem p değeriyle seçilmedi."
        )
        methods = [
            dict(
                method="chi2",
                label=LABELS["chi2"],
                reason="Beklenen frekans önkoşulu tutuyor.",
            )
        ]
    return {
        "structure": (
            f"Tablo {rows}×{cols}. En küçük beklenen {lowest_text}. "
            f"Kullanılan kayıt {used}."
        ),
        "suggestion": suggestion,
        "rationale": (
            "Kategorik ilişkide tablo boyutu ve beklenen frekanslar kontrol "
            "edildi; hücre frekansları seyrekse asimptotik ki-kare geçerli değildir."
        ),
        "assumption": (
            f"{NO_AUTOMATIC_TEST} Kullanılan kayıt {used}. "
            "Kategori sırası kayıtlıdır; odds oranı satır/sütun sırasına bağlıdır."
        ),
        "recommended_methods": methods,
    }


def _numeric(result, used):
    return {
        "structure": f"İki sayısal ölçüm. Kullanılan kayıt {used}.",
        "suggestion": (
            "Pearson doğrusal ilişkiyi, Spearman sıra ilişkisini sorar. "
            f"İlişki nedensellik değildir. Kullanılan kayıt {used}."
        ),
        "rationale": (
            "Pearson doğrusallık varsayar; Spearman monoton ilişkiyi ölçer ve "
            "uç değerlere daha dayanıklıdır."
        ),
        "assumption": (
            f"{NO_AUTOMATIC_TEST} Kullanılan kayıt {used}. İlişki nedensellik değildir."
        ),
        "recommended_methods": [
            dict(
                method="pearson",
                label=LABELS["pearson"],
                reason="Doğrusal sayısal ilişki.",
            ),
            dict(
                method="spearman",
                label=LABELS["spearman"],
                reason="Monoton sıra ilişkisi; uç değere dayanıklı.",
            ),
        ],
    }


def _flat(expected):
    if not isinstance(expected, list) or not expected:
        return None
    values = []
    width = None
    for row in expected:
        if not isinstance(row, list) or not row:
            return None
        if width is None:
            width = len(row)
        if len(row) != width:
            return None
        for item in row:
            if isinstance(item, bool) or not isinstance(item, (int, float)):
                return None
            values.append(item)
    return values
