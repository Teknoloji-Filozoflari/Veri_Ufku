"""The installation inventory and its checks in plain words."""

from veri_ufku.ui.privacy_report import size

GROUPS = {
    "core": "Uygulamanın kendisi",
    "arrays": "Çok boyutlu diziler",
    "audio": "Ses",
    "audio-speech": "Konuşmayı yazıya çevirme",
    "bayes": "Bayes yöntemleri",
    "boosting": "Boosting modelleri",
    "connectors": "Veritabanı ve bulut bağlantıları",
    "formats": "Ek dosya türleri",
    "geospatial": "Harita verisi",
    "graphs": "Ağ analizi",
    "neural": "Derin öğrenme",
    "privacy": "Anahtar ve şifreleme",
    "statistics-advanced": "İleri istatistik",
}


def state(packages):
    missing = sum(p["actual"] is None for p in packages)
    other = sum(p["actual"] not in (None, p["expected"]) for p in packages)
    if missing == len(packages):
        return "kurulu değil"
    if missing:
        return f"{missing} paket eksik"
    if other:
        return f"kurulu, {other} paketin sürümü farklı"
    return "kurulu"


def inventory(report):
    if not report:
        return {}
    same = report["python_match"]
    return dict(
        headline="Bu bilgisayardaki kurulum",
        rows=[
            [
                "Python",
                report["python"]
                + ("" if same else f" (beklenen {report['expected_python']})"),
            ],
            ["Arayüz (Qt)", report["qt"]["version"]],
            *[
                [GROUPS.get(name, name), state(group["packages"])]
                for name, group in report["groups"].items()
            ],
        ],
        notes=["Kurulu görünen paket denenmedi; yalnız sürümüne bakıldı."],
    )


def outcome(result):
    if not result:
        return {}
    action = result.get("action")
    if action == "export":
        return dict(headline="Kurulum raporu kaydedildi.")
    if action == "import-review":
        found = result["differences"]
        return dict(
            headline="İki kurulum aynı."
            if not found
            else f"{len(found)} paketin sürümü farklı.",
            rows=[
                [
                    d["name"],
                    f"raporda {d['imported'] or 'yok'}, burada {d['current'] or 'yok'}",
                ]
                for d in found[:30]
            ],
            notes=[f"İlk 30 fark gösteriliyor; toplam {len(found)}."]
            if len(found) > 30
            else [],
        )
    if action == "model-cache-inspection":
        files = result["files"]
        return dict(
            headline=f"Klasörde {len(files)} dosya var ({size(result['bytes'])}).",
            rows=[
                [f"{i + 1}. dosya", f"{f['format']} · {size(f['bytes'])}"]
                for i, f in enumerate(files)
            ],
            notes=["Dosyalar yalnız okundu; modelin çalışıp çalışmadığına bakılmadı."],
        )
    if result.get("schema") == "UpdatePlan/v1":
        return dict(
            headline="Güncelleme dosyası sağlam: kodu yayın sayfasındakiyle aynı.",
            rows=[
                ["Dosya boyutu", size(result["size"])],
                [
                    "Eski sürüme dönmek için",
                    "flatpak update --user --commit="
                    + result["current_commit"]
                    + " org.veriufku.Veri_Ufku",
                ],
            ],
            notes=[
                "Bu kontrol dosyayı kimin yayımladığını göstermez; kodu yalnız resmî yayın sayfasından al."
            ],
        )
    return {}
