"""What users do to a form: typing, stepping, scrolling, selecting, toggling."""

from enum import Enum
from pathlib import Path
from typing import Annotated, Literal

import pytest
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
    computed_field,
    model_validator,
)
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QColor, QWheelEvent
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QGroupBox,
    QLabel,
    QLineEdit,
    QListWidget,
    QPlainTextEdit,
    QSpinBox,
    QStackedWidget,
    QToolButton,
)

from qdantic import CustomEditor, ItemLabel, ModelGui, NumericUi, WidgetUi
from qdantic.editors import EditorWidget
from qdantic.editors.base import ERROR_COLOR
from qdantic.int_spin_box import IntSpinBox
from qdantic.scaled_spin_box import ScaledSpinBox


class Node(BaseModel):
    name: str = "node"
    child: "Node | None" = None
    others: list["Node"] = []


class RequiredNode(BaseModel):
    name: str
    child: "RequiredNode | None" = None


class Leaf(BaseModel):
    kind: Literal["leaf"] = "leaf"
    number: float = 1.0


class Pair(BaseModel):
    kind: Literal["pair"] = "pair"
    left: "Expression" = Leaf()


Expression = Annotated[Leaf | Pair, Field(discriminator="kind")]
Pair.model_rebuild()


def _form(qtbot, model: type[BaseModel], value: BaseModel | None = None) -> ModelGui:
    form = ModelGui(model, value)
    qtbot.addWidget(form)
    return form


def _type(qtbot, box: IntSpinBox | ScaledSpinBox, text: str) -> None:
    box.selectAll()
    qtbot.keyClicks(box, text)
    qtbot.keyClick(box, Qt.Key.Key_Return)


def _float_form(qtbot, default: float, *metadata: object):
    class FloatModel(BaseModel):
        number: Annotated[float, "test", *metadata] = default

    form = _form(qtbot, FloatModel)
    return form, form.findChild(ScaledSpinBox)


@pytest.mark.parametrize("number", [1e-7, 1e-300, 1e15, -1e300, 1 / 3, float("inf")])
def test_floats_are_not_changed_by_the_form(qtbot, number):
    form, box = _float_form(qtbot, number)

    assert form.value().number == number

    qtbot.keyClick(box, Qt.Key.Key_Return)
    assert form.value().number == number


def test_rounded_display_keeps_the_exact_value(qtbot):
    form, box = _float_form(qtbot, 0.123456, NumericUi(decimals=2))

    qtbot.keyClick(box, Qt.Key.Key_Return)

    assert box.text() == "0.12"
    assert form.value().number == 0.123456


@pytest.mark.parametrize("text", ["1e-5", "0.00001", "-2.5E+3", ".5"])
def test_floats_can_be_typed_in_scientific_notation(qtbot, text):
    form, box = _float_form(qtbot, 0.0)
    _type(qtbot, box, text)
    assert form.value().number == float(text)


def test_scaled_float_can_be_typed_and_is_limited_to_its_range(qtbot):
    form, box = _float_form(
        qtbot, 20e-6, NumericUi(unit="m", scale="micro"), Field(ge=10e-6, le=100e-6)
    )

    _type(qtbot, box, "50")
    assert form.value().number == 50e-6
    assert box.text() == "50 um"

    _type(qtbot, box, "500")
    assert form.value().number == 100e-6

    _type(qtbot, box, "1")
    assert form.value().number == 10e-6


def test_float_steps_follow_the_value_and_reach_zero(qtbot):
    form, box = _float_form(qtbot, 3e-4)

    box.stepBy(1)
    assert form.value().number == 3.1e-4

    for _ in range(31):
        box.stepBy(-1)
    assert form.value().number == 0.0


@pytest.mark.parametrize("number", [5_000_000_000, -(2**63), 2**64 - 1])
def test_large_integers_round_trip_and_can_be_typed(qtbot, number):
    class SeedModel(BaseModel):
        seed: int = 0

    form = _form(qtbot, SeedModel, SeedModel(seed=number))
    assert form.value().seed == number

    _type(qtbot, form.findChild(IntSpinBox), str(number + 1))
    assert form.value().seed == number + 1


def test_integer_typing_steps_and_range(qtbot):
    class CountModel(BaseModel):
        count: Annotated[int, NumericUi(unit="px", step=5)] = Field(32, ge=10, le=512)

    form = _form(qtbot, CountModel)
    box = form.findChild(IntSpinBox)

    _type(qtbot, box, "64")
    assert form.value().count == 64
    assert box.text() == "64 px"

    qtbot.keyClick(box, Qt.Key.Key_Up)
    assert form.value().count == 69

    _type(qtbot, box, "9999")
    assert form.value().count == 512

    _type(qtbot, box, "-abc")
    assert form.value().count == 512


def test_recursive_model_can_be_opened_level_by_level(qtbot):
    form = _form(qtbot, Node)
    assert form.value() == Node()

    for _ in range(3):
        group = [g for g in form.findChildren(QGroupBox) if g.isCheckable()][-1]
        assert not group.isChecked()
        group.setChecked(True)
    assert form.value() == Node(child=Node(child=Node(child=Node())))

    nested = Node(name="a", child=Node(name="b"), others=[Node(name="c", child=Node())])
    form.set_value(nested)
    assert form.value() == nested


def test_recursive_model_with_required_fields(qtbot):
    form = _form(qtbot, RequiredNode)
    next(g for g in form.findChildren(QGroupBox) if g.isCheckable()).setChecked(True)
    assert form.value() == RequiredNode(name="", child=RequiredNode(name=""))


def test_recursive_union_builds_the_selected_variant(qtbot):
    class ExpressionModel(BaseModel):
        root: Expression = Leaf()

    form = _form(qtbot, ExpressionModel)
    picker = form.findChild(QComboBox)
    picker.setCurrentIndex(picker.findData("pair"))
    assert form.value().root == Pair()

    nested = ExpressionModel(root=Pair(left=Pair(left=Leaf(number=2.0))))
    form.set_value(nested)
    assert form.value() == nested


def test_enum_is_a_drop_down_and_path_is_a_text_field(qtbot):
    class Precision(Enum):
        FULL = "fp32"
        HALF = "fp16"

    class Level(Enum):
        LOW = 1
        HIGH = 2

    class OptionsModel(BaseModel):
        precision: Precision = Precision.HALF
        level: Level | None = Level.HIGH
        folder: Path = Path("runs/a")

    form = _form(qtbot, OptionsModel)
    precision, level = form.findChildren(QComboBox)

    assert not form.findChildren(QPlainTextEdit)
    assert [level.itemText(i) for i in range(level.count())] == ["LOW", "HIGH"]
    assert form.value() == OptionsModel()

    precision.setCurrentText("fp32")
    assert form.value().precision is Precision.FULL


def _wheel_event() -> QWheelEvent:
    return QWheelEvent(
        QPointF(5, 5),
        QPointF(5, 5),
        QPoint(0, 120),
        QPoint(0, 120),
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
        Qt.ScrollPhase.NoScrollPhase,
        False,
    )


def test_scrolling_over_an_unfocused_input_does_not_change_it(qtbot):
    class ScrollModel(BaseModel):
        count: int = 3
        ratio: float = 0.5
        mode: Literal["a", "b"] = "b"

    form = _form(qtbot, ScrollModel)
    for kind in (IntSpinBox, ScaledSpinBox, QComboBox):
        QApplication.sendEvent(form.findChild(kind), _wheel_event())

    assert form.value() == ScrollModel()


def test_custom_editors_start_from_complete_values_and_ignore_scrolling(qtbot):
    class Uniform(BaseModel):
        kind: Literal["uniform"] = "uniform"
        low: float
        high: float

    class Constant(BaseModel):
        kind: Literal["constant"] = "constant"
        value: float

    received: list[object] = []

    class RecordingEditor(EditorWidget):
        def __init__(self, spec, parent=None):
            super().__init__(parent)
            self.box = QSpinBox(self)

        def set_value(self, value: object) -> None:
            received.append(value)

        def value(self) -> object:
            return received[-1]

    AnyRange = Annotated[Uniform | Constant, Field(discriminator="kind")]

    class RangeModel(BaseModel):
        model: Annotated[Uniform | None, CustomEditor("range")] = None
        union: Annotated[AnyRange | None, CustomEditor("range")] = None
        items: list[Annotated[AnyRange, CustomEditor("range")]] = []

    form = ModelGui(RangeModel, custom_editors={"range": RecordingEditor})
    qtbot.addWidget(form)
    for switch in form.findChildren(QCheckBox) + form.findChildren(QGroupBox):
        if isinstance(switch, QCheckBox) or switch.isCheckable():
            switch.setChecked(True)
    next(b for b in form.findChildren(QToolButton) if b.text() == "Add").click()

    uniform = {"kind": "uniform", "low": 0.0, "high": 0.0}
    assert received and all(value == uniform for value in received)

    box = form.findChild(RecordingEditor).box
    QApplication.sendEvent(box, _wheel_event())
    assert box.value() == 0


def test_list_selection_is_not_an_edit_and_a_move_is_one_edit(qtbot):
    class ListModel(BaseModel):
        items: list[int] = [1, 2, 3]

    form = _form(qtbot, ListModel)
    changes: list[list[int]] = []
    form.value_changed.connect(lambda: changes.append(form.value().items))

    form.findChild(QListWidget).setCurrentRow(1)
    assert changes == []

    next(b for b in form.findChildren(QToolButton) if b.text() == "Down").click()
    assert changes == [[1, 3, 2]]


def test_item_label_adds_the_marked_field_after_the_type(qtbot):
    class Laser(BaseModel):
        kind: Literal["laser"] = "laser"
        serial: Annotated[str, ItemLabel()] = "A1"

    class Lens(BaseModel):
        kind: Literal["lens"] = "lens"
        name: str = "not marked, so not shown"

    class OpticsModel(BaseModel):
        items: list[Annotated[Laser | Lens, Field(discriminator="kind")]] = [
            Laser(),
            Lens(),
        ]

    form = _form(qtbot, OpticsModel)
    items = form.findChild(QListWidget)
    serial = form.findChild(QStackedWidget).currentWidget().findChild(QLineEdit)

    assert [items.item(i).text() for i in range(2)] == ["Laser: A1", "Lens"]

    serial.setText("B2")
    assert items.item(0).text() == "Laser: B2"

    serial.setText("")
    assert items.item(0).text() == "Laser"


def _errors(form: ModelGui) -> list[str]:
    """Return the visible error messages from top to bottom."""
    labels = [w for w in form.findChildren(QLabel) if ERROR_COLOR in w.styleSheet()]
    labels = [w for w in labels if w.text() and w.isVisibleTo(form)]
    form.grab()  # lays out the form
    return [
        label.text()
        for label in sorted(labels, key=lambda w: w.mapTo(form, QPoint(0, 0)).y())
    ]


def test_errors_are_shown_below_their_field_until_they_are_fixed(qtbot):
    class ErrorModel(BaseModel):
        run_name: str = Field("ok", min_length=2)
        extra: dict[str, float] = {}
        last: str = Field("ok", min_length=2, alias="lastName")

    form = _form(qtbot, ErrorModel)
    errors: list[ValueError] = []
    form.validation_error.connect(errors.append)
    run_name, last = form.findChildren(QLineEdit)
    extra = form.findChild(QPlainTextEdit)

    extra.setPlainText('{"a": ')
    assert _errors(form) == [
        "Not valid JSON: Expecting value (line 1, column 7)"
    ]
    with pytest.raises(ValueError, match="Not valid JSON"):
        form.value()

    extra.setPlainText('{"a": "x"}')
    last.setText("z")
    run_name.setText("x")
    too_short = "String should have at least 2 characters"
    wrong_number = _errors(form)[1]
    assert _errors(form) == [too_short, wrong_number, too_short]
    assert wrong_number.startswith("a: Input should be a valid number")
    assert isinstance(errors[-1], ValidationError)

    label = next(w for w in form.findChildren(QLabel) if w.text() == too_short)
    assert label.mapTo(form, QPoint(0, 0)).y() > run_name.mapTo(form, QPoint(0, 0)).y()

    extra.setPlainText('{"a": 1}')
    last.setText("ok")
    run_name.setText("ok")
    assert _errors(form) == []
    assert form.value().extra == {"a": 1.0}


def test_errors_are_shown_inside_nested_editors(qtbot):
    class Part(BaseModel):
        kind: Literal["part"] = "part"
        code: str = Field("ok", min_length=2)

    class Other(BaseModel):
        kind: Literal["other"] = "other"

    class NestedModel(BaseModel):
        child: Part | None = None
        union: Annotated[Part | Other, Field(discriminator="kind")] = Part()
        pair: tuple[int, Annotated[str, Field(min_length=2)]] = (1, "ok")

    form = _form(qtbot, NestedModel)
    broken = Part.model_construct(code="x")
    message = "String should have at least 2 characters"

    form.set_value(
        NestedModel.model_construct(child=broken, union=broken, pair=(1, "x"))
    )
    assert _errors(form) == [message, message, f"Item 2: {message}"]

    form.findChild(QGroupBox).setChecked(False)
    form.findChild(QComboBox).setCurrentText("Other")
    assert _errors(form) == [f"Item 2: {message}"]


def test_error_in_an_unselected_list_item_marks_the_item(qtbot):
    class Part(BaseModel):
        code: str = Field("ok", min_length=2)

    class PartsModel(BaseModel):
        parts: list[Part] = [Part(), Part()]
        codes: list[Annotated[str, Field(min_length=2)]] = ["ok"]

    form = _form(qtbot, PartsModel)
    parts, codes = form.findChildren(QListWidget)
    message = "String should have at least 2 characters"

    form.set_value(
        PartsModel.model_construct(
            parts=[Part(), Part.model_construct(code="x")], codes=["y"]
        )
    )
    assert _errors(form) == [f"Item 1: {message}"]
    assert parts.item(0).foreground().color() != QColor(ERROR_COLOR)
    assert parts.item(1).foreground().color() == QColor(ERROR_COLOR)

    parts.setCurrentRow(1)
    assert _errors(form) == [message, f"Item 1: {message}"]

    form.set_value(None)
    assert _errors(form) == []
    assert parts.item(1).foreground().color() != QColor(ERROR_COLOR)


def test_errors_without_a_visible_field_are_shown_below_the_form(qtbot):
    class RangeModel(BaseModel):
        low: int = 1
        high: int = 2
        secret: Annotated[int, WidgetUi(visible=False), Field(ge=0)] = 0

        @model_validator(mode="after")
        def check_order(self):
            if self.low > self.high:
                raise ValueError("low is above high")
            return self

    form = _form(qtbot, RangeModel)

    form.findChildren(IntSpinBox)[0].setValue(5)
    assert _errors(form) == ["Value error, low is above high"]

    form.set_value(RangeModel.model_construct(low=1, high=2, secret=-1))
    assert _errors(form) == ["secret: Input should be greater than or equal to 0"]


def test_optional_items_of_tuples_and_lists_can_be_switched(qtbot):
    class SparseModel(BaseModel):
        pair: tuple[int | None, int] = (None, 2)
        values: list[float | None] = [None]

    form = _form(qtbot, SparseModel)
    assert form.value() == SparseModel()

    for switch in form.findChildren(QCheckBox):
        switch.setChecked(True)
    assert form.value() == SparseModel(pair=(0, 2), values=[0.0])


def test_switching_an_optional_field_is_one_edit_and_keeps_its_value(qtbot):
    class OptionalModel(BaseModel):
        limit: float | None = 2.5

    form = _form(qtbot, OptionalModel)
    changes: list[float | None] = []
    form.value_changed.connect(lambda: changes.append(form.value().limit))
    switch = form.findChild(QCheckBox)

    switch.setChecked(False)
    switch.setChecked(True)

    assert changes == [None, 2.5]


def test_models_are_not_changed_by_pydantic_options(qtbot):
    class OptionsModel(BaseModel):
        model_config = ConfigDict(extra="allow", strict=True, serialize_by_alias=True)
        rate: float = Field(1.0, alias="learningRate")
        pair: tuple[int, int] = (1, 2)
        double: int = Field(default_factory=lambda data: 2 * data["pair"][1])

        @computed_field
        @property
        def total(self) -> int:
            return sum(self.pair)

    form = _form(qtbot, OptionsModel)
    assert form.value() == OptionsModel()

    value = OptionsModel(learningRate=0.5, pair=(3, 4), added="kept")
    form.set_value(value)
    assert form.value() == value

    form.set_value({"learningRate": 0.25})
    assert form.value().rate == 0.25


def test_none_as_the_default_of_a_required_type(qtbot):
    class SloppyModel(BaseModel):
        count: int = None
        name: str = None

    assert _form(qtbot, SloppyModel).value() == SloppyModel(count=0, name="")


def test_tab_leaves_a_multiline_box(qtbot):
    class JsonModel(BaseModel):
        extra: dict[str, int] = {}
        name: str = ""

    form = _form(qtbot, JsonModel)
    assert form.findChild(QPlainTextEdit).tabChangesFocus()


def test_removing_an_item_selects_the_next_one(qtbot):
    class ListModel(BaseModel):
        items: list[str] = ["a", "", "c"]

    form = _form(qtbot, ListModel)
    items = form.findChild(QListWidget)
    assert [items.item(i).text() for i in range(3)] == ["a", "(empty)", "c"]

    items.setCurrentRow(1)
    remove = next(b for b in form.findChildren(QToolButton) if b.text() == "Remove")
    remove.click()
    assert items.currentItem().text() == "c"

    remove.click()
    remove.click()
    assert form.value().items == []
    assert not remove.isEnabled()
