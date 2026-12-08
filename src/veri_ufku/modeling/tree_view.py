"""Karar ağacını okunur kurallara çevirir; eğitilmiş modeli değiştirmez."""

from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor, export_text

MAX_LINES = 120
MAX_DEPTH_SHOWN = 5


def tree_view(model):
    """Seçilen modeldeki karar ağacının kurallarını döndürür; ağaç değilse None."""
    step = getattr(model, "named_steps", {}).get("baseline")
    estimator = getattr(step, "estimator_", step)
    if (
        not isinstance(estimator, (DecisionTreeClassifier, DecisionTreeRegressor))
        or getattr(estimator, "tree_", None) is None
    ):
        return None
    names = list(getattr(getattr(step, "preparation_", None), "feature_names_", []))
    if len(names) != estimator.n_features_in_:
        names = [f"özellik_{i + 1}" for i in range(estimator.n_features_in_)]
    classification = isinstance(estimator, DecisionTreeClassifier)
    text = export_text(
        estimator,
        feature_names=names,
        max_depth=MAX_DEPTH_SHOWN,
        decimals=3,
        show_weights=classification,
    )
    lines = text.splitlines()
    truncated = len(lines) > MAX_LINES
    importances = sorted(
        zip(names, estimator.feature_importances_.tolist()),
        key=lambda item: -item[1],
    )
    scaled = any(
        str(info.get("kind", "")) == "numeric" and info.get("scale")
        for info in (
            getattr(getattr(step, "preparation_", None), "summary_", {}) or {}
        ).values()
        if isinstance(info, dict)
    )
    return dict(
        kind="classification" if classification else "regression",
        depth=int(estimator.get_depth()),
        leaves=int(estimator.get_n_leaves()),
        depth_shown=min(MAX_DEPTH_SHOWN, int(estimator.get_depth())),
        rules=lines[:MAX_LINES],
        truncated=truncated,
        importances=[dict(name=n, value=v) for n, v in importances[:10] if v > 0],
        note=(
            "Eşik değerleri ölçeklenmiş özellikler üzerindedir."
            if scaled
            else "Eşik değerleri özelliklerin kendi birimindedir."
        )
        + " Önem değerleri eğitim verisindeki safsızlık azalmasıdır; nedensellik göstermez.",
    )
