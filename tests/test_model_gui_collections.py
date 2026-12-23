from typing import Annotated, Any, Literal

import pytest
from pydantic import BaseModel, Field, ValidationError
from PySide6.QtWidgets import (
    QGroupBox,
    QLabel,
    QListWidget,
    QLineEdit,
    QPlainTextEdit,
)

from qdantic.int_spin_box import IntSpinBox
from span import Span


def _find_list_widget(widget: object, *, count: int) -> QListWidget | None:
    for candidate in widget.findChildren(QListWidget):
        if candidate.count() == count:
            return candidate
    return None


def test_model_gui_round_trips_nested_models_and_homogeneous_lists(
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

    result = gui.value()

    assert result.nested.model_dump() == sandbox_spec.default_model.nested.model_dump()
    assert [item.model_dump() for item in result.homogeneous_list] == [
        item.model_dump() for item in sandbox_spec.default_model.homogeneous_list
    ]

    gui.set_value(sandbox_spec.updated_model)

    result = gui.value()

    assert result.nested.model_dump() == sandbox_spec.updated_model.nested.model_dump()
    assert [item.model_dump() for item in result.homogeneous_list] == [
        item.model_dump() for item in sandbox_spec.updated_model.homogeneous_list
    ]


def test_nested_models_render_inside_group_boxes(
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

    nested_group = next(
        (
            widget
            for widget in gui.findChildren(QGroupBox)
            if "nested" in widget.title().lower()
        ),
        None,
    )

    assert nested_group is not None


def test_model_gui_renders_fixed_tuples_and_preserves_item_order(
    qtbot,
    model_gui_cls,
):
    class TupleModel(BaseModel):
        pair: tuple[
            Annotated[int, Field(ge=1, le=5)],
            Annotated[str, Field(min_length=2, max_length=4)],
        ] = (2, "ok")

    gui = model_gui_cls(model=TupleModel, value=TupleModel())
    qtbot.addWidget(gui)

    label_texts = {label.text() for label in gui.findChildren(QLabel)}

    assert "Item 1" not in label_texts
    assert "Item 2" not in label_texts
    assert gui.json_state()["pair"] == [2, "ok"]

    spinbox = next(
        (
            widget
            for widget in gui.findChildren(IntSpinBox)
            if widget.minimum() == 1 and widget.maximum() == 5
        ),
        None,
    )
    line_edit = next(
        (
            widget
            for widget in gui.findChildren(QLineEdit)
            if widget.text() == "ok"
        ),
        None,
    )

    assert spinbox is not None
    assert line_edit is not None

    spinbox.setValue(4)
    line_edit.setText("fine")

    assert gui.value().pair == (4, "fine")

    line_edit.setText("x")

    with pytest.raises(ValidationError):
        gui.value()


def test_model_gui_uses_json_fallback_for_arbitrary_dict_and_list_payloads(
    qtbot,
    model_gui_cls,
):
    class JsonFallbackModel(BaseModel):
        arbitrary_map: dict[str, Any] = Field(
            default_factory=lambda: {"name": "sample", "values": [1, 2]}
        )
        arbitrary_list: list[Any] = Field(
            default_factory=lambda: [{"kind": "alpha"}, [1, 2], "text"]
        )

    default_model = JsonFallbackModel()
    gui = model_gui_cls(model=JsonFallbackModel, value=default_model)
    qtbot.addWidget(gui)

    editors = gui.findChildren(QPlainTextEdit)
    assert len(editors) == 2
    assert gui.json_state() == default_model.model_dump(mode="json")

    editors[0].setPlainText('{"name": "updated", "values": [3, 4]}')
    editors[1].setPlainText('[{"kind": "beta"}, [3, 4], "changed"]')

    result = gui.value()
    assert result.arbitrary_map == {"name": "updated", "values": [3, 4]}
    assert result.arbitrary_list == [{"kind": "beta"}, [3, 4], "changed"]


def test_model_gui_gives_homogeneous_list_items_stable_labels(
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

    list_widget = _find_list_widget(gui, count=len(sandbox_spec.default_model.homogeneous_list))
    assert list_widget is not None
    assert list_widget.item(0).text() == "ListItemModel"
    assert not list_widget.item(0).text().startswith("0")


def test_model_gui_labels_model_items_by_class_name(
    qtbot,
    model_gui_cls,
):
    class GeneralizedItem(BaseModel):
        metadata: dict[str, str] = Field(
            default_factory=lambda: {"ignored": "container"}
        )
        sample_code: str = Field(default="beam-a", title="Sample Code")
        gain: float = 1.0

    class GeneralizedCollection(BaseModel):
        items: list[GeneralizedItem] = Field(
            default_factory=lambda: [GeneralizedItem()]
        )

    gui = model_gui_cls(
        model=GeneralizedCollection,
        value=GeneralizedCollection(),
    )
    qtbot.addWidget(gui)

    list_widget = _find_list_widget(gui, count=1)
    assert list_widget is not None
    assert list_widget.item(0).text() == "GeneralizedItem"


def test_model_gui_labels_literal_model_items_by_class_name(
    qtbot,
    model_gui_cls,
):
    class LaserConfig(BaseModel):
        component_type: Literal["laser"] = "laser"
        wavelength: float = Field(default=632.8e-9, title="Wavelength")

    class LaserCollection(BaseModel):
        items: list[LaserConfig] = Field(default_factory=lambda: [LaserConfig()])

    gui = model_gui_cls(model=LaserCollection, value=LaserCollection())
    qtbot.addWidget(gui)

    list_widget = _find_list_widget(gui, count=1)
    assert list_widget is not None
    assert list_widget.item(0).text() == "LaserConfig"


def test_model_gui_labels_union_items_from_schema_discriminator(
    qtbot,
    model_gui_cls,
):
    class BeamVariant(BaseModel):
        category: Literal["beam"] = "beam"
        display_code: str = Field(default="blue", title="Display Code")

    class PlateVariant(BaseModel):
        category: Literal["plate"] = "plate"
        serial: str = Field(default="p9", title="Serial")

    class UnionCollection(BaseModel):
        items: list[
            Annotated[
                BeamVariant | PlateVariant,
                Field(discriminator="category"),
            ]
        ] = Field(default_factory=lambda: [BeamVariant(), PlateVariant()])

    gui = model_gui_cls(model=UnionCollection, value=UnionCollection())
    qtbot.addWidget(gui)

    list_widget = _find_list_widget(gui, count=2)
    assert list_widget is not None
    assert list_widget.item(0).text() == "BeamVariant"
    assert list_widget.item(1).text() == "PlateVariant"


def test_model_gui_round_trips_custom_type_through_its_editor(
    qtbot,
    model_gui_cls,
    sandbox_spec,
):
    gui = model_gui_cls(
        model=sandbox_spec.model_cls,
        value=sandbox_spec.updated_model.model_copy(update={"span": Span(2.0, 2.25)}),
        custom_editors=sandbox_spec.custom_editors,
    )
    qtbot.addWidget(gui)

    assert gui.json_state()["span"] == {"low": 2.0, "high": 2.25}
    assert gui.value().span == Span(2.0, 2.25)
