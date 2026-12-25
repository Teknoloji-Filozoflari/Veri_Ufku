"""Drive real QML controls by the text a person reads."""

from PySide6.QtCore import QObject
from test_unsupervised_gui import visual_find


def control(window, name):
    item = window.findChild(QObject, name) or visual_find(window.contentItem(), name)
    assert item is not None, name
    return item


def choose(app, window, name, text):
    """Select the combo row whose visible name is text."""
    combo = control(window, name)
    model = combo.property("model")
    rows = model.toVariant() if hasattr(model, "toVariant") else model
    index = next((i for i, row in enumerate(rows) if row["name"] == text), None)
    assert index is not None, (name, text, [row["name"] for row in rows])
    assert combo.setProperty("currentIndex", index)
    combo.activated.emit(index)
    app.processEvents()


def press(app, window, name):
    button = control(window, name)
    assert button.property("enabled"), name
    button.clicked.emit()
    app.processEvents()


def toggle(app, window, name, value=True):
    box = control(window, name)
    if box.property("checked") != value:
        box.setProperty("checked", value)
        box.toggled.emit()
        app.processEvents()


def write(app, window, name, value):
    """Type into a text field or set a number box, including the edit signal."""
    field = control(window, name)
    if isinstance(value, str):
        assert field.setProperty("text", value)
        field.textEdited.emit()
    else:
        assert field.setProperty("value", value)
    app.processEvents()


def add_column(app, window, field, button, text):
    choose(app, window, field, text)
    press(app, window, button)
