import pytest

pytest.importorskip("PySide6")

from PySide6.QtWidgets import QCheckBox, QLineEdit, QPlainTextEdit, QWidget

def test_create_demo_widget_returns_a_widget(qtbot, demo_widget_factory):
    widget = demo_widget_factory()
    qtbot.addWidget(widget)

    json_view = widget.findChild(QPlainTextEdit)

    assert widget is not None
    assert isinstance(widget, QWidget)
    assert json_view is not None
    qtbot.waitUntil(lambda: '"name": "demo"' in json_view.toPlainText(), timeout=2000)


def test_demo_json_updates_for_text_and_boolean_edits(qtbot, demo_widget_factory):
    widget = demo_widget_factory()
    qtbot.addWidget(widget)

    json_view = widget.findChild(QPlainTextEdit)
    name_input = next(
        (field for field in widget.findChildren(QLineEdit) if field.text() == "demo"),
        None,
    )
    enabled_toggle = next(
        (
            field
            for field in widget.findChildren(QCheckBox)
            if field.text() == "" and field.isChecked()
        ),
        None,
    )

    assert json_view is not None
    assert name_input is not None
    assert enabled_toggle is not None

    name_input.setText("updated-demo")
    qtbot.waitUntil(
        lambda: '"name": "updated-demo"' in json_view.toPlainText(),
        timeout=2000,
    )

    enabled_toggle.setChecked(False)
    qtbot.waitUntil(lambda: '"enabled": false' in json_view.toPlainText(), timeout=2000)
