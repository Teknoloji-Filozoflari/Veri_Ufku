"""Developer QTest walkthrough and Qt accessibility probe; never a user/AT test.

Yolculuk (Projelerim → Aktar → İlk bakış → Temizle → Keşfet → Sonuç → Analiz → Model →
tahmin) yalnız gerçek tuşlarla yürünür: Tab odak getirir, Boşluk düğmeyi/kutuyu çalıştırır,
oklar açılır kutuyu değiştirir, yapıştırma metin kutusunu doldurur. Yalnız iki şey düzenekten
gelir ve kayda `fixture_setup` olarak yazılır: ilk klasör (XDG) ve işletim sisteminin yerel dosya
seçme penceresi (çevrimdışı ekranda sürülemez; seçilen yol denetleyiciye verilir, sonrası tuştur).
"""

import argparse
import hashlib
import json
import os
import platform
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path

CSV_ROWS = 120


def run(output, package_root=None, walkthrough=True):
    # Fixtures only: initial folder and XDG are isolated; actions use actual keys.
    with tempfile.TemporaryDirectory(prefix="vu25-", dir=output.parent) as tmp:
        root = Path(tmp)
        for key in ("CONFIG", "CACHE", "STATE"):
            os.environ["XDG_" + key + "_HOME"] = str(root / key.lower())
        if package_root:
            import sys

            sys.path.insert(0, str(package_root))
        from PySide6.QtCore import QObject, QPointF, Qt, QUrl, qVersion
        from PySide6.QtGui import QAccessible
        from PySide6.QtQml import QQmlEngine, QQmlExpression
        from PySide6.QtQuick import QQuickItem
        from PySide6.QtTest import QTest

        from veri_ufku.app import create_application

        app, window, bridge = create_application()
        engine = app._veri_ufku_resources[0]
        preferences = app._veri_ufku_resources[-2]
        projects = engine._projects_resources
        imports = engine._imports_resources
        data = engine._dataset_resources
        operations = engine._operations_resources
        charts = engine._charts_resources
        statistics = engine._statistics_resources
        preparation = engine._preparation_resources
        validation = engine._validation_resources
        lifecycle = engine._lifecycle_resources
        reports = engine._report_builder_resources
        QAccessible.setActive(True)
        actions, scenarios, screenshots = [], [], []

        def spin(predicate, timeout=30000):
            deadline = time.monotonic() + timeout / 1000
            while time.monotonic() < deadline:
                app.processEvents()
                if predicate():
                    return
                QTest.qWait(5)
            raise AssertionError("Timeout")

        def visual(node, name, found=None):
            # Aynı adı taşıyan gizli kopyalar olabilir (ör. Aktar'daki salt not görünümü);
            # görünen kopya önce gelir.
            found = [] if found is None else found
            if node.objectName() == name:
                found.append(node)
            for child in node.childItems():
                visual(child, name, found)
            return found

        def item(name):
            app.processEvents()
            QTest.qWait(20)
            matches = visual(window.contentItem(), name)
            shown = [m for m in matches if m.isVisible()]
            value = (
                shown[0]
                if shown
                else matches[0]
                if matches
                else window.findChild(QQuickItem, name)
            )
            if value is None:
                print(
                    "MISSING",
                    name,
                    "section",
                    window.property("selectedSection"),
                    "columns",
                    imports.columns,
                    "source",
                    imports.sourcePath,
                    flush=True,
                )
            assert value is not None, name
            return value

        def focus(name):
            target = item(name)
            assert target.isVisible() and target.isEnabled(), name
            visited = []
            for _ in range(1200):
                current = window.activeFocusItem()
                ancestor = current
                while ancestor and ancestor is not target:
                    ancestor = ancestor.parentItem()
                if ancestor is target:
                    QTest.qWait(10)
                    return target
                visited.append(
                    (current.objectName(), current.metaObject().className())
                    if current
                    else "null"
                )
                QTest.keyClick(window, Qt.Key_Tab)
                app.processEvents()
                QTest.qWait(1)  # Allow popup/focus transitions to finish between keys.
            window.grabWindow().save(
                str(output.with_name(output.stem + "-focus-failure.png"))
            )
            raise AssertionError(f"Tab cannot reach {name}: {visited[-30:]}")

        def click(name):
            focus(name)
            QTest.keyClick(window, Qt.Key_Space)
            app.processEvents()
            actions.append(dict(action="Space", control=name))

        def write(name, text):
            focus(name)
            QTest.keyClick(window, Qt.Key_A, Qt.ControlModifier)
            app.clipboard().setText(text)
            QTest.keyClick(window, Qt.Key_V, Qt.ControlModifier)
            QTest.keyClick(window, Qt.Key_Tab)
            app.processEvents()
            assert item(name).property("text") == text, name
            actions.append(dict(action="keyboard paste", control=name))

        def choose(name, index):
            target = focus(name)
            # Closed ComboBox arrows activate its real selected-value handler.
            for _ in range(abs(index - target.property("currentIndex"))):
                target = item(name)
                key = (
                    Qt.Key_Down
                    if target.property("currentIndex") < index
                    else Qt.Key_Up
                )
                QTest.keyClick(window, key)
                app.processEvents()
            assert item(name).property("currentIndex") == index, (
                name,
                index,
                item(name).property("currentIndex"),
                window.activeFocusItem().objectName(),
            )
            actions.append(dict(action="arrow selection", control=name, index=index))

        def nav(index):
            QTest.keyClick(window, Qt.Key_1 + index, Qt.ControlModifier)
            spin(lambda: window.property("selectedSection") == index)

        def wait(controller, timeout=120000):
            # Denetleyici bitince proje yayımı da bitmeli; yoksa sonraki işlem reddedilir.
            spin(lambda: not controller.busy and not projects.busy, timeout)
            assert not controller.errorText, controller.errorText

        def snap(name):
            QTest.qWait(100)
            dest = output.with_name(output.stem + "-" + name + ".png")
            assert window.grabWindow().save(str(dest))
            screenshots.append(str(dest))

        def choose_file(path):
            # İşletim sisteminin yerel dosya penceresi çevrimdışı ekranda sürülemez:
            # seçilen yol denetleyiciye verilir; önizleme ve içe aktarma yine tuşlarla gider.
            imports.choose(str(path))
            wait(imports)
            assert not imports.errorText, imports.errorText

        try:
            window.setWidth(1366)
            window.setHeight(900)
            spin(lambda: not window.grabWindow().isNull())
            nav(0)
            # F1 odaktaki ekranın yardımını açar; Escape kapatır ve odağı geldiği yere verir.
            focus("projectHubNew")
            QTest.keyClick(window, Qt.Key_F1)
            spin(lambda: window.property("infoOpen"))
            assert engine._learning_resources.article["id"]
            QTest.keyClick(window, Qt.Key_Escape)
            spin(lambda: not window.property("infoOpen"))
            assert window.activeFocusItem().objectName() == "projectHubNew"
            engine._guide_resources.close()
            if walkthrough:
                # Starting folder is a fixture, same tree chooser and publication path.
                click("projectHubNew")
                window.findChild(QObject, "projectLocationPicker").setProperty(
                    "currentFolder", QUrl.fromLocalFile(str(root))
                )
                click("chooseProjectLocationButton")
                spin(lambda: not engine._folders_resources.busy)
                click("projectLocationPickerChoose")
                click("confirmProjectPathButton")
                spin(lambda: projects.opened and not projects.busy)
                assert projects.opened and not projects.errorText
                source = root / "input.csv"
                # Grup adları farklı uzunlukta: başlık satırı kendiliğinden algılanır.
                # x tamsayıdır: model yeni veriye uygulanırken sütun türleri birebir eşleşmelidir.
                source.write_text(
                    "x,y,g\n"
                    + "".join(
                        f"{'' if i == 2 else i + 1},{2 * i + 3.5},{'ilk' if i < 60 else 'ikinci'}\n"
                        for i in range(CSV_ROWS)
                    )
                )
                source_hash = hashlib.sha256(source.read_bytes()).hexdigest()
                assert window.property("selectedSection") == 1
                choose_file(source)
                assert [c["name"] for c in imports.columns] == ["x", "y", "g"]
                click("importAdvancedButton")
                choose("importDelimiter", 0)
                click("previewCsvButton")
                wait(imports)
                click("importCsvButton")
                wait(imports)
                spin(lambda: len(projects.draft["datasets"]) == 1)
                click("stepNext")  # İlk bakış
                spin(lambda: window.property("dataPane") == "quality")
                # Sütun kartı seçilince "Sütunlar ve notlar" ayrıntısı açılır; açılmadıysa başlıktan açılır.
                click("inspectRowsSwitch_cards")  # İlk bakış tabloyla açılır
                click("columnCard_0")
                if not item("columnTechnicalCard").isVisible():
                    scan = item("inspectScanCard_1")
                    QQmlExpression(
                        QQmlEngine.contextForObject(scan), scan, "choose()"
                    ).evaluate()
                # Sütun profili "Teknik ayrıntı" kartının içindedir; kapalı gelir.
                item("columnTechnicalCard").setProperty("expanded", True)
                app.processEvents()
                spin(lambda: item("profileTarget").isVisible())
                choose("profileTarget", 0)
                click("computeColumnProfile")
                wait(data)
                assert data.profileResult["column_id"]
                click("saveColumnProfile")
                scenarios.append(
                    dict(
                        id="W25-01",
                        result="passed",
                        scope="create project / CSV preview / import / full profile",
                        fixture_setup="initial folder, XDG and native file dialog path",
                    )
                )
                original_version = data.dataset()["version_id"]
                snap("profile")
                nav(2)
                spin(
                    lambda: bool(visual(window.contentItem(), "prepareSuggestion_0")),
                    60000,
                )
                click("prepareSuggestion_0")  # x sütunundaki boş değeri doldur
                spin(lambda: operations.canApply, 60000)
                assert not operations.errorText, operations.errorText
                click("operationApply")
                wait(operations)
                assert data.dataset()["version_id"] != original_version
                click("prepareCatalogChip_9")
                click("operationUndo")
                wait(operations)
                assert data.dataset()["import_metadata"]["row_count"] == CSV_ROWS
                assert data.dataset()["version_id"] == original_version
                scenarios.append(
                    dict(
                        id="W25-02",
                        result="passed",
                        scope="suggested missing fill / full preview / publication / undo",
                    )
                )
                snap("clean")
                nav(3)
                click("visualizePurposeCard_1")
                spin(lambda: charts.current and not charts.busy, 60000)
                assert not charts.errorText, charts.errorText
                assert not charts.provider.image.isNull()
                snap("chart")
                click("chartPin")
                wait(charts)
                nav(6)
                click("reportLayoutBuild")
                wait(reports)
                click("reportLayoutReviewed")
                item("reportCatalogPanel").setProperty(
                    "destination", str(root / "report.html")
                )
                click("reportExportHtml")
                wait(reports)
                assert (root / "report.html").is_file()
                scenarios.append(
                    dict(
                        id="W25-03",
                        result="passed",
                        scope="histogram / pinned to notebook / HTML report",
                        sample_label=charts.result["scope"],
                    )
                )
                snap("report")
                nav(4)
                click("statisticsQuestionCard_0")
                choose("statisticsBuilderGroup", 2)
                write("statisticsBuilderUnit", "puan")
                if not item("statisticsBuilderIndependent").property("checked"):
                    click("statisticsBuilderIndependent")
                click("statisticsBuilderPreflight")
                wait(statistics)
                # Varsayımları işaretlemek tam analizi başlatır (ayrı bir "Çalıştır" düğmesi yok).
                click("statisticsAssumptions")
                spin(lambda: statistics.busy or statistics.result.get("primary"), 60000)
                wait(statistics)
                assert statistics.result["primary"]
                scenarios.append(
                    dict(
                        id="W25-04",
                        result="passed",
                        scope="Welch t / explicit assumptions / result",
                    )
                )
                snap("compare")
                nav(5)
                choose("modelQuickTarget", 1)
                if item("modelQuickFeature_g").property("checked"):
                    click("modelQuickFeature_g")
                click("modelQuickPlan")
                wait(preparation)
                assert not preparation.result["blockers"]
                click("validationProtocol")
                write("validationNote_x", "Tahmin aninda mevcut olcum")
                click("validationRun")
                wait(validation, 240000)
                assert validation.result["status"] == "completed"
                new = root / "new.csv"
                new.write_text("g,y,x\nilk,6.5,1\nikinci,8.5,2\n")
                nav(1)
                choose_file(new)
                before = len(projects.draft["datasets"])
                item("dataSourceCard").setProperty("expanded", True)
                app.processEvents()
                click("dataPrimaryAction")  # Yeniden içe aktar
                wait(imports)
                spin(lambda: len(projects.draft["datasets"]) == before + 1)
                nav(5)
                click("modelBlockChip_10")
                click("lifecyclePanel")
                click("lifecycleOpenSaved")
                wait(lifecycle)
                # Yeni içe aktarılan veri listenin sonundadır (önceki sürümler önde durur).
                choose(
                    "lifecycleDataset", item("lifecycleDataset").property("count") - 1
                )
                click("lifecyclePreview")
                wait(lifecycle)
                report = lifecycle.previewReport
                assert report.get("schema") and not report.get("blockers"), report
                write("lifecycleOutputPath", str(root / "prediction.parquet"))
                click("lifecyclePredict")
                wait(lifecycle)
                assert lifecycle.outputReport["details"]["fit_calls"] == 0
                assert hashlib.sha256(source.read_bytes()).hexdigest() == source_hash
                scenarios.append(
                    dict(
                        id="W25-05",
                        result="passed",
                        scope="plan / baseline development / frozen model / new CSV / prediction",
                        fit_calls=0,
                        target_success_metric=None,
                        fixture_setup="native file dialog path",
                    )
                )
                snap("prediction")
            # Actual Qt interfaces, distinct from AT-SPI/Orca validation.
            names = []
            for index in range(8):
                nav(index)
                for child in window.findChildren(QQuickItem):
                    if not child.isVisible() or not child.isEnabled():
                        continue
                    interface = QAccessible.queryAccessibleInterface(child)
                    if interface and interface.role() in (
                        QAccessible.Button,
                        QAccessible.ComboBox,
                        QAccessible.CheckBox,
                        QAccessible.EditableText,
                        QAccessible.SpinBox,
                    ):
                        name = interface.text(QAccessible.Name)
                        if child.property("focusPolicy") == Qt.NoFocus:
                            continue
                        assert name.strip(), (
                            index,
                            child.objectName(),
                            str(interface.role()),
                            child.metaObject().className(),
                            child.parentItem().objectName()
                            if child.parentItem()
                            else "no parent",
                        )
                        names.append(
                            dict(
                                section=index,
                                object=child.objectName(),
                                name=name,
                                role=str(interface.role()),
                            )
                        )
            # Küçük pencerede her iki temada da anahtar denetimler pencereden taşmaz.
            for theme in ("dark", "light"):
                preferences.setTheme(theme)
                window.setWidth(720)
                window.setHeight(560)
                nav(1)
                for name in ("journeyLearn", "stepNext", "displayButton"):
                    focus(name)
                    p = item(name).mapToScene(QPointF(0, 0))
                    assert (
                        0 <= p.x() and p.x() + item(name).width() <= window.width() + 1
                    ), (theme, name, "horizontal overflow")
                nav(0)
                focus("projectHubNew")
                snap(theme + "-small")
            result = dict(
                date=datetime.now(UTC).isoformat(),
                environment=dict(
                    os=platform.platform(),
                    python=platform.python_version(),
                    qt=qVersion(),
                    backend=os.environ.get("QT_QPA_PLATFORM", "native"),
                    scale_factor=os.environ.get("QT_SCALE_FACTOR", "1"),
                ),
                script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                actions=actions,
                scenarios=scenarios,
                qt_accessible_names=names,
                screenshots=screenshots,
                assistive_technology_test=False,
                real_user_test=False,
                physical_display_test=False,
            )
            output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
            print(
                "WALKTHROUGH PASS",
                len(scenarios),
                "scenarios",
                len(actions),
                "keyboard actions",
            )
        finally:
            app._veri_ufku_resources[-1]()
            window.deleteLater()
            app.processEvents()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--output", type=Path, default=Path("docs/evidence/phase25/walkthrough.json")
    )
    parser.add_argument("--package-root", type=Path)
    parser.add_argument("--layout-only", action="store_true")
    args = parser.parse_args()
    args.output = args.output.resolve()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    try:
        run(args.output, args.package_root, not args.layout_only)
    except Exception:
        # Hata sonrası kapanışta bekleyen işçi süreçleri CI adımını saatlerce asılı bırakmasın.
        import multiprocessing
        import traceback

        traceback.print_exc()
        for child in multiprocessing.active_children():
            child.kill()
        os._exit(1)
