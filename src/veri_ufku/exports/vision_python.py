"""Training of a saved image classifier as a script that needs no Veri_Ufku.

Yardımcılar `modeling/vision.py` ile aynı ağı aynı başlangıçla, aynı sırayla ve aynı
görüntülerle eğitir; testler çıkan başarıyı uygulamanınkiyle karşılaştırır.
"""

from pathlib import Path

from veri_ufku.exports import image_python as images
from veri_ufku.exports.cleaning_python import bare, has, plain, quote
from veri_ufku.exports.model_python import shown
from veri_ufku.modeling.vision_contracts import FROZEN, NETWORKS

NAMES = dict(small="Küçük CNN", large="Büyük CNN")
HELPERS = {
    "küçük_cnn": '''
def küçük_cnn(sınıf_sayısı):
    """Tek evrişim katmanı, 4 filtre."""
    return nn.Sequential(
        nn.Conv2d(3, 4, 3, padding=1),
        nn.ReLU(),
        nn.AdaptiveAvgPool2d((2, 2)),
        nn.Flatten(),
        nn.Linear(16, sınıf_sayısı),
    )
''',
    "büyük_cnn": '''
def büyük_cnn(sınıf_sayısı):
    """Üç evrişim bloğu: 16, 32 ve 64 filtre; her blok kenarı yarıya indirir."""
    katmanlar, kanal = [], 3
    for filtre in (16, 32, 64):
        katmanlar += [
            nn.Conv2d(kanal, filtre, 3, padding=1),
            nn.GroupNorm(4, filtre),
            nn.ReLU(),
            nn.MaxPool2d(2),
        ]
        kanal = filtre
    return nn.Sequential(
        *katmanlar,
        nn.AdaptiveAvgPool2d(1),
        nn.Flatten(),
        nn.Linear(kanal, sınıf_sayısı),
    )
''',
    "sayıya_çevir": '''
def sayıya_çevir(görüntüler):
    """Pikseller 0-255 yerine -1 ile 1 arasına gelir."""
    pikseller = np.stack([np.asarray(g) for g in görüntüler]).astype(np.float32)
    return (torch.from_numpy(pikseller / 255).permute(0, 3, 1, 2) - 0.5) / 0.5
''',
    "modeli_oku": '''
def modeli_oku(dosya, özet):
    """Uygulamanın kaydettiği modelin sayıları; dosya değiştiyse durur."""
    içerik = Path(dosya).read_bytes()
    if hashlib.sha256(içerik).hexdigest() != özet:
        raise SystemExit(f"Model dosyası eğitimdeki dosya değil: {dosya}")
    return {
        ad: torch.tensor(v["data"]).reshape(v["shape"])
        for ad, v in json.loads(içerik)["weights"]["pairs"]
    }
''',
    "cnn_eğit": '''
def cnn_eğit(
    kur,
    sınıf_sayısı,
    X,
    y,
    X_doğrulama,
    y_doğrulama,
    tur,
    hız,
    tohum,
    çevir,
    hazır=None,
    sabit=0,
):
    """Doğrulama görüntülerinde en az yanıldığı turdaki ağı geri verir."""
    torch.manual_seed(tohum)
    ağ = kur(sınıf_sayısı)
    if hazır:
        # Son katman dışında kayıtlı modelden başlar; ilk `sabit` parça değişmez.
        durum = ağ.state_dict()
        for ad in ağ[:-1].state_dict():
            durum[ad] = hazır[ad]
        ağ.load_state_dict(durum)
        ağ[:sabit].requires_grad_(False)
    öğrenen = [p for p in ağ.parameters() if p.requires_grad]
    adımlayıcı = torch.optim.Adam(öğrenen, lr=hız)
    kura = torch.Generator().manual_seed(tohum + 1)
    yanılma = nn.CrossEntropyLoss()
    en_iyi, en_az = None, float("inf")
    for _ in range(tur):
        ağ.train()
        veri = torch.utils.data.TensorDataset(X, y)
        for girdi, sınıf in torch.utils.data.DataLoader(
            veri, batch_size=8, shuffle=True, generator=kura
        ):
            if çevir:
                # Görüntülerin yarısı sağa sola çevrilir.
                seçilen = torch.rand(len(girdi), generator=kura) < 0.5
                girdi = girdi.clone()
                girdi[seçilen] = girdi[seçilen].flip(-1)
            adımlayıcı.zero_grad()
            yanılma(ağ(girdi), sınıf).backward()
            nn.utils.clip_grad_norm_(ağ.parameters(), 5)
            adımlayıcı.step()
        ağ.eval()
        with torch.no_grad():
            hata = yanılma(ağ(X_doğrulama), y_doğrulama).item()
        if hata < en_az:
            en_az, en_iyi = hata, copy.deepcopy(ağ.state_dict())
    ağ.load_state_dict(en_iyi)
    return ağ
''',
    "sınıfları_bul": '''
def sınıfları_bul(ağ, X):
    """Her görüntü için en olası sınıfın sırası."""
    with torch.no_grad():
        return ağ(X).argmax(1).numpy()
''',
}
BUILDERS = dict(small="küçük_cnn", large="büyük_cnn")


def translatable(run):
    """A finished class prediction, from scratch or continued from a saved model."""
    return bool(
        run["vision_spec"]["task"] in ("classification", "transfer")
        and run.get("mode") != "annotation_revision"
        and run["status"] == "completed"
        and run.get("model_weights")
    )


def pairs(name, rows):
    """`name = [(file, label), …]`, in the order the application used."""
    return [
        f"{name} = [",
        *[
            f"    ({quote(r['member'])}, {quote(r['annotation']['label'])}),"
            for r in rows
        ],
        "]",
    ]


def training_cells(run, number):
    """Cells after the prepared `görüntüler_N` of image_python.run_cells."""
    spec, metrics = run["vision_spec"], run["metrics"]
    network = spec.get("network", "small")
    rows = {r["row_id"]: r for r in run["images"]}
    parts = run["tensor_schema"]
    train = [rows[i] for i in parts["fit_row_ids"]]
    held = [rows[i] for i in parts["validation_row_ids"]]
    labels = run["model_labels"]
    threads = run["environment"].get("cpu_threads", 1)
    pictures = f"görüntüler_{number}"
    split = [
        "# Onayladığın etiketler; ağ yalnız eğitim listesinden öğrenir.",
        *pairs("eğitim", train),
        *pairs("doğrulama", held),
        "sınıflar = [" + ", ".join(quote(v) for v in labels) + "]",
        f"X = sayıya_çevir([{pictures}[ad] for ad, _ in eğitim])",
        "y = torch.tensor([sınıflar.index(sınıf) for _, sınıf in eğitim])",
        f"X_doğrulama = sayıya_çevir([{pictures}[ad] for ad, _ in doğrulama])",
        "y_doğrulama = torch.tensor([sınıflar.index(sınıf) for _, sınıf in doğrulama])",
    ]
    rate, base = spec["learning_rate"], NETWORKS[network]["learning_rate"]
    chosen = NAMES[network]
    plan = [(chosen, network, rate, "")]
    measured = [f"{chosen} {shown(metrics['accuracy'])}"]
    fit = []
    if spec["task"] == "transfer":
        chosen = "Kayıtlı modelden devam eden ağ"
        frozen = FROZEN[network][spec.get("relearn", "head")]
        plan = [
            (chosen, network, rate, f", hazır=hazır, sabit={frozen}"),
            ("Sıfırdan başlayan ağ", network, base, ""),
        ]
        measured = [
            f"kayıtlı modelden devam {shown(metrics['accuracy'])}",
            f"sıfırdan başlayan {shown(metrics.get('scratch_accuracy'))}",
        ]
        path = str(Path(spec["model_folder"]) / "model.json")
        fit += [
            "# Devam edilen model",
            f"dosya = {quote(path)}",
            f"özet = {quote(run['pretrained']['sha256'])}",
            "hazır = modeli_oku(dosya, özet)",
            "",
        ]
    elif "small_network_accuracy" in metrics:
        rival = NETWORKS["small"]["learning_rate"]
        plan.append((NAMES["small"], "small", rival, ""))
        measured.append(f"Küçük CNN {shown(metrics['small_network_accuracy'])}")
    fit += [
        "# Aynı bilgisayarda her çalıştırma aynı sonucu versin",
        f"torch.set_num_threads({threads})",
        "torch.backends.mkldnn.enabled = False",
        "torch.use_deterministic_algorithms(True)",
        "ayarlar = dict(",
        f"    tur={spec['epochs']},",
        f"    tohum={spec['seed']},",
        f"    çevir={spec['flip']},  # eğitimde sağa sola çevirerek çoğaltma",
        ")",
        "veriler = (len(sınıflar), X, y, X_doğrulama, y_doğrulama)",
        "ağlar = {",
    ]
    for title, item, speed, start in plan:
        fit += [
            f'    "{title}": cnn_eğit(',
            f"        {BUILDERS[item]}, *veriler, hız={speed!r}{start}, **ayarlar",
            "    ),",
        ]
    fit.append("}")
    measured.append(f"en sık sınıf {shown(metrics['baseline_accuracy'])}")
    scores = [
        "gerçek = y_doğrulama.numpy()",
        "for ad, ağ in ağlar.items():",
        "    doğru = (sınıfları_bul(ağ, X_doğrulama) == gerçek).mean()",
        '    print(f"{ad}: doğru bilme oranı {doğru:.6g}")',
        "en_sık = np.bincount(y.numpy()).argmax()",
        "oran = (gerçek == en_sık).mean()",
        'print(f"Hep en sık sınıfı söylemek: doğru bilme oranı {oran:.6g}")',
        "",
        f'tahmin = sınıfları_bul(ağlar["{chosen}"], X_doğrulama)',
        "for sıra, sınıf in enumerate(sınıflar):",
        "    sayılar = np.bincount(tahmin[gerçek == sıra], minlength=len(sınıflar))",
        '    print("Gerçekte", sınıf, dict(zip(sınıflar, sayılar.tolist())))',
        "# Uygulamanın ölçtüğü: " + ", ".join(measured),
        "# Son sınava ayrılan görüntüler burada kullanılmadı.",
    ]
    return [split, fit, scores]


def helpers_for(code):
    return [text.strip("\n") for name, text in HELPERS.items() if has(code, name)]


def standard_imports(code, others=()):
    """Sorted standard library lines; `others` come from the image helpers."""
    lines = [f"import {m}" for m in ("copy", "hashlib") if has(code, m)]
    return sorted([*lines, *others], key=lambda i: (i.startswith("from"), i))


def torch_imports(code):
    lines = ["import torch"] if has(code, "torch") else []
    return lines + (["from torch import nn"] if has(code, "nn") else [])


def vision_python(state, run, path_of):
    """Whole script for one saved run; empty text when it has no code."""
    if not translatable(run):
        return ""
    version = next(
        v for v in state["datasets"] if v["version_id"] == run["dataset_version"]
    )
    source = images.image_source(state, version, path_of)
    cells = images.run_cells(source, run["vision_spec"], 1) + training_cells(run, 1)
    code = bare("\n".join(line for c in cells for line in c))
    training = helpers_for(code)
    preparing = [t.strip("\n") for n, t in images.HELPERS.items() if has(code, n)]
    whole = bare("\n".join([*preparing, *training])) + "\n" + code
    first, pillow = images.image_imports(whole)
    name = plain(Path(source[0].get("path") or "").name)
    network = NAMES[run["vision_spec"].get("network", "small")]
    used = plain(str(run["environment"].get("torch", "")))
    text = "\n".join(
        [
            f"# {network} ile sınıf tahmini: {name}",
            "# Gerekli paketler: pip install numpy pillow torch",
            f"# Uygulama torch {used} kullandı; başka sürümde sayılar biraz oynayabilir.",
            "",
            *standard_imports(whole, first),
            "",
            "import numpy as np",
            "import torch",
            *pillow,
            "from torch import nn",
            "",
            *images.constants(whole),
        ]
    )
    for block in [*preparing, *training]:
        text += "\n\n\n" + block
    for cell in cells:
        text += "\n\n\n" + "\n".join(cell)
    return text + "\n"
