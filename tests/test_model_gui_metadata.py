from typing import Annotated

import pytest
from pydantic import BaseModel, Field

pytest.importorskip("PySide6")

from PySide6.QtWidgets import QDoubleSpinBox, QFormLayout, QLabel, QLineEdit, QPlainTextEdit, QWidget

from qdantic import TextUi, WidgetUi


def _scaled_value(widget: QDoubleSpinBox) -> float:
    scaled = getattr(widget, "scaledValue", None)
    if callable(scaled):
        return float(scaled())
    return float(widget.value())


def _form_label_texts(form: QFormLayout) -> list[str]:
    labels: list[str] = []
    for row in range(form.rowCount()):
        item = form.itemAt(row, QFormLayout.ItemRole.LabelRole)
        if item is None:
            continue
        widget = item.widget()
        text = getattr(widget, "text", None)
        if callable(text):
            labels.append(text())
    return labels


def _shown_tooltip(widget: QWidget) -> str:
    """Qt shows the tooltip of the nearest ancestor that has one."""
    while widget is not None and not widget.toolTip():
        widget = widget.parentWidget()
    return "" if widget is None else widget.toolTip()


def _find_line_edit(widget, *, text: str | None = None, placeholder: str | None = None):
    for candidate in widget.findChildren(QLineEdit):
        if text is not None and candidate.text() != text:
            continue
        if placeholder is not None and candidate.placeholderText() != placeholder:
            continue
        return candidate
    return None


def test_model_gui_uses_numeric_ui_metadata_for_units_and_scales(
    qtbot,
    model_gui_cls,
    sandbox_spec,
):
    gui = model_gui_cls(
        model=sandbox_spec.model_cls,
        value=sandbox_spec.default_model,
        custom_editors=sandbox_spec.custom_editors,
    )
    qtbot.addWidget(gui)

    widgets = gui.findChildren(QDoubleSpinBox)
    assert widgets

    meter_widget = next(
        (
            widget
            for widget in widgets
            if abs(_scaled_value(widget) - 1.5) < 1e-9
            and widget.suffix().strip().lower().endswith("m")
        ),
        None,
    )
    second_widget = next(
        (
            widget
            for widget in widgets
            if abs(_scaled_value(widget) - 2.5) < 1e-9
            and widget.suffix().strip().lower().endswith("s")
        ),
        None,
    )

    assert meter_widget is not None
    assert second_widget is not None
    assert _scaled_value(meter_widget) == pytest.approx(1.5)
    assert _scaled_value(second_widget) == pytest.approx(2.5)


def test_model_gui_consumes_field_title_description_and_ui_metadata(
    qtbot,
    model_gui_cls,
):
    class MetadataGuiModel(BaseModel):
        hidden_value: Annotated[str, WidgetUi(visible=False)] = Field(
            default="secret",
            title="Hidden",
            description="Hidden description",
        )
        later: str = Field(default="later", title="Later")
        name: Annotated[
            str,
            TextUi(placeholder="Enter preferred name"),
        ] = Field(default="", title="Preferred name", description="Name description")
        status: Annotated[str, WidgetUi(read_only=True)] = Field(
            default="locked",
            title="Status",
            description="Status description",
        )
        summary: Annotated[str, WidgetUi(display_only=True)] = Field(
            default="display",
            title="Summary",
            description="Summary description",
        )
        notes: Annotated[
            str,
            TextUi(multiline=True, placeholder="Describe the sample"),
        ] = Field(default="", title="Notes", description="Notes description")

    gui = model_gui_cls(model=MetadataGuiModel, value=MetadataGuiModel())
    qtbot.addWidget(gui)

    form = gui._editor._form
    assert _form_label_texts(form) == [
        "Later",
        "Preferred name",
        "Status",
        "Summary",
        "Notes",
    ]

    later_label = form.itemAt(0, QFormLayout.ItemRole.LabelRole).widget()
    name_label = form.itemAt(1, QFormLayout.ItemRole.LabelRole).widget()
    assert isinstance(name_label, QLabel)
    assert isinstance(later_label, QLabel)
    assert _shown_tooltip(later_label) == ""
    assert _shown_tooltip(name_label) == "Name description"

    name_input = _find_line_edit(gui, placeholder="Enter preferred name")
    status_input = _find_line_edit(gui, text="locked")
    summary_input = _find_line_edit(gui, text="display")
    notes_input = next(
        (
            widget
            for widget in gui.findChildren(QPlainTextEdit)
            if widget.placeholderText() == "Describe the sample"
        ),
        None,
    )

    assert name_input is not None
    assert _shown_tooltip(name_input) == "Name description"
    assert not name_input.isReadOnly()
    assert status_input is not None
    assert _shown_tooltip(status_input) == "Status description"
    assert status_input.isReadOnly()
    assert summary_input is not None
    assert _shown_tooltip(summary_input) == "Summary description"
    assert not summary_input.isEnabled()
    assert notes_input is not None
    assert _shown_tooltip(notes_input) == "Notes description"
    assert gui.value().hidden_value == "secret"
    assert "Hidden" not in _form_label_texts(form)


def test_model_gui_uses_field_description_for_labels_and_widgets(
    qtbot,
    model_gui_cls,
):
    class HelpModel(BaseModel):
        explicit: str = Field(
            default="value",
            title="Explicit",
            description="Explicit description",
        )
        fallback: str = Field(
            default="other",
            title="Fallback",
            description="Fallback description",
        )

    gui = model_gui_cls(model=HelpModel, value=HelpModel())
    qtbot.addWidget(gui)

    form = gui._editor._form
    explicit_label = form.itemAt(0, QFormLayout.ItemRole.LabelRole).widget()
    fallback_label = form.itemAt(1, QFormLayout.ItemRole.LabelRole).widget()
    explicit_input = _find_line_edit(gui, text="value")
    fallback_input = _find_line_edit(gui, text="other")

    assert isinstance(explicit_label, QLabel)
    assert isinstance(fallback_label, QLabel)
    assert explicit_input is not None
    assert fallback_input is not None
    assert _shown_tooltip(explicit_label) == "Explicit description"
    assert _shown_tooltip(explicit_input) == "Explicit description"
    assert _shown_tooltip(fallback_label) == "Fallback description"
    assert _shown_tooltip(fallback_input) == "Fallback description"
