"""RNN and LSTM forecasts of a saved run as a script that needs no Veri_Ufku.

The helpers repeat `modeling/recurrent.py` and the simple methods it is compared with:
same scaling, same start weights, same stopping rule, so the same numbers come out.
"""

from pathlib import Path

from veri_ufku.exports.cleaning_python import bare, has, plain, quote
from veri_ufku.exports.model_python import shown
from veri_ufku.modeling.temporal_contracts import NETWORK, NETWORKS

SIMPLE = {
    "naive": "Son değeri tekrarla",
    "seasonal-naive": "Geçen mevsimi tekrarla",
}
HELPERS = {
    "serileri_ayır": '''
def serileri_ayır(tablo, tarih, ölçüm, seri=None, saat_dilimi=None, saatlik=False):
    """Her seri için tarihe göre sıralı ölçümler: {seri adı: değerler}."""
    parçalar = tablo.partition_by(seri, maintain_order=True) if seri else [tablo]
    seriler = {}
    for parça in parçalar:
        tarihler = pd.DatetimeIndex(parça[tarih].to_list())
        if saat_dilimi and tarihler.tz is None:
            tarihler = tarihler.tz_localize(saat_dilimi)
        elif saat_dilimi:
            tarihler = tarihler.tz_convert(saat_dilimi)
        if saatlik:
            tarihler = tarihler.tz_convert("UTC")
        değerler = parça[ölçüm].cast(pl.Float64).to_numpy()
        ad = str(parça[seri][0]) if seri else "Tüm seri"
        seriler[ad] = pd.Series(değerler, index=tarihler).sort_index(kind="stable")
    return seriler
''',
    "basit_tahmin": '''
def yayılım(hata, etkiler):
    """İlk adımdaki yanılmanın sonraki adımlarda ne kadar büyüdüğü."""
    if hata <= 1e-12:
        return None
    return hata * np.sqrt(np.cumsum(np.concatenate([[1.0], np.square(etkiler)])))


def basit_tahmin(geçmiş, adım, dönem=1):
    """Son değeri (dönem 1) ya da geçen mevsimi tekrarlar."""
    farklar = geçmiş[dönem:] - geçmiş[:-dönem]
    hata = float(np.sqrt(np.sum(farklar**2) / len(farklar)))
    etkiler = (np.arange(1, adım) % dönem == 0).astype(float)
    return np.resize(geçmiş[-dönem:], adım), yayılım(hata, etkiler)
''',
    "ağla_tahmin": '''
class SeriAğı(nn.Module):
    """Pencereyi sırayla okur, son değere göre değişimi tahmin eder."""

    def __init__(self, tür, bellek, katman):
        super().__init__()
        hücre = {"rnn": nn.RNN, "lstm": nn.LSTM}[tür]
        self.hücre = hücre(1, bellek, katman, batch_first=True, dtype=torch.float64)
        self.çıkış = nn.Linear(bellek, 1, dtype=torch.float64)
        nn.init.zeros_(self.çıkış.weight)
        nn.init.zeros_(self.çıkış.bias)

    def forward(self, pencere):
        durum, _ = self.hücre(pencere.unsqueeze(-1))
        return pencere[:, -1] + self.çıkış(durum[:, -1]).squeeze(-1)


def ağı_eğit(ağ_ayarı, tohum, hız, X, y, tur, ayrılan=None):
    """(ağ, en iyi tur, ayrılan pencerelerdeki ortalama kare hata)."""
    torch.manual_seed(tohum)
    ağ = SeriAğı(*ağ_ayarı)
    adımlayıcı = torch.optim.Adam(ağ.parameters(), lr=hız)
    kare_hata = nn.functional.mse_loss

    def sına():
        with torch.no_grad():
            return kare_hata(ağ(ayrılan[0]), ayrılan[1]).item()

    en_iyi, seçilen = (sına(), 0) if ayrılan else (None, tur)
    for sıra in range(1, tur + 1):
        adımlayıcı.zero_grad()
        kare_hata(ağ(X), y).backward()
        nn.utils.clip_grad_norm_(ağ.parameters(), 1.0)
        adımlayıcı.step()
        if ayrılan:
            hata = sına()
            if hata < en_iyi:
                en_iyi, seçilen = hata, sıra
            elif sıra - seçilen >= SABIR:
                break
    return ağ, seçilen, en_iyi


def ağla_tahmin(geçmiş, adım, tür, geriye, bellek, katman, tur, hız, tohum):
    """Yalnız geçmişle eğitilen ağ; tahminini kendine geri vererek ilerler."""
    torch.set_num_threads(1)
    orta, ölçek = float(np.mean(geçmiş)), float(np.std(geçmiş))
    ölçek = ölçek if ölçek > 1e-12 else 1.0
    ölçekli = (np.asarray(geçmiş, float) - orta) / ölçek
    pencereler = np.lib.stride_tricks.sliding_window_view(ölçekli, geriye + 1)
    X = torch.tensor(pencereler[:, :-1].copy())
    y = torch.tensor(pencereler[:, -1].copy())
    # Son pencereler kaç tur eğitileceğini söyler; sonra ağ hepsiyle yeniden eğitilir.
    son = max(4, len(y) // 5)
    ağ_ayarı = (tür, bellek, katman)
    sınama = (X[-son:], y[-son:])
    _, tur, hata = ağı_eğit(ağ_ayarı, tohum, hız, X[:-son], y[:-son], tur, sınama)
    ağ, _, _ = ağı_eğit(ağ_ayarı, tohum, hız, X, y, tur)
    yanılma = float(np.sqrt(hata))
    # İkinci yol ilk adımda yanılır; aradaki fark yanılmanın nasıl büyüdüğünü gösterir.
    yollar = torch.tensor(np.tile(ölçekli[-geriye:], (2, 1)))
    with torch.no_grad():
        for sıra in range(adım):
            değer = ağ(yollar[:, -geriye:])
            if sıra == 0:
                değer[1] += yanılma
            yollar = torch.cat([yollar, değer.unsqueeze(1)], dim=1)
    düz, sapan = yollar[:, geriye:].numpy()
    yayılma = None
    if yanılma > 1e-12:
        yayılma = yayılım(yanılma * ölçek, (sapan - düz)[1:] / yanılma)
    return düz * ölçek + orta, yayılma
''',
    "ortalama_sapma": '''
def ortalama_sapma(y, yöntem, başlangıçlar, dönem_sayısı, boşluk=0):
    """Her denemede yalnız geçmişi görür, sonraki dönemleri tahmin eder (MAE)."""
    sapmalar = []
    for başlangıç in başlangıçlar:
        geçmiş = y[: başlangıç - boşluk]
        tahmin, _ = yöntem(geçmiş, boşluk + dönem_sayısı)
        gerçek = y[başlangıç : başlangıç + dönem_sayısı]
        sapmalar.append(np.abs(gerçek - tahmin[boşluk:]))
    return float(np.mean(sapmalar))
''',
    "ileri_tahmin": '''
def ileri_tahmin(seri, bitiş, yöntem, ufuk, sıklık, güven):
    """Verinin bittiği tarihten sonrası; yöntem ilk `bitiş` dönemi görür."""
    ara = len(seri) - bitiş
    tahmin, yayılma = yöntem(seri.to_numpy()[:bitiş], ara + ufuk)
    tarihler = pd.date_range(seri.index[-1], periods=ufuk + 1, freq=sıklık)[1:]
    sonuç = pd.DataFrame({"Tarih": tarihler, "Tahmin": tahmin[ara:]})
    if yayılma is not None:
        pay = stats.norm.ppf((1 + güven) / 2) * yayılma[ara:]
        sonuç["Alt sınır"] = sonuç["Tahmin"] - pay
        sonuç["Üst sınır"] = sonuç["Tahmin"] + pay
    return sonuç
''',
}


def translatable(run):
    """Only network forecasts that worked for every series have code so far."""
    extra = (run.get("advanced") or {}).get("spec") or {}
    return bool(
        extra.get("task") == "forecast"
        and extra.get("method") in NETWORKS
        and run["groups"]
        and not any(g["invalid_models"] or g["future_reason"] for g in run["groups"])
    )


def cells(run, names, source):
    """Code cells of one run; `source` is the expression that gives the table."""
    spec, extra = run["spec"], run["advanced"]["spec"]
    options = {k: v[0] for k, v in NETWORK.items()} | extra.get("network", {})
    label = extra["method"].upper()
    final = run["mode"] == "final"
    gap = extra["gap"] + extra["embargo"]
    known = SIMPLE | {extra["method"]: label}
    arguments = [quote(names[spec["date"]]), quote(names[spec["measurement"]])]
    if spec["group"]:
        arguments.append(f"seri={quote(names[spec['group']])}")
    if spec["timezone"]:
        arguments.append(f"saat_dilimi={quote(spec['timezone'])}")
    if spec["frequency"] == "h":
        arguments.append("saatlik=True")
    data = [
        "# Veri: her seri tarihe göre sıralanır.",
        f"seriler = serileri_ayır(\n    {source},",
        *[f"    {a}," for a in arguments],
        ")",
    ]
    methods = [
        f"# {label} ile onu geçmesi gereken basit yöntemler",
        "ağ_ayarları = dict(",
        f'    tür="{extra["method"]}",',
        f"    geriye={options['lookback']},  # kaç dönem geriye bakar",
        f"    bellek={options['hidden']},",
        f"    katman={options['layers']},",
        f"    tur={options['epochs']},  # en çok; yanılma azalmayınca daha önce durur",
        f"    hız={options['learning_rate']!r},",
        f"    tohum={extra['seed']},",
        ")",
        "yöntemler = {",
        f'    "{SIMPLE["naive"]}": basit_tahmin,',
    ]
    if period := spec["seasonal_period"]:
        methods.append(
            f'    "{SIMPLE["seasonal-naive"]}": lambda geçmiş, adım: basit_tahmin(\n'
            f"        geçmiş, adım, {period}\n    ),"
        )
    methods += [
        f'    "{label}": lambda geçmiş, adım: ağla_tahmin(geçmiş, adım, **ağ_ayarları),',
        "}",
    ]
    held, horizon = spec["test_periods"], spec["horizon"]
    confidence = f"{round(1 - extra['alpha'], 6)!r}"
    ending = f'ufuk={horizon}, sıklık="{spec["frequency"]}", güven={confidence}'
    results = [f"son_sınav = {held}  # en sondaki dönem sayısı"]
    if final:
        results += [
            "# Yöntemler denemede seçildi; son sınav yalnız onları ölçer.",
            "seçilenler = {",
            *[
                f"    {quote(g['group'])}: {quote(known[g['chosen']])},"
                for g in run["groups"]
            ],
            "}",
        ]
    else:
        results += [
            "# Son sınavın dönemleri burada kullanılmaz; denemeler onlardan önce biter.",
        ]
    results += [
        "for ad, seri in seriler.items():",
        "    y = seri.to_numpy()",
        "    kesim = len(y) - son_sınav",
    ]
    if final:
        results += [
            "    seçilen = seçilenler[ad]",
            "    sapma = ortalama_sapma(",
            f"        y, yöntemler[seçilen], [kesim], son_sınav, boşluk={gap}",
            "    )",
            '    print(f"{ad}: {seçilen}, son sınavda ortalama sapma {sapma:.6g}")',
            "    # Sınav bitti; ileri tahmin için bütün veriyle yeniden hesaplanır.",
            f"    sonuç = ileri_tahmin(\n        seri, len(y), yöntemler[seçilen], {ending}\n    )",
        ]
    else:
        results += [
            f"    başlangıçlar = range(kesim - {spec['folds'] * horizon}, kesim, {horizon})",
            "    sapmalar = {",
            f"        yöntem: ortalama_sapma(y, hesap, başlangıçlar, {horizon}, boşluk={gap})",
            "        for yöntem, hesap in yöntemler.items()",
            "    }",
            "    seçilen = min(sapmalar, key=sapmalar.get)",
            '    print(f"{ad}: en az yanılan yöntem {seçilen}")',
            "    for yöntem, sapma in sapmalar.items():",
            '        print(f"  {yöntem}: ortalama sapma {sapma:.6g}")',
            f"    sonuç = ileri_tahmin(\n        seri, kesim, yöntemler[seçilen], {ending}\n    )",
        ]
    results += ["    print(sonuç.to_string(index=False))"]
    results += ["", "# Uygulamanın ölçtüğü ortalama sapma:"]
    for g in run["groups"]:
        rows = g["final_metrics"] if final else g["comparisons"]
        if final:
            rows = [m for m in rows if m["method"] == g["chosen"]]
        measured = "; ".join(f"{known[m['method']]} {shown(m['mae'])}" for m in rows)
        results.append(f"# {plain(g['group'])}: {measured}")
    if extra["hierarchy"]:
        results.append(
            "# Uygulamadaki toplam, serilerin bu tahminleri toplanarak bulunur."
        )
    return [
        [line for text in c for line in text.split("\n")]
        for c in (data, methods, results)
    ]


def constants(code):
    if has(code, "SABIR"):
        return ["SABIR = 30  # bu kadar tur iyileşme olmazsa eğitim durur"]
    return []


def helpers_for(code):
    return [text.strip("\n") for name, text in HELPERS.items() if has(code, name)]


def torch_imports(code):
    lines = ["import torch"] if has(code, "torch") else []
    return lines + (["from torch import nn"] if has(code, "nn") else [])


def forecast_python(run, columns, path):
    """Whole script for one saved run; empty text when it has no code."""
    if not translatable(run):
        return ""
    names = {c["id"]: c["name"] for c in columns}
    parts = cells(run, names, f"pl.read_parquet({quote(path)})")
    body = bare("\n".join(line for c in parts for line in c))
    helpers = helpers_for(body)
    title = plain(names[run["spec"]["measurement"]])
    version = next(
        (v for p, v in run["advanced"]["provenance"]["environment"] if p == "torch"),
        "",
    )
    head = [
        f"# {run['advanced']['spec']['method'].upper()} ile tahmin: {title}",
        f"# Veri: {plain(Path(path).name)}",
        "# Gerekli paketler: pip install numpy pandas polars scipy torch",
        f"# Uygulama torch {plain(version)} kullandı; başka sürümde sayılar biraz oynayabilir.",
        "",
        "import numpy as np",
        "import pandas as pd",
        "import polars as pl",
        "import torch",
        "from scipy import stats",
        "from torch import nn",
        "",
        *constants("\n".join(helpers)),
    ]
    text = "\n".join(head)
    for block in helpers:
        text += "\n\n\n" + block
    text += "\n\n"
    for cell in parts:
        text += "\n" + "\n".join(cell) + "\n"
    return text
