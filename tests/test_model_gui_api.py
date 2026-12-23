from dataclasses import dataclass
from typing import Annotated

import pytest
from pydantic import BaseModel, Field, ValidationError
from PySide6.QtCore import Signal
from PySide6.QtWidgets import QCheckBox, QLineEdit, QDoubleSpinBox

from qdantic import CustomEditor
from qdantic.int_spin_box import IntSpinBox
from qdantic.editors import EditorWidget


@pytest.mark.parametrize(
    "incoming",
    [None, "payload", "model"],
)
def test_model_gui_accepts_none_dict_and_model(
    qtbot,
    model_gui_cls,
    sandbox_spec,
    incoming,
):
    if incoming == "payload":
        value = sandbox_spec.default_payload
    elif incoming == "model":
        value = sandbox_spec.default_model
    else:
        value = None

    gui = model_gui_cls(
        model=sandbox_spec.model_cls,
        value=value,
        custom_editors=sandbox_spec.custom_editors,
    )
    qtbot.addWidget(gui)

    result = gui.value()

    assert isinstance(result, sandbox_spec.model_cls)
    assert result.model_dump() == sandbox_spec.default_model.model_dump()


@pytest.mark.parametrize(
    ("incoming", "expected_attr"),
    [
        ("model", "updated_model"),
        ("payload", "updated_payload"),
        ("none", "default_model"),
    ],
)
def test_model_gui_set_value_updates_state_and_emits_signal(
    qtbot,
    model_gui_cls,
    sandbox_spec,
    incoming,
    expected_attr,
):
    initial_value = sandbox_spec.default_model
    if incoming == "none":
        initial_value = sandbox_spec.updated_model

    gui = model_gui_cls(
        model=sandbox_spec.model_cls,
        value=initial_value,
        custom_editors=sandbox_spec.custom_editors,
    )
    qtbot.addWidget(gui)

    emissions: list[dict[str, object]] = []
    gui.value_changed.connect(lambda: emissions.append(gui.value().model_dump()))

    if incoming == "model":
        payload = sandbox_spec.updated_model
    elif incoming == "payload":
        payload = sandbox_spec.updated_payload
    else:
        payload = None

    gui.set_value(payload)

    result = gui.value()
    expected = getattr(sandbox_spec, expected_attr)

    expected_dump = (
        expected.model_dump()
        if isinstance(expected, BaseModel)
        else expected
    )
    assert result.model_dump() == expected_dump
    assert emissions
    assert emissions[-1] == expected_dump


def test_optional_field_uses_inline_label_checkbox_and_can_be_none(
    qtbot,
    model_gui_cls,
    sandbox_spec,
):
    gui = model_gui_cls(
        model=sandbox_spec.model_cls,
        value=sandbox_spec.updated_model,
        custom_editors=sandbox_spec.custom_editors,
    )
    qtbot.addWidget(gui)

    optional_toggle = next(
        (
            widget
            for widget in gui.findChildren(QCheckBox)
            if widget.text().lower().replace(" ", "_") == "optional_scalar"
        ),
        None,
    )

    assert optional_toggle is not None
    assert optional_toggle.isChecked()

    optional_toggle.setChecked(False)

    assert gui.value().optional_scalar is None


def test_model_gui_debounces_value_changed_emissions(
    qtbot,
    model_gui_cls,
    sandbox_spec,
):
    gui = model_gui_cls(
        model=sandbox_spec.model_cls,
        debounce_ms=250,
        custom_editors=sandbox_spec.custom_editors,
    )
    qtbot.addWidget(gui)

    text_input = next(
        (
            widget
            for widget in gui.findChildren(QLineEdit)
            if widget.text() == sandbox_spec.default_model.text_scalar
        ),
        None,
    )
    emissions: list[dict[str, object]] = []
    gui.value_changed.connect(lambda: emissions.append(gui.json_state()))

    assert text_input is not None

    text_input.setText("first")
    text_input.setText("second")
    qtbot.wait(25)

    assert emissions == []

    qtbot.waitUntil(
        lambda: bool(emissions) and emissions[-1]["text_scalar"] == "second",
        timeout=1000,
    )
    assert len(emissions) == 1


def test_model_gui_emits_validation_error_for_invalid_live_edit(
    qtbot,
    model_gui_cls,
):
    class ValidationModel(BaseModel):
        short_text: str = Field(default="ok", min_length=2, max_length=4)

    gui = model_gui_cls(model=ValidationModel, value=ValidationModel())
    qtbot.addWidget(gui)

    text_input = next(
        (
            widget
            for widget in gui.findChildren(QLineEdit)
            if widget.text() == "ok"
        ),
        None,
    )
    value_changes: list[dict[str, object]] = []
    validation_errors: list[ValidationError] = []
    gui.value_changed.connect(lambda: value_changes.append(gui.json_state()))
    gui.validation_error.connect(validation_errors.append)

    assert text_input is not None

    text_input.setText("x")
    qtbot.waitUntil(lambda: bool(validation_errors), timeout=1000)

    assert value_changes == []
    assert len(validation_errors) == 1
    assert validation_errors[0].errors()[0]["loc"] == ("short_text",)

    text_input.setText("okay")
    qtbot.waitUntil(lambda: len(value_changes) == 1, timeout=1000)

    assert len(validation_errors) == 1
    assert value_changes[-1]["short_text"] == "okay"


def test_model_gui_can_hold_and_release_value_updates(
    qtbot,
    model_gui_cls,
    sandbox_spec,
):
    gui = model_gui_cls(
        model=sandbox_spec.model_cls,
        custom_editors=sandbox_spec.custom_editors,
    )
    qtbot.addWidget(gui)

    text_input = next(
        (
            widget
            for widget in gui.findChildren(QLineEdit)
            if widget.text() == sandbox_spec.default_model.text_scalar
        ),
        None,
    )
    emissions: list[dict[str, object]] = []
    gui.value_changed.connect(lambda: emissions.append(gui.json_state()))

    assert text_input is not None

    gui.hold_value_updates()
    text_input.setText("held-once")
    text_input.setText("held-twice")
    qtbot.wait(20)

    assert emissions == []
    assert gui.json_state()["text_scalar"] == "held-twice"

    gui.resume_value_updates()
    qtbot.waitUntil(
        lambda: bool(emissions) and emissions[-1]["text_scalar"] == "held-twice",
        timeout=1000,
    )
    assert len(emissions) == 1


def test_flush_reports_a_pending_change_immediately(qtbot, model_gui_cls):
    class NoteModel(BaseModel):
        text: str = "old"

    gui = model_gui_cls(NoteModel, debounce_ms=60_000)
    qtbot.addWidget(gui)
    emissions: list[str] = []
    gui.value_changed.connect(lambda: emissions.append(gui.value().text))

    gui.findChild(QLineEdit).setText("new")
    assert emissions == []

    gui.flush_value_updates()
    assert emissions == ["new"]


def test_model_gui_honors_numeric_and_string_schema_constraints(
    qtbot,
    model_gui_cls,
):
    class ConstraintModel(BaseModel):
        inclusive_int: int = Field(default=3, ge=2, le=4)
        exclusive_int: int = Field(default=7, gt=5, lt=9)
        exclusive_float: float = Field(default=2.0, gt=1.5, lt=2.5)
        short_text: str = Field(default="ok", min_length=2, max_length=4)

    gui = model_gui_cls(model=ConstraintModel, value=ConstraintModel())
    qtbot.addWidget(gui)

    spinboxes = gui.findChildren(IntSpinBox)
    inclusive_int = next(
        (widget for widget in spinboxes if widget.minimum() == 2 and widget.maximum() == 4),
        None,
    )
    exclusive_int = next(
        (widget for widget in spinboxes if widget.minimum() == 6 and widget.maximum() == 8),
        None,
    )
    float_widget = next(
        (
            widget
            for widget in gui.findChildren(QDoubleSpinBox)
            if widget.minimum() >= 1.5 and widget.maximum() <= 2.5
        ),
        None,
    )
    text_widget = next(
        (
            widget
            for widget in gui.findChildren(QLineEdit)
            if widget.text() == "ok"
        ),
        None,
    )

    assert inclusive_int is not None
    assert exclusive_int is not None
    assert float_widget is not None
    assert text_widget is not None
    assert text_widget.maxLength() == 4


def test_builtin_scalar_editor_ignores_unregistered_typed_metadata(
    qtbot,
    model_gui_cls,
):
    @dataclass(frozen=True)
    class ScalarMarker:
        name: str

    class ScalarMetadataModel(BaseModel):
        value: Annotated[
            float,
            ScalarMarker("plain-scalar"),
            Field(gt=1.5, lt=2.5),
        ] = 2.0

    gui = model_gui_cls(model=ScalarMetadataModel, value=ScalarMetadataModel())
    qtbot.addWidget(gui)

    widget = next(
        (
            candidate
            for candidate in gui.findChildren(QDoubleSpinBox)
            if candidate.minimum() >= 1.5 and candidate.maximum() <= 2.5
        ),
        None,
    )

    assert widget is not None
    assert gui.value().value == pytest.approx(2.0)


def test_custom_editor_can_read_typed_metadata_directly_from_field_view(
    qtbot,
    model_gui_cls,
):
    @dataclass(frozen=True)
    class CustomScalarSpec:
        token: str

    seen: dict[str, object] = {}

    class CustomScalarEditor(EditorWidget):
        value_changed = Signal()

        def __init__(self, spec, parent=None):
            super().__init__(parent)
            metadata = spec.metadata_of(CustomScalarSpec)
            if not isinstance(metadata, CustomScalarSpec):
                raise AssertionError("Custom editor did not receive typed metadata.")
            seen["token"] = metadata.token
            seen["annotation"] = spec.annotation
            seen["initial_value"] = spec.initial_value
            self._spec = spec
            self._value = spec.initial_value

        def value(self) -> object:
            return self._value

        def set_value(self, value: object) -> None:
            self._value = self._spec.present_value if value is None else value

    class CustomScalarModel(BaseModel):
        value: Annotated[
            float,
            CustomScalarSpec("custom-token"),
            CustomEditor("scalar"),
            Field(gt=0.0, lt=10.0),
        ] = 3.5

    gui = model_gui_cls(
        model=CustomScalarModel,
        value=CustomScalarModel(),
        custom_editors={"scalar": CustomScalarEditor},
    )
    qtbot.addWidget(gui)

    assert seen["token"] == "custom-token"
    assert seen["annotation"] is float
    assert seen["initial_value"] == pytest.approx(3.5)
    assert gui.value().value == pytest.approx(3.5)


def test_custom_editor_metadata_uses_registered_key(
    qtbot,
    model_gui_cls,
):
    seen: dict[str, object] = {}

    class KeyedEditor(EditorWidget):
        value_changed = Signal()

        def __init__(self, spec, parent=None):
            super().__init__(parent)
            seen["name"] = spec.name
            seen["initial_value"] = spec.initial_value
            self._value = spec.initial_value

        def value(self) -> object:
            return self._value

        def set_value(self, value: object) -> None:
            self._value = value

    class KeyedEditorModel(BaseModel):
        value: Annotated[
            float,
            CustomEditor("keyed.float"),
        ] = 4.5

    gui = model_gui_cls(
        model=KeyedEditorModel,
        value=KeyedEditorModel(),
        custom_editors={"keyed.float": KeyedEditor},
    )
    qtbot.addWidget(gui)

    assert seen["name"] == "value"
    assert seen["initial_value"] == pytest.approx(4.5)
    assert gui.value().value == pytest.approx(4.5)
