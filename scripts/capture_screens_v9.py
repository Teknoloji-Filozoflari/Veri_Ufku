"""Tasarım v9 ekran görüntüleri: her ekran koyu ve açık temada, gerçek QML arayüzü.

Başsız Qt ile uygulamayı açar, yapay yolcu verisiyle Projelerim → Aktar → İlk bakış →
Temizle → Keşfet → Analiz → Model → Sonuç yolunu yürür; ardından Öğren ve Defterim'i
gösterir. Her adım için görünen pencere ("…png") ve uzun pencere ("…-tam.png") yazılır.

    QT_QPA_PLATFORM=offscreen .venv/bin/python scripts/capture_screens_v9.py ÇIKTI_KLASÖRÜ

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

# GENISLIK=760: dar pencere (tek sütun) görüntüsü için pencere genişliği.
WIDTH, HEIGHT = int(os.environ.get("GENISLIK", "1366")), 860
# YUKSEKLIK=3600: uzun görüntünün yüksekliği (varsayılan 2400 piksel).
TALL = int(os.environ.get("YUKSEKLIK", "2400"))
# ÖLÇÜ=1: görüntü yazmaz; her ekranın kaydırma uzunluğunu (piksel) ve kaç ekran
# boyu ettiğini yazdırır. Önce/sonra karşılaştırması için.
MEASURE_ONLY = os.environ.get("OLCU") == "1"
# SADECE=ad1,ad2: yalnız bu adlı ekranların görüntüsünü yazar; sonuncusundan sonra çıkar.
ONLY = [n for n in os.environ.get("SADECE", "").split(",") if n]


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

    out = Path(sys.argv[1] if len(sys.argv) > 1 else "ekranlar")
    themes = [
        t for t in (sys.argv[2].split(",") if len(sys.argv) > 2 else ["dark", "light"])
    ]
    for theme in themes:
        (out / theme).mkdir(parents=True, exist_ok=True)

    work = Path(tempfile.mkdtemp(prefix="vu-v9-"))
    for key in ("CONFIG", "STATE", "CACHE", "DATA"):
        os.environ[f"XDG_{key}_HOME"] = str(work / key.lower())
    source = work / "yolcular.csv"
    passengers(source)

    app, window, _ = create_application()
    engine = app._veri_ufku_resources[0]
    projects = engine._projects_resources
    imports = engine._imports_resources
    data = engine._dataset_resources
    charts = engine._charts_resources
    ops = engine._operations_resources
    stats = engine._statistics_resources
    findings = engine._findings_resources
    prefs = app._veri_ufku_resources[6]

    def spin(predicate, timeout=30000):
        if MEASURE_ONLY:
            timeout = min(timeout, 8000)
        deadline = time.monotonic() + timeout / 1000
        while time.monotonic() < deadline:
            app.processEvents()
            try:
                if predicate():
                    return True
            except Exception:  # noqa: BLE001 — arayüz henüz kurulmamış olabilir
                pass
            QTest.qWait(20)
        if MEASURE_ONLY:
            return False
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

    def set_theme(theme):
        prefs.setTheme(theme)

    def page_height():
        scroll = item("pageScroll")
        if scroll is None:
            return None
        height = scroll.property("contentHeight")
        return int(height) if height else None

    def grab(name, tall=True):
        if ONLY and not any(name.startswith(n) for n in ONLY):
            return
        try:
            _grab(name, tall)
        finally:
            if ONLY and name.startswith(ONLY[-1]):
                sys.stdout.flush()
                os._exit(0)

    def _grab(name, tall=True):
        if MEASURE_ONLY:
            window.setWidth(WIDTH)
            window.setHeight(HEIGHT)
            QTest.qWait(700)
            app.processEvents()
            height = page_height()
            scroll_view = item("pageScroll")
            visible = int(scroll_view.property("height")) if scroll_view else HEIGHT
            print(
                f"ölçü {name}: içerik {height} px · görünür {visible} px"
                + (f" · {height / visible:.1f} ekran boyu" if height else ""),
                flush=True,
            )
            return
        for theme in themes:
            set_theme(theme)
            window.setWidth(WIDTH)
            window.setHeight(HEIGHT)
            QTest.qWait(500)
            app.processEvents()
            window.grabWindow().save(str(out / theme / f"{name}.png"))
            if tall:
                window.setHeight(TALL)
                QTest.qWait(700)
                app.processEvents()
                window.grabWindow().save(str(out / theme / f"{name}-tam.png"))
                window.setHeight(HEIGHT)
                QTest.qWait(200)
        print("görüntü", name, flush=True)

    status = 0
    try:
        window.setWidth(WIDTH)
        window.setHeight(HEIGHT)
        window.show()
        spin(lambda: not window.grabWindow().isNull())

        # 01 Projelerim: proje yokken boş hâl.
        grab("01a-projelerim-bos", tall=False)
        assert projects.create(str(work / "Titanik"))
        spin(lambda: projects.opened)

        # 02 Aktar: boş kaynak seçimi, sonra önizleme.
        item("moduleVeri").clicked.emit()
        QTest.qWait(600)
        grab("02a-aktar-bos")
        imports.choose(str(source))
        spin(lambda: not imports.busy)
        imports.refreshPreview()
        spin(lambda: not imports.busy and imports.ready)
        grab("02b-aktar-onizleme")
        imports.importData(False)
        spin(lambda: not imports.busy and len(data.datasets) > 0)
        QTest.qWait(900)
        spin(lambda: not data.busy, 60000)
        grab("02c-aktar-tablo")
        for card in ("dataSourceCard", "dataReadingCard2"):
            item(card).setProperty("expanded", True)
        QTest.qWait(300)
        grab("02d-aktar-kartlar")
        for card in ("dataSourceCard", "dataReadingCard2"):
            item(card).setProperty("expanded", False)

        # 03 İlk bakış
        item("moduleIncele").clicked.emit()
        # İlk bakış tabloyla açılır; özet ve tarama arka planda kendiliğinden çalışır.
        spin(lambda: (data.qualityResult or {}).get("dataset_version"), 60000)
        spin(lambda: not data.busy, 60000)
        findings.addNote("incele", "Yaşın beşte biri eksik; kabin çoğunlukla boş.")
        grab("03-ilk-bakis")
        item("inspectRowsSwitch_cards").clicked.emit()
        spin(lambda: item("columnCard_3") is not None)
        QTest.qWait(300)
        grab("03b-ilk-bakis-kartlar")
        evaluate(item("columnCards"), "chooseColumn(4)")
        evaluate(item("inspectScanCard_1"), "choose()")
        QTest.qWait(500)
        grab("03c-sutunu-tanit")
        evaluate(item("inspectScanCard_1"), "choose()")
        item("inspectViewSwitch_rows").clicked.emit()
        QTest.qWait(300)

        # 04 Temizle
        item("moduleHazirla").clicked.emit()
        spin(lambda: item("prepareSuggestion_0") is not None)
        item("prepareSuggestion_0").clicked.emit()
        spin(lambda: not ops.busy and ops.canApply, 60000)
        QTest.qWait(400)
        grab("04-temizle")

        # 05 Keşfet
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

        # 06 Analiz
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

        # 07 Model
        model_step = item("moduleModel")
        if model_step is not None and model_step.property("visible"):
            model_step.clicked.emit()
            spin(lambda: item("modelQuickTarget") is not None)
            target = item("modelQuickTarget")
            index = [c["name"] for c in data.datasetColumns].index("hayatta")
            target.setProperty("currentIndex", index)
            target.activated.emit(index)
            grab("07-model")

        # 08 Sonuç
        item("moduleRapor").clicked.emit()
        spin(lambda: window.property("raporlaOpen"))
        QTest.qWait(800)
        grab("08-sonuc")

        # 08b Sonuç: rapor oluşturulmuş, gözden geçirilmiş hâli
        builder = engine._report_builder_resources
        item("reportLayoutBuild").clicked.emit()
        spin(lambda: not builder.busy, 90000)
        QTest.qWait(600)
        item("reportLayoutReviewed").setProperty("checked", True)
        QTest.qWait(400)
        grab("08b-sonuc-rapor")

        # 09 Öğren
        window.setProperty("selectedSection", 7)
        QTest.qWait(900)
        grab("09-ogren")

        # 10 Defterim: kendi sayfası.
        window.setProperty("selectedSection", 4)
        QTest.qWait(500)
        evaluate(window, 'openNotebook("")')
        QTest.qWait(600)
        grab("10-defterim", tall=False)

        # 01b Projelerim: açık proje ilerleyişi.
        window.setProperty("selectedSection", 0)
        spin(lambda: window.property("hubOpen"))
        grab("01b-projelerim-acik", tall=False)
    except Exception:  # noqa: BLE001
        traceback.print_exc()
        status = 1
    finally:
        sys.stdout.flush()
        os._exit(status)


if __name__ == "__main__":
    main()
