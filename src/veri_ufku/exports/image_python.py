"""Pillow/NumPy script for the image preparation chosen on the image screen.

Uygulama bu kodu çalıştırmaz; kullanıcı kopyalar ya da kaydeder. Yardımcı işlevler
`modeling/image_edits.py` ile aynı hesabı yapar; testler iki sonucu piksel piksel karşılaştırır.
"""

import zipfile
from pathlib import Path

from veri_ufku.exports.cleaning_python import bare, has, plain, quote
from veri_ufku.importers.images import SUFFIXES
from veri_ufku.modeling.image_edits import DEFAULTS, ImageEdits

HELPERS = {
    "klasördeki_görüntüler": '''
def klasördeki_görüntüler(klasör):
    """Alt klasörler dahil bütün görüntü dosyalarının adları."""
    return sorted(
        yol.relative_to(klasör).as_posix()
        for yol in klasör.rglob("*")
        if yol.suffix.lower() in UZANTILAR
    )
''',
    "görüntüyü_aç": '''
def görüntüyü_aç(dosya):
    """Görüntüyü RGB olarak açar; telefonun yazdığı yön bilgisini uygular."""
    with Image.open(dosya) as açık:
        return ImageOps.exif_transpose(açık).convert("RGB")
''',
    "kırp": '''
def kırp(görüntü, sol, üst, sağ, alt):
    """Kalan alanı 0 ile 1 arasındaki paylarla seçer: sol=0.1, soldan %10 keser."""
    en, boy = görüntü.size
    köşeler = (sol * en, üst * boy, sağ * en, alt * boy)
    return görüntü.crop([int(k) for k in köşeler])
''',
    "kontrastı_eşitle": '''
def kontrastı_eşitle(görüntü):
    """Parlaklık değerlerini eşit dağıtır; renkler aynı kalır."""
    parlaklık, mavi, kırmızı = görüntü.convert("YCbCr").split()
    yeni = Image.merge("YCbCr", (ImageOps.equalize(parlaklık), mavi, kırmızı))
    return yeni.convert("RGB")
''',
    "kenarları_bul": '''
def kenarları_bul(görüntü):
    """Sobel: parlaklığın hızlı değiştiği yer beyaz, düz alan siyah olur."""
    gri = np.pad(np.asarray(görüntü.convert("L"), dtype=np.int32), 1, mode="edge")
    yan = gri[:-2] + 2 * gri[1:-1] + gri[2:]
    dik = gri[:, :-2] + 2 * gri[:, 1:-1] + gri[:, 2:]
    güç = np.hypot(yan[:, 2:] - yan[:, :-2], dik[2:] - dik[:-2]) / 4
    pikseller = np.clip(np.rint(güç), 0, 255).astype(np.uint8)
    return Image.fromarray(pikseller).convert("RGB")
''',
    "kopyasını_kaydet": '''
def kopyasını_kaydet(görüntü, klasör, ad):
    """PNG kopya yazar; var olan bir dosyanın üzerine yazmaz."""
    hedef = klasör / PurePosixPath(ad).with_suffix(".png")
    if hedef.exists():
        hedef = hedef.with_name(f"{hedef.stem}_{PurePosixPath(ad).suffix[1:]}.png")
    hedef.parent.mkdir(parents=True, exist_ok=True)
    with hedef.open("xb") as dosya:
        görüntü.save(dosya, format="PNG")
''',
}
CONTRAST_CALLS = dict(
    stretch="ImageOps.autocontrast(görüntü, cutoff=1, preserve_tone=True)",
    equalize="kontrastı_eşitle(görüntü)",
)


def step_lines(edits):
    """One line per chosen step, in the order the application uses."""
    lines = []
    if tuple(edits.crop) != ImageEdits.crop:
        names = ("sol", "üst", "sağ", "alt")
        box = ", ".join(f"{n}={v!r}" for n, v in zip(names, edits.crop, strict=True))
        lines.append(f"görüntü = kırp(görüntü, {box})")
    if edits.gray:
        lines.append('görüntü = görüntü.convert("L").convert("RGB")  # gri ton')
    if edits.contrast != "none":
        lines.append(f"görüntü = {CONTRAST_CALLS[edits.contrast]}")
    if edits.blur:
        lines.append(
            f"görüntü = görüntü.filter(ImageFilter.GaussianBlur({edits.blur!r}))"
        )
    if edits.edges:
        lines.append("görüntü = kenarları_bul(görüntü)")
    return lines


def source_cell(source, manifest, copy):
    """(lines, how one image is opened) for the folder, or the copy the project keeps."""
    folder = Path(source.get("path") or "")
    if folder.name == "images.json":
        folder = folder.parent
    if folder.is_dir():
        lines = [f"kaynak = Path({quote(folder)})"]
        if manifest:
            lines += [
                "# Görüntülerin adları images.json dosyasında yazıyor.",
                'metin = (kaynak / "images.json").read_text(encoding="utf-8")',
                'adlar = [kayıt["file"] for kayıt in json.loads(metin)["images"]]',
            ]
        else:
            lines.append("adlar = klasördeki_görüntüler(kaynak)")
        return lines, "görüntüyü_aç(kaynak / ad)"
    lines = [
        "# Görüntüler, projede saklanan kopyadan okunuyor.",
        f"kaynak = zipfile.ZipFile({quote(copy)})",
    ]
    if manifest:
        lines += [
            'metin = kaynak.read("images.json")',
            'adlar = [kayıt["file"] for kayıt in json.loads(metin)["images"]]',
        ]
    else:
        lines += [
            "adlar = sorted(",
            "    ad",
            "    for ad in kaynak.namelist()",
            "    if PurePosixPath(ad).suffix.lower() in UZANTILAR",
            ")",
        ]
    return lines, "görüntüyü_aç(kaynak.open(ad))"


def image_source(state, version, path_of):
    """What source_cell needs, from the project's own records."""
    source = next(s for s in state["sources"] if s["id"] == version["source_id"])
    copy = str(path_of(source["copy_uri"]))
    with zipfile.ZipFile(copy) as bundle:
        manifest = "images.json" in bundle.namelist()
    return source, manifest, copy


def preparation(source, edits, number=""):
    """(lines that read the names and define the steps, one prepared image)."""
    end = f"_{number}" if number else ""
    lines, opened = source_cell(*source)
    steps = step_lines(edits)
    if steps:
        lines += [
            "",
            "",
            f"def hazırla{end}(görüntü):",
            '    """Adımlar bu sırayla uygulanır; dosyaların değişmez."""',
            *[f"    {s}" for s in steps],
            "    return görüntü",
        ]
        opened = f"hazırla{end}({opened})"
    return lines, opened


def run_cells(source, spec, number):
    """The images one saved run worked on: prepared, then shrunk to its size."""
    lines, opened = preparation(source, edits_of(spec), number)
    edge = spec["size"]
    return [
        lines,
        [
            f"# Çalışmada kullanılan küçük hali: {edge} x {edge} piksel",
            f"görüntüler_{number} = {{",
            f"    ad: {opened}.resize(",
            f"        ({edge}, {edge}), Image.Resampling.BILINEAR",
            "    )",
            "    for ad in adlar",
            "}",
            f'print("Görüntü {number}:", len(görüntüler_{number}), "görüntü hazır")',
        ],
    ]


def constants(code):
    """UZANTILAR, when a helper or a cell asks for it."""
    if not has(code, "UZANTILAR"):
        return []
    names = ", ".join(quote(s) for s in sorted(SUFFIXES))
    return [f"UZANTILAR = {{{names}}}"]


def image_imports(code):
    """(standard library lines, Pillow line) this code needs."""
    first = [f"import {m}" for m in ("json", "zipfile") if has(code, m)]
    paths = [n for n in ("Path", "PurePosixPath") if has(code, n)]
    if paths:
        first.append("from pathlib import " + ", ".join(paths))
    pillow = [n for n in ("Image", "ImageFilter", "ImageOps") if has(code, n)]
    return first, ["from PIL import " + ", ".join(pillow)] if pillow else []


def image_python(state, version, path_of, edits):
    """Whole script: read the folder, prepare every image, write PNG copies."""
    source = image_source(state, version, path_of)
    lines, opened = preparation(source, edits)
    cells = [
        lines,
        [
            "# Kopyalar yeni bir klasöre yazılır; klasör zaten varsa kod durur.",
            'hedef = Path("hazir_goruntuler")',
            "hedef.mkdir()",
            "for ad in adlar:",
            f"    kopyasını_kaydet({opened}, hedef, ad)",
            'print(len(adlar), "görüntü kaydedildi:", hedef.resolve())',
        ],
    ]
    code = bare("\n".join(line for c in cells for line in c))
    helpers = [t.strip("\n") for n, t in HELPERS.items() if has(code, n)]
    whole = bare("\n".join(helpers)) + "\n" + code
    first, pillow = image_imports(whole)
    numeric = ["import numpy as np"] if has(whole, "np") else []
    name = plain(Path(source[0].get("path") or "").name)
    head = [
        f"# Görüntü hazırlığı: {name}",
        "# Gerekli paketler: pip install " + ("numpy " if numeric else "") + "pillow",
        "",
        *first,
        "",
        *numeric,
        *pillow,
    ]
    if fixed := constants(whole):
        head += ["", *fixed]
    text = "\n".join(head)
    for helper in helpers:
        text += "\n\n\n" + helper
    for cell in cells:
        text += "\n\n\n" + "\n".join(cell)
    return text + "\n"


def edits_of(spec):
    """The preparation part of a saved vision run."""
    return ImageEdits.from_dict({k: spec[k] for k in ("crop", *DEFAULTS) if k in spec})
