"""Readable simulation and optimisation results."""

import re

from veri_ufku.ui.explanations import brief, signed

METHODS = {
    "monte-carlo": "Olasılıkla dene (Monte Carlo)",
    "linear": "En iyi karışımı bul (doğrusal)",
    "mixed-integer": "En iyi karışımı bul (tam sayılı)",
    "nonlinear": "En iyi değeri bul (eğrisel)",
    "what-if": "Kayıtlı modele “ya şöyle olsaydı” sor",
    "model-optimize": "Kayıtlı modelin en iyi girdisini bul",
}
STATUS = {
    "optimal_within_tolerance": "En iyi çözüm bulundu.",
    "infeasible": "Bütün koşulları birlikte sağlayan bir çözüm yok.",
    "unbounded": "Sonuç sınırsız büyüyor; bir koşul eksik.",
    "timeout": "Süre yetmedi; daha uzun süre ver.",
    "limit_reached": "Süre ya da adım sınırına ulaşıldı; sınırı artırıp yeniden dene.",
    "local_candidate": "Yakın çevrede iyi bir çözüm bulundu; en iyisi olmayabilir.",
    "scenario_prediction": "Model bu değerlerle tahmin yaptı.",
}
CHECKS = {
    "bounds": "alt/üst sınır",
    "integrality": "tam sayı olma",
    "constraint": "koşul",
}


UNITS = dict(
    meter="metre",
    second="saniye",
    minute="dakika",
    hour="saat",
    day="gün",
    kilogram="kilogram",
    gram="gram",
    liter="litre",
    kelvin="kelvin",
    count="adet",
)


def unit(text):
    """ "meter**2" reads "metre²"; units the table does not know stay as typed."""
    if text in ("", "dimensionless", None):
        return ""
    words = re.sub(r"[A-Za-z_]+", lambda m: UNITS.get(m[0], m[0]), text)
    words = words.replace(" ** ", "**").replace("**2", "²").replace("**3", "³")
    return " " + words.replace(" * ", "·").replace(" / ", "/")


def simulation(output):
    measure = unit(output["output_unit"])
    points = {round(q["probability"], 3): q["value"] for q in output["quantiles"]}
    rows = [
        ["Deneme sayısı", f"{output['draws']:,}".replace(",", ".")],
        ["Ortalama sonuç", brief(output["mean"]) + measure],
        ["Yayılım (standart sapma)", brief(output["sd"]) + measure],
        [
            "Sonuçların orta yarısı",
            f"{brief(points[0.25])} ile {brief(points[0.75])}{measure} arası",
        ],
    ]
    for item in output["sensitivity"]:
        if item["spearman"] is not None:
            rows.append([f"“{item['input']}” ile ilişki", signed(item["spearman"])])
    return dict(
        headline=f"Her 100 denemenin 95'i {brief(points[0.025])} ile "
        f"{brief(points[0.975])}{measure} arasında kaldı.",
        rows=rows,
        notes=[
            "İlişki −1 ile 1 arasındadır; sıfırdan uzaklaştıkça girdi sonucu daha çok oynatır.",
            "Sonuç, yazdığın dağılımlar doğruysa geçerlidir.",
        ],
    )


def solution(report, names):
    output, spec = report["output"], report["spec"]
    measure = unit(output["output_unit"])
    rows, notes = [], []
    status = output["status"]
    headline = STATUS.get(status, "Çözüm bulunamadı.")
    if output.get("point"):
        for variable, value in zip(spec["variables"], output["point"], strict=False):
            rows.append(
                [
                    names.get(variable["name"], variable["name"]),
                    brief(value) + unit(variable["unit"]),
                ]
            )
    if output.get("objective") is not None:
        rows.append(["Sonuç", brief(output["objective"]) + measure])
    feasible = output["feasibility"]["feasible"]
    rows.append(["Koşulların hepsi sağlandı mı?", "evet" if feasible else "hayır"])
    if not feasible:
        for check in output["feasibility"]["checks"]:
            if check["violation"] > spec.get("tolerance", 1e-6):
                name = (
                    f"{int(check['name']) + 1}. koşul"
                    if check["kind"] == "constraint"
                    else f"{names.get(check['name'], check['name'])}: {CHECKS[check['kind']]}"
                )
                rows.append(
                    [name, brief(check["violation"]) + unit(check["unit"]) + " aşıldı"]
                )
    rows.append(
        [
            "Daha iyisi olmadığı kanıtlandı mı?",
            "evet" if output.get("optimal") else "hayır",
        ]
    )
    outside = output.get("outside_model_domain") or []
    if outside:
        shown = [names.get(str(v), str(v)) for v in outside]
        notes.append(
            "Şu girdiler modelin öğrendiği aralığın dışında: "
            + ", ".join(shown[:8])
            + ". Tahmine temkinli yaklaş."
        )
    notes.append(
        "Çözüm yalnız yazdığın koşulları bilir; uygulamadan önce gerçek koşulları kontrol et."
    )
    return dict(headline=headline, rows=rows, notes=notes)


def summary(report, names):
    if not report.get("output"):
        return {}
    if report["spec"]["method"] == "monte-carlo":
        value = simulation(report["output"])
    else:
        value = solution(report, names)
    value["rows"].append(["Varsayımın", report["spec"]["assumptions"]])
    return value
