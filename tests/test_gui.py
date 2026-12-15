import os
import subprocess
import sys
import time

from PySide6.QtCore import QObject, QTimer
from PySide6.QtTest import QTest

from veri_ufku.app import create_application


def spin(app, predicate, timeout=8000):
    deadline = time.monotonic() + timeout / 1000
    while time.monotonic() < deadline:
        app.processEvents()
        if predicate():
            return
        QTest.qWait(10)
    raise AssertionError("GUI condition timed out")


def test_real_qml_buttons_responsiveness_error_cancel_and_stale(tmp_path, monkeypatch):
    for variable, folder in [
        ("XDG_CONFIG_HOME", "config"),
        ("XDG_STATE_HOME", "state"),
        ("XDG_CACHE_HOME", "cache"),
    ]:
        monkeypatch.setenv(variable, str(tmp_path / folder))
    app, window, bridge = create_application()
    manager = bridge.session.manager
    # Assert responsiveness/cancel while a real CPU job is still running;
    # startup/rendering can outlast the short default demonstration.
    from veri_ufku.domain.contracts import DemoParameters, JobSpec

    def start_fixture(capability_id):
        parameters = (
            DemoParameters(units=80, pause_seconds=0.1)
            if capability_id == "demo.cpu"
            else DemoParameters()
        )
        return manager.submit(
            JobSpec(
                capability_id, bridge.session.binding, parameters, bridge.session.budget
            )
        )

    monkeypatch.setattr(bridge.session, "start", start_fixture)
    try:
        # Complete the initial window/layout frame before measuring concurrent
        # worker responsiveness; startup rendering is a separate acceptance gate.
        spin(app, lambda: not window.grabWindow().isNull())
        cpu = window.findChild(QObject, "cpuButton")
        assert cpu.property("text") == "CPU denemesini başlat"
        ticks = []
        timer = QTimer()
        timer.setInterval(10)
        timer.timeout.connect(lambda: ticks.append(time.monotonic()))
        timer.start()
        cpu.clicked.emit()
        spin(app, lambda: bridge.active)
        spin(app, lambda: len(ticks) >= 20)
        assert manager.snapshot(bridge.job_id).state.value == "running"
        assert window.findChild(QObject, "taskNotice").property("kind") == "loading"
        cancel = window.findChild(QObject, "cancelButton")
        cancel.clicked.emit()
        spin(app, lambda: not bridge.active)
        assert bridge.stateText == "İptal edildi"
        assert manager.snapshot(bridge.job_id).result is None
        assert window.findChild(QObject, "taskNotice").property("kind") == "canceled"
        window.findChild(QObject, "failureButton").clicked.emit()
        spin(app, lambda: not bridge.active)
        assert "Hata kaydı:" in bridge.errorText
        assert window.findChild(QObject, "taskNotice").property("kind") == "error"
        assert "Sensitive sample value" not in bridge.errorText
        assert (
            "RuntimeError" in (tmp_path / "state/veri_ufku/application.log").read_text()
        )
        # Real I/O widget path plus a config change while executing.
        window.findChild(QObject, "ioButton").clicked.emit()
        spin(app, lambda: bridge.active)
        window.findChild(QObject, "contextButton").clicked.emit()
        spin(app, lambda: not bridge.active)
        assert "eski bir yapılandırmaya" in bridge.resultText
        assert "Deneme sonucu:" not in bridge.resultText
        timer.stop()
        # Close with a process running: QML rejects the first close until cleanup.
        cpu.clicked.emit()
        spin(app, lambda: bridge.active)
        window.close()
        spin(app, lambda: manager.closed and not window.isVisible())
    finally:
        manager.shutdown()
        app._veri_ufku_resources[-1]()
        window.deleteLater()
        app.processEvents()


def test_readme_entry_point_smoke(tmp_path):
    env = dict(
        os.environ,
        XDG_CONFIG_HOME=str(tmp_path / "config"),
        XDG_STATE_HOME=str(tmp_path / "state"),
        XDG_CACHE_HOME=str(tmp_path / "cache"),
        QT_QPA_PLATFORM="offscreen",
    )
    result = subprocess.run(
        [sys.executable, "-m", "veri_ufku", "--smoke-test"],
        env=env,
        text=True,
        capture_output=True,
        timeout=15,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "GUI_SMOKE PASS" in result.stdout


def test_user_status_text_is_literal_qml_text(tmp_path, monkeypatch):
    from PySide6.QtQml import QQmlEngine, QQmlExpression
    from test_import_gui import setup, teardown

    app, window, _, _, _ = setup(tmp_path, monkeypatch)
    try:
        notice = window.findChild(QObject, "taskNotice")
        message = '<b>İşlem</b><img src="https://invalid.example/image.png">'
        assert notice.setProperty("detail", message)
        label = notice.findChild(QObject, "stateDetail")
        assert label.property("text") == message
        expression = QQmlExpression(
            QQmlEngine.contextForObject(label), label, "textFormat === Text.PlainText"
        )
        assert expression.evaluate()[0] is True
        assert not expression.hasError()
    finally:
        teardown(app, window)


def test_primary_button_text_is_readable_in_fixed_dark_theme(tmp_path, monkeypatch):
    from PySide6.QtQml import QQmlEngine, QQmlExpression
    from test_import_gui import setup, teardown

    app, window, _, _, _ = setup(tmp_path, monkeypatch)
    try:
        button = window.findChild(QObject, "cpuButton")
        button.setProperty("primary", True)
        label = button.property("contentItem")
        # Theme.accentText / actionText (koyu): birincil düğme etiketi okunaklı kontrast.
        expected = "#0d1422"
        app.processEvents()
        assert label.property("color").isValid()
        assert label.property("color").name() == expected
        expression = QQmlExpression(
            QQmlEngine.contextForObject(window),
            window,
            "palette.highlightedText.toString()",
        )
        assert expression.evaluate()[0] == expected
        # A disabled primary button keeps a readable label in the fixed dark palette.
        button.setProperty("enabled", False)
        app.processEvents()
        disabled = "#a89f8f"
        assert label.property("color").name() == disabled
        button.setProperty("enabled", True)
    finally:
        teardown(app, window)


def test_english_startup_uses_same_qml_with_local_configuration(tmp_path):
    config = tmp_path / "config/veri_ufku"
    config.mkdir(parents=True)
    (config / "settings.json").write_text('{"locale": "en"}')
    env = dict(
        os.environ,
        XDG_CONFIG_HOME=str(tmp_path / "config"),
        XDG_STATE_HOME=str(tmp_path / "state"),
        XDG_CACHE_HOME=str(tmp_path / "cache"),
    )
    source = (
        "from veri_ufku.app import create_application; "
        "from PySide6.QtCore import QObject; "
        "app, window, bridge = create_application(); "
        'print(window.findChild(QObject,"cpuButton").property("text")); '
        "bridge.session.manager.shutdown(); app._veri_ufku_resources[-1]()"
    )
    completed = subprocess.run(
        [sys.executable, "-c", source],
        env=env,
        text=True,
        capture_output=True,
        timeout=15,
    )
    assert completed.returncode == 0, completed.stderr
    assert completed.stdout.strip() == "Run CPU test"


def test_bad_configuration_is_visible_and_never_logged_verbatim(tmp_path):
    config = tmp_path / "config/veri_ufku"
    config.mkdir(parents=True)
    (config / "settings.json").write_text('{"credential": "private-fixture-value"}')
    env = dict(
        os.environ,
        XDG_CONFIG_HOME=str(tmp_path / "config"),
        XDG_STATE_HOME=str(tmp_path / "state"),
        XDG_CACHE_HOME=str(tmp_path / "cache"),
    )
    source = (
        "from veri_ufku.app import create_application; "
        "from PySide6.QtCore import QObject; "
        "app, window, bridge = create_application(); "
        "assert bridge is None; "
        # UX v2: merkez objectName=workspace; startup kilidi toolDock.enabled üzerindedir.
        'assert not window.findChild(QObject,"toolDock").property("enabled"); '
        'assert not window.findChild(QObject,"newProjectButton").property("enabled"); '
        'window.setProperty("selectedSection",3); app.processEvents(); '
        'assert not window.findChild(QObject,"chartCreate").property("enabled"); '
        'window.setProperty("selectedSection",6); app.processEvents(); '
        'assert not window.findChild(QObject,"exportData").property("enabled"); '
        'assert window.findChild(QObject,"startupWarning").property("visible"); '
        'assert not window.findChild(QObject,"openProjectShortcut").property("enabled"); '
        'assert not window.findChild(QObject,"saveProjectShortcut").property("enabled"); '
        'print(window.findChild(QObject,"errorLabel").property("text")); '
        'window.setProperty("selectedSection",7); '
        'assert window.findChild(QObject,"toolDock").property("enabled"); '
        "app._veri_ufku_resources[-1]()"
    )
    completed = subprocess.run(
        [sys.executable, "-c", source],
        env=env,
        text=True,
        capture_output=True,
        timeout=15,
    )
    assert completed.returncode == 0, completed.stderr
    assert "Yapılandırma geçersiz" in completed.stdout
    log = (tmp_path / "state/veri_ufku/application.log").read_text()
    assert "startup_failed" in log
    assert "private-fixture-value" not in log + completed.stdout + completed.stderr


def test_phase02_keyboard_preferences_and_view_preserve_session(tmp_path, monkeypatch):
    from PySide6.QtQuick import QQuickItem

    for name in ("CONFIG", "STATE", "CACHE"):
        monkeypatch.setenv(f"XDG_{name}_HOME", str(tmp_path / name.lower()))
    app, window, bridge = create_application()
    try:
        spin(app, lambda: not window.grabWindow().isNull())
        binding = bridge.session.binding
        bridge.start("demo.io")
        job_id = bridge.job_id
        assert window.findChild(QQuickItem, "themeButton") is None
        assert window.findChild(QQuickItem, "scalePicker") is None
        assert window.property("darkTheme")
        assert window.property("advanced")
        assert not window.findChild(QQuickItem, "technicalSettings").isVisible()
        assert bridge.session.binding == binding
        assert bridge.job_id == job_id
        spin(app, lambda: not bridge.active)
        result = bridge.resultText
        assert bridge.resultText == result
        # Başlangıç görünümünde araç paneli "Araçlar" ile açılır; sonuç orada kalır.
        window.setProperty("toolsOpen", True)
        app.processEvents()
        assert window.findChild(QQuickItem, "resultLabel").isVisible()
        assert window.findChild(QQuickItem, "openFileButton") is None
        assert window.findChild(QQuickItem, "sampleButton") is None
        # Preferences survive a new process and select the same QML presentation.
        source = (
            "from veri_ufku.app import create_application; "
            "app,w,b=create_application(); "
            "assert w.property('darkTheme'); assert w.property('advanced'); "
            "b.session.manager.shutdown();app._veri_ufku_resources[-1]()"
        )
        completed = subprocess.run(
            [sys.executable, "-c", source],
            env=os.environ.copy(),
            text=True,
            capture_output=True,
            timeout=15,
        )
        assert completed.returncode == 0, completed.stderr
    finally:
        bridge.session.manager.shutdown()
        app._veri_ufku_resources[-1]()
        window.deleteLater()
        app.processEvents()


def visual_item(item, name):
    if item.objectName() == name:
        return item
    for child in item.childItems():
        found = visual_item(child, name)
        if found:
            return found
    return None


def open_prepare_tool(app, window):
    """Temizle sayfasını "Kendin düzenle" kipine alır.

    Hızlı kipte Önizle düğmesi hızlı temizliği sürer; eski işlem formları (operationKind,
    cleaningMethod …) yalnız araç kipinde işler. Araç satırı bir Repeater temsilcisidir.
    """
    window.setProperty("selectedSection", 2)

    def chip():
        return window.findChild(QObject, "prepareCatalogChip_3") or visual_item(
            window.contentItem(), "prepareCatalogChip_3"
        )

    spin(app, lambda: chip() is not None, 20000)
    chip().clicked.emit()
    app.processEvents()


def select_model_block(app, window, index):
    """Model sayfasında verilen numaralı yolu (alt başlığı) seçer.

    Eski sürümde "Model amacı" kutusu hangi panelin görüneceğini belirliyordu; şimdi her
    yol Model sayfasının üstündeki bir karodur (`modelBlockChip_<n>`, Repeater temsilcisi).
    """
    window.setProperty("selectedSection", 5)
    name = f"modelBlockChip_{index}"

    def chip():
        return window.findChild(QObject, name) or visual_item(
            window.contentItem(), name
        )

    spin(app, lambda: chip() is not None, 20000)
    chip().clicked.emit()
    app.processEvents()


def test_phase02_resize_help_navigation_and_fixed_dark_theme(tmp_path, monkeypatch):
    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtQuick import QQuickItem

    for name in ("CONFIG", "STATE", "CACHE"):
        monkeypatch.setenv(f"XDG_{name}_HOME", str(tmp_path / name.lower()))
    app, window, bridge = create_application()
    from PySide6.QtGui import QColor, QPalette

    original_palette = app.palette()
    try:
        spin(app, lambda: not window.grabWindow().isNull())
        for width, height in [(720, 560), (1366, 900)]:
            window.setWidth(width)
            window.setHeight(height)
            # Projelerim sayfasında çalışma alanı yoktur; "Veri nereden geliyor?" sayfasında vardır.
            window.setProperty("selectedSection", 1)
            app.processEvents()
            QTest.qWait(60)
            workspace = window.findChild(QQuickItem, "workspace")
            assert workspace.width() >= 320
            assert workspace.height() >= 200
            window.setProperty("selectedSection", 7)
            app.processEvents()
            help_button = window.findChild(QQuickItem, "helpButton")
            assert not help_button.isVisible()
            window.setProperty("selectedSection", 1)
            app.processEvents()
            assert not help_button.isVisible()
            origin = window.findChild(QQuickItem, "moduleVeri") or visual_item(
                window.contentItem(), "moduleVeri"
            )
            origin.forceActiveFocus()
            QTest.keyClick(window, Qt.Key.Key_F1)
            spin(app, lambda: window.property("infoOpen"))
            QTest.keyClick(window, Qt.Key.Key_Escape)
            spin(app, lambda: not window.property("infoOpen"))
            assert origin.hasActiveFocus()
        # OS palette changes cannot activate a light application theme.
        assert app.styleHints().colorScheme() == Qt.ColorScheme.Unknown
        palette = QPalette(original_palette)
        palette.setColor(QPalette.ColorRole.Window, QColor("#111827"))
        app.setPalette(palette)
        spin(app, lambda: window.property("darkTheme"))
        palette.setColor(QPalette.ColorRole.Window, QColor("#ffffff"))
        app.setPalette(palette)
        spin(app, lambda: window.property("darkTheme"))
        # Yolculuk şeridi: adımlar arasında Tab/aşağı ok ile gezilir.
        first = visual_item(window.contentItem(), "moduleVeri")
        first.forceActiveFocus()
        QTest.keyClick(window, Qt.Key.Key_Tab)
        assert visual_item(window.contentItem(), "moduleIncele").hasActiveFocus()
        QTest.keyClick(window, Qt.Key.Key_Tab, Qt.KeyboardModifier.ShiftModifier)
        assert first.hasActiveFocus()
        QTest.keyClick(window, Qt.Key.Key_Down)
        QTest.keyClick(window, Qt.Key.Key_Space)
        spin(app, lambda: window.property("selectedSection") == 1)
        notice = window.findChild(QQuickItem, "availabilityNotice")
        assert not notice.isVisible()
        assert window.property("dataPane") == ""
        # Her adım sayfası soru biçiminde bir başlıkla açılır; veri yokken işi yapan
        # kartlar yerine "önce veri getir" kartı görünür.
        questions = {
            1: "Veri nereden geliyor?",
            2: "Neyi düzeltmeliyim?",
            3: "Desen var mı?",
            4: "Gördüğüm gerçek mi?",
        }
        for section, question in questions.items():
            window.setProperty("selectedSection", section)
            app.processEvents()
            assert not notice.isVisible()
            heading = visual_item(window.contentItem(), "journeyQuestion")
            assert heading.isVisible() and heading.property("text") == question
        assert window.findChild(QQuickItem, "dataContentPanel") is None
        for section in (2, 3, 4):
            window.setProperty("selectedSection", section)
            app.processEvents()
            waiting = visual_item(window.contentItem(), "journeyWaiting")
            assert waiting is not None and waiting.isVisible()
        QTest.keyClick(window, Qt.Key.Key_1, Qt.KeyboardModifier.ControlModifier)
        spin(app, lambda: window.property("selectedSection") == 0)
        # Klavyeyle gelinen kapalı kart, kaydırılan sayfada görünür kalır.
        QTest.keyClick(window, Qt.Key.Key_8, Qt.KeyboardModifier.ControlModifier)
        spin(app, lambda: window.property("selectedSection") == 7)
        window.setHeight(560)
        app.processEvents()
        card = visual_item(window.contentItem(), "learningLabCard")
        assert card is not None
        card.forceActiveFocus()
        spin(
            app,
            lambda: (
                0 <= card.mapToScene(QPointF(0, 0)).y()
                and card.mapToScene(QPointF(0, card.height())).y() <= window.height()
            ),
        )
    finally:
        app.setPalette(original_palette)
        bridge.session.manager.shutdown()
        app._veri_ufku_resources[-1]()
        window.deleteLater()
        app.processEvents()
