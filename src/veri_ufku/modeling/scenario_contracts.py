"""Closed, bounded declarative scenario recipes; never executable expressions."""

import copy
import math
import re
from dataclasses import dataclass

from veri_ufku.storage.project_model import ProjectError

METHODS = (
    "monte-carlo",
    "linear",
    "mixed-integer",
    "nonlinear",
    "what-if",
    "model-optimize",
)
LIMITATIONS = [
    "Senaryo varsayımdır; tahmin farkı veya optimum nedensel etki değildir.",
    "Parametre belirsizliği bilgi/parametre; ölçüm belirsizliği ölçüm değişkenliğidir. Tür kullanıcı beyanıdır; otomatik ayrıştırılmaz.",
    "Monte Carlo hatası sonlu draw hatasıdır; input varsayımı, model hatası veya gerçek dünya belirsizliğini ölçmez.",
    "Sensitivity keşifseldir: korelasyonlu girdilerde marjinal ilişki bağımsız katkı veya neden değildir.",
    "Feasible yalnız kayıtlı matematiksel kısıtlara göredir; gerçek dünyada uygulanabilirlik doğrulanmadı.",
    "SLSQP yerel aday üretir; global optimum veya global infeasibility kanıtı değildir.",
    "Model geçerliliği fit satırlarının marjinal aralıklarıyla sınırlı kontrol edilir; ortak destek ve gelecek geçerliliği garanti edilmez.",
    "Kaynak kayıtlar/dış kaynaklar değiştirilmez; otomatik model eğitimi veya dış eylem yok.",
]


def closed(v, required, optional=()):
    if (
        not isinstance(v, dict)
        or not set(required) <= set(v)
        or set(v) - set(required) - set(optional)
    ):
        raise ProjectError(
            "Tarif metninde eksik ya da tanınmayan bir alan var. “Örneği yükle” ile doğru biçimi gör."
        )


def number(v):
    if type(v) not in (int, float) or not math.isfinite(v) or abs(v) > 1e12:
        raise ProjectError(
            "Tarifte sayı beklenen yerde başka bir şey var ya da sayı çok büyük."
        )
    return float(v)


def integer(v, low, high):
    if type(v) is not int or not low <= v <= high:
        raise ProjectError(f"Tam sayı {low} ile {high} arasında olmalı.")


def unit_text(v):
    if (
        not isinstance(v, str)
        or not 1 <= len(v) <= 96
        or not re.fullmatch(r"[A-Za-z0-9_ */().^+-]+", v)
    ):
        raise ProjectError(
            "Birimi İngilizce adıyla yaz (meter, kilogram). Birimi yoksa dimensionless yaz."
        )


def quantity(v):
    closed(v, ("value", "unit"))
    number(v["value"])
    unit_text(v["unit"])


@dataclass(frozen=True)
class ScenarioSpec:
    recipe: dict

    @classmethod
    def from_dict(cls, raw):
        closed(
            raw,
            ("method", "variables", "objective", "assumptions"),
            (
                "seed",
                "draws",
                "dependence",
                "correlation",
                "constraints",
                "direction",
                "seconds",
                "tolerance",
                "gap",
                "maxiter",
                "model",
                "point",
            ),
        )
        v = copy.deepcopy(raw)
        if (
            v["method"] not in METHODS
            or not isinstance(v["assumptions"], str)
            or not 1 <= len(v["assumptions"]) <= 1000
        ):
            raise ProjectError(
                "Yöntemi seç ve “assumptions” alanına varsayımını bir cümleyle yaz."
            )
        variables = v["variables"]
        if not isinstance(variables, list) or not 1 <= len(variables) <= 16:
            raise ProjectError("1 ile 16 arasında girdi yaz (“variables”).")
        names = []
        for x in variables:
            closed(
                x,
                ("name", "unit"),
                ("distribution", "uncertainty", "lower", "upper", "initial", "integer"),
            )
            name = x["name"]
            if (
                not isinstance(name, str)
                or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_:-]{0,95}", name)
                or name in names
            ):
                raise ProjectError(
                    "Girdi adları farklı olmalı ve yalnız İngilizce harf, rakam ve alt çizgi içermeli."
                )
            names.append(name)
            unit_text(x["unit"])
            for k in ("lower", "upper", "initial"):
                if x.get(k) is not None:
                    number(x[k])
            if (
                x.get("lower") is not None
                and x.get("upper") is not None
                and x["lower"] > x["upper"]
            ):
                raise ProjectError("Bir girdinin alt sınırı üst sınırından büyük.")
            if type(x.get("integer", False)) is not bool:
                raise ProjectError("“integer” alanına true ya da false yaz.")
            if x.get("integer", False) and v["method"] != "mixed-integer":
                raise ProjectError(
                    "Tam sayılı girdi yalnız tam sayılı yöntemde kullanılabilir."
                )
            if v["method"] == "monte-carlo":
                if x.get("uncertainty") not in ("parameter", "measurement"):
                    raise ProjectError(
                        "Her girdi için “uncertainty” alanına parameter ya da measurement yaz."
                    )
                d = x.get("distribution")
                if not isinstance(d, dict):
                    raise ProjectError(
                        "Her girdi için bir dağılım yaz (“distribution”)."
                    )
                if d.get("kind") == "normal":
                    closed(d, ("kind", "mean", "sd"))
                    number(d["mean"])
                    if number(d["sd"]) <= 0:
                        raise ProjectError(
                            "Normal dağılımda “sd” sıfırdan büyük olmalı."
                        )
                elif d.get("kind") == "uniform":
                    closed(d, ("kind", "low", "high"))
                    if number(d["low"]) >= number(d["high"]):
                        raise ProjectError(
                            "Uniform dağılımda “low”, “high” değerinden küçük olmalı."
                        )
                elif d.get("kind") == "triangular":
                    closed(d, ("kind", "low", "mode", "high"))
                    if (
                        not number(d["low"]) <= number(d["mode"]) <= number(d["high"])
                        or d["low"] == d["high"]
                    ):
                        raise ProjectError(
                            "Triangular dağılımda sıra low, mode, high olmalı."
                        )
                else:
                    raise ProjectError(
                        "Dağılım normal, uniform ya da triangular olabilir."
                    )
                if any(k in x for k in ("lower", "upper", "initial", "integer")):
                    raise ProjectError(
                        "Simülasyonda alt ve üst sınır yazılamaz; sınırı dağılımın sayılarıyla ver."
                    )
            elif "distribution" in x or "uncertainty" in x:
                raise ProjectError("Dağılım yalnız Monte Carlo yönteminde yazılır.")
        n = len(variables)
        obj = v["objective"]
        closed(obj, ("unit",), ("offset", "linear", "quadratic"))
        unit_text(obj["unit"])
        if "model" not in v:
            if "linear" not in obj or len(obj["linear"]) != n:
                raise ProjectError(
                    "“linear” listesinde her girdi için bir katsayı olmalı."
                )
            for q in obj["linear"]:
                quantity(q)
            number(obj.get("offset", 0))
            if "quadratic" in obj:
                if (
                    v["method"] not in ("monte-carlo", "nonlinear")
                    or len(obj["quadratic"]) != n
                    or any(len(row) != n for row in obj["quadratic"])
                ):
                    raise ProjectError(
                        "“quadratic” yalnız Monte Carlo ve eğrisel yöntemde kullanılır; satır ve sütun sayısı girdi sayısına eşit olmalı."
                    )
                for row in obj["quadratic"]:
                    for q in row:
                        quantity(q)
        else:
            if v["method"] not in ("what-if", "model-optimize") or set(obj) != {"unit"}:
                raise ProjectError(
                    "Kayıtlı modelle hesapta “objective” yalnız “unit” içerir. “Modelden doldur” ile tarifi yenile."
                )
            closed(v["model"], ("record_id",))
            if not isinstance(v["model"]["record_id"], str) or not re.fullmatch(
                r"result:[a-f0-9-]+", v["model"]["record_id"]
            ):
                raise ProjectError(
                    "Listeden kayıtlı bir model seç ve “Modelden doldur” düğmesine bas."
                )
        if v["method"] in ("what-if", "model-optimize") and "model" not in v:
            raise ProjectError(
                "Listeden kayıtlı bir model seç ve “Modelden doldur” düğmesine bas."
            )
        if v["method"] == "monte-carlo":
            integer(v.get("seed"), 0, 2**32 - 1)
            integer(v.get("draws"), 256, 100000)
            if v.get("dependence") not in ("independent", "normal-correlation"):
                raise ProjectError(
                    "“dependence” alanına independent ya da normal-correlation yaz."
                )
            if v["dependence"] == "normal-correlation":
                if any(x["distribution"]["kind"] != "normal" for x in variables):
                    raise ProjectError(
                        "Birbirine bağlı girdilerin hepsi normal dağılımlı olmalı."
                    )
                c = v.get("correlation")
                if (
                    not isinstance(c, list)
                    or len(c) != n
                    or any(not isinstance(r, list) or len(r) != n for r in c)
                ):
                    raise ProjectError(
                        "“correlation” tablosunda her girdi için bir satır ve bir sütun olmalı."
                    )
                for row in c:
                    for val in row:
                        number(val)
            elif "correlation" in v:
                raise ProjectError("Girdiler bağımsızsa “correlation” alanını sil.")
            if any(
                k in v
                for k in (
                    "constraints",
                    "direction",
                    "seconds",
                    "tolerance",
                    "gap",
                    "maxiter",
                    "model",
                    "point",
                )
            ):
                raise ProjectError(
                    "Monte Carlo tarifinde koşul, süre ve model alanları olamaz. “Örneği yükle” ile doğru biçimi gör."
                )
        else:
            if any(k in v for k in ("seed", "draws", "dependence", "correlation")):
                raise ProjectError(
                    "Bu yöntemde seed, draws, dependence ve correlation alanlarını sil."
                )
            constraints = v.setdefault("constraints", [])
            if not isinstance(constraints, list) or len(constraints) > 64:
                raise ProjectError("En fazla 64 koşul yazılabilir.")
            for con in constraints:
                closed(con, ("linear", "unit", "sense", "rhs"))
                unit_text(con["unit"])
                if con["sense"] not in ("le", "ge", "eq") or len(con["linear"]) != n:
                    raise ProjectError(
                        "Her koşulda “sense” le, ge ya da eq olmalı ve her girdi için bir katsayı bulunmalı."
                    )
                for q in con["linear"]:
                    quantity(q)
                number(con["rhs"])
            if v.setdefault("direction", "min") not in ("min", "max"):
                raise ProjectError("“direction” alanına min ya da max yaz.")
            if (
                not 1e-6 <= number(v.setdefault("seconds", 30)) <= 600
                or not 1e-9 <= number(v.setdefault("tolerance", 1e-6)) <= 1e-2
                or not 0 <= number(v.setdefault("gap", 1e-4)) <= 0.1
            ):
                raise ProjectError(
                    "“seconds” en çok 600, “tolerance” en çok 0.01, “gap” en çok 0.1 olabilir."
                )
            integer(v.setdefault("maxiter", 1000), 1, 10000)
            if v["method"] in ("nonlinear", "model-optimize"):
                if any(
                    x.get("lower") is None
                    or x.get("upper") is None
                    or x.get("initial") is None
                    or not x["lower"] <= x["initial"] <= x["upper"]
                    for x in variables
                ):
                    raise ProjectError(
                        "Her girdi için alt sınır, üst sınır ve bu ikisinin arasında bir başlangıç değeri yaz."
                    )
            if v["method"] == "mixed-integer" and not any(
                x.get("integer") for x in variables
            ):
                raise ProjectError(
                    "Tam sayılı yöntemde en az bir girdiye “integer”: true yaz."
                )
            if v["method"] == "what-if":
                if not isinstance(v.get("point"), list) or len(v["point"]) != n:
                    raise ProjectError(
                        "“point” listesinde her girdi için bir değer olmalı."
                    )
                for x in v["point"]:
                    number(x)
            elif "point" in v:
                raise ProjectError(
                    "“point” yalnız “ya şöyle olsaydı” yönteminde kullanılır."
                )
        return cls(v)

    def data(self):
        return copy.deepcopy(self.recipe)


def example(method):
    sim = method == "monte-carlo"
    variables = [dict(name="x", unit="meter")]
    if sim:
        variables[0].update(
            distribution=dict(kind="normal", mean=10, sd=2), uncertainty="measurement"
        )
    else:
        variables[0].update(lower=0, upper=10, initial=1)
        if method == "mixed-integer":
            variables[0]["integer"] = True
    v = dict(
        method=method,
        variables=variables,
        objective=dict(unit="meter", linear=[dict(value=1, unit="dimensionless")]),
        assumptions="Örnek değerler: x metre cinsinden. Kendi sayılarını yaz.",
    )
    if sim:
        v.update(seed=42, draws=10000, dependence="independent")
    elif method == "nonlinear":
        v["objective"] = dict(
            unit="meter**2",
            offset=9,
            linear=[dict(value=-6, unit="meter")],
            quadratic=[[dict(value=2, unit="dimensionless")]],
        )
    return v


def public_report(value):
    import copy

    out = copy.deepcopy(value)
    domain = out.get("output", {}).get("model_domain")
    if domain:
        domain.pop("fit_row_ids", None)
        domain.pop("fit_source_record_ids", None)
    return out
