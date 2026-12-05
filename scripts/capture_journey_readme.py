"""README ekran görüntüleri: yedi adımlık veri yolculuğu, gerçek QML arayüzü.

Başsız Qt ile uygulamayı açar, küçük bir yolcu verisiyle Projelerim → Aktar →
İlk bakış → Temizle → Keşfet → Analiz → Model → Sonuç yolunu yürür ve her
adımın görüntüsünü `docs/evidence/journey/screens/` altına yazar.

    QT_QPA_PLATFORM=offscreen .venv/bin/python scripts/capture_journey_readme.py

Görüntüler tasarım maketi değildir; fiziksel masaüstü ve insan kullanılabilirlik
testinin yerine geçmez.
"""

import os
import random
import sys
import tempfile
import time
import traceback
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QUICK_BACKEND", "software")

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "evidence" / "journey" / "screens"


def passengers(path):
    """Titanik benzeri, tamamen yapay ve tekrarlanabilir yolcu tablosu."""
    rng = random.Random(1)
    rows = [
        "yolcu_id,hayatta,sinif,cinsiyet,yas,kardes_es,ebeveyn_cocuk,ucret,liman,kabin"
    ]
    for i in range(1, 892):
        sinif = rng.choices([1, 2, 3], [0.24, 0.21, 0.55])[0]
        cins = rng.choice(["erkek", "kadın"])
        p = 0.2 + (0.5 if cins == "kadın" else 0) + {1: 0.2, 2: 0.1, 3: 0}[sinif]
        hay = 1 if rng.random() < min(p, 0.95) else 0
        yas = "" if rng.random() < 0.2 else str(abs(round(rng.gauss(30, 14), 1)))
        mu = {1: 3.5, 2: 2.8, 3: 2.2}[sinif]
        ucret = round(rng.lognormvariate(mu, 0.6), 2)
        liman = rng.choices(["S", "C", "Q", ""], [0.72, 0.19, 0.087, 0.003])[0]
        kabin = f"C{rng.randint(1, 120)}" if sinif == 1 and rng.random() < 0.8 else ""
        kardes = rng.choice([0, 0, 0, 1, 1, 2])
        ebeveyn = rng.choice([0, 0, 0, 1, 2])
        rows.append(
            f"{i},{hay},{sinif},{cins},{yas},{kardes},{ebeveyn},{ucret},{liman},{kabin}"
        )
    path.write_text("\n".join(rows) + "\n", encoding="utf8")


def main():
    from PySide6.QtCore import QObject
    from PySide6.QtQml import QQmlEngine, QQmlExpression
    from PySide6.QtQuick import QQuickItem
    from PySide6.QtTest import QTest

    from veri_ufku.app import create_application

    work = Path(tempfile.mkdtemp(prefix="vu-readme-"))
    for key in ("CONFIG", "STATE", "CACHE", "DATA"):
        os.environ[f"XDG_{key}_HOME"] = str(work / key.lower())
    source = work / "yolcular.csv"
    passengers(source)
    OUT.mkdir(parents=True, exist_ok=True)

    app, window, _ = create_application()
    engine = app._veri_ufku_resources[0]
    projects = engine._projects_resources
    imports = engine._imports_resources
    data = engine._dataset_resources
    charts = engine._charts_resources
    ops = engine._operations_resources
    stats = engine._statistics_resources
    findings = engine._findings_resources

    def spin(predicate, timeout=30000):
        deadline = time.monotonic() + timeout / 1000
        while time.monotonic() < deadline:
            app.processEvents()
            try:
                if predicate():
                    return True
            except Exception:  # noqa: BLE001 — arayüz henüz kurulmamış olabilir
                pass
            QTest.qWait(20)
        raise TimeoutError("koşul zaman aşımına uğradı")

    def visual(node, name):
        if node is None:
            return None
        if isinstance(node, QObject) and node.objectName() == name:
            return node
        children = node.childItems() if isinstance(node, QQuickItem) else []
        for child in children:
            found = visual(child, name)
            if found is not None:
                return found
        return None

    def item(name):
        return window.findChild(QObject, name) or visual(window.contentItem(), name)

    def evaluate(obj, expression):
        return QQmlExpression(
            QQmlEngine.contextForObject(obj), obj, expression
        ).evaluate()

    def grab(name):
        QTest.qWait(400)
        app.processEvents()
        window.grabWindow().save(str(OUT / f"{name}.png"))
        print("görüntü", name)

    status = 0
    try:
        window.setWidth(1366)
        window.setHeight(860)
        window.show()
        spin(lambda: not window.grabWindow().isNull())
        assert projects.create(str(work / "Titanik"))
        spin(lambda: projects.opened)

        # 1 Aktar: dosya seçildi, önizleme ve İçe aktar düğmesi görünür.
        item("moduleVeri").clicked.emit()
        imports.choose(str(source))
        spin(lambda: not imports.busy)
        imports.refreshPreview()
        spin(lambda: not imports.busy and imports.ready)
        grab("02-aktar")
        imports.importData(False)
        spin(lambda: not imports.busy and len(data.datasets) > 0)

        # 2 İlk bakış: sütun kartları, tekrar ve aykırı taraması kendiliğinden.
        item("moduleIncele").clicked.emit()
        spin(lambda: item("columnCard_3") is not None)
        spin(lambda: (data.qualityResult or {}).get("dataset_version"), 60000)
        spin(lambda: not data.busy, 60000)
        findings.addNote("incele", "Yaşın beşte biri eksik; kabin çoğunlukla boş.")
        grab("03-ilk-bakis")

        # 3 Temizle: ilk bakıştan gelen öneri, önce–sonra önizleme.
        item("moduleHazirla").clicked.emit()
        spin(lambda: item("prepareSuggestion_0") is not None)
        item("prepareSuggestionFill_0").clicked.emit()
        spin(lambda: not ops.busy and ops.canApply, 60000)
        grab("04-temizle")

        # 4 Keşfet: amaç kartı ve sütunlar; grafik kendiliğinden çizilir.
        item("moduleGrafik").clicked.emit()
        spin(lambda: window.property("gorsellestirOpen"))
        workspace = item("visualizeWorkspace")
        evaluate(workspace, "applyPurpose(purposeCards[1])")
        names = [c["name"] for c in charts.columns]
        slot_x = item("visualizeSlotX")
        slot_x.setProperty("currentIndex", names.index("ucret"))
        slot_x.activated.emit(names.index("ucret"))
        slot_group = item("visualizeSlotGroup")
        slot_group.setProperty("currentIndex", names.index("sinif") + 1)
        slot_group.activated.emit(names.index("sinif") + 1)
        QTest.qWait(500)
        spin(lambda: charts.current and not charts.busy, 60000)
        item("chartPin").clicked.emit()
        spin(lambda: findings.count >= 2, 60000)
        grab("05-kesfet")

        # 5 Analiz: soru kurucu → önkontrol → sade sonuç.
        item("moduleIstatistik").clicked.emit()
        spin(lambda: window.property("istatistikOpen"))
        item("statisticsQuestionCard_0").clicked.emit()
        columns = [c["name"] for c in stats.columns]
        item("statisticsBuilderX").setProperty("currentIndex", columns.index("ucret"))
        item("statisticsBuilderGroup").setProperty(
            "currentIndex", columns.index("hayatta")
        )
        item("statisticsBuilderIndependent").setProperty("checked", True)
        item("statisticsBuilderPreflight").clicked.emit()
        QTest.qWait(300)
        spin(lambda: not stats.busy and stats.preflightCurrent, 60000)
        box = item("statisticsAssumptions")
        box.setProperty("checked", True)
        box.clicked.emit()
        QTest.qWait(300)
        spin(lambda: not stats.busy and bool(stats.result), 60000)
        item("statisticsPin").clicked.emit()
        spin(lambda: findings.count >= 3, 60000)
        grab("06-analiz")

        # 6 Model: hedefi seç, sütunları işaretle.
        model_step = item("moduleModel")
        if model_step is not None and model_step.property("visible"):
            model_step.clicked.emit()
            spin(lambda: item("modelQuickTarget") is not None)
            target = item("modelQuickTarget")
            index = [c["name"] for c in data.datasetColumns].index("hayatta")
            target.setProperty("currentIndex", index)
            target.activated.emit(index)
            grab("07-model")

        # 7 Sonuç: defter yolculuk sırasıyla rapor taslağına döner.
        item("moduleRapor").clicked.emit()
        spin(lambda: window.property("raporlaOpen"))
        QTest.qWait(800)
        grab("08-sonuc")

        # Projelerim: açık projenin ilerleyişi ve sıradaki adım.
        window.setProperty("selectedSection", 0)
        spin(lambda: window.property("hubOpen"))
        grab("01-projelerim")
    except Exception:  # noqa: BLE001
        traceback.print_exc()
        status = 1
    finally:
        sys.stdout.flush()
        os._exit(status)


if __name__ == "__main__":
    main()
