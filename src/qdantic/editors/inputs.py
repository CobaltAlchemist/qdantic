"""Editors made of a single Qt input."""

import json
import math

from annotated_types import Ge, Gt, Le, Lt, MaxLen
from PySide6.QtCore import QEvent, QObject, QSize, Qt, SignalInstance
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QLineEdit,
    QPlainTextEdit,
    QWidget,
)

from ..fields import FieldSpec
from ..int_spin_box import IntSpinBox
from ..metadata import NumericUi, TextUi
from ..scaled_spin_box import ScaledSpinBox
from .base import EditorWidget, Errors


class _InputEditor(EditorWidget):
    def __init__(
        self,
        spec: FieldSpec,
        widget: QWidget,
        changed: SignalInstance,
        parent: QWidget | None,
    ):
        super().__init__(parent)
        self._spec = spec
        self._widget = widget
        changed.connect(self.value_changed)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(widget)

    def set_read_only(self) -> None:
        if hasattr(self._widget, "setReadOnly"):
            self._widget.setReadOnly(True)
        else:
            self.setEnabled(False)


class _BoolEditor(_InputEditor):
    def __init__(self, spec: FieldSpec, parent: QWidget | None = None):
        widget = QCheckBox()
        super().__init__(spec, widget, widget.toggled, parent)

    def value(self) -> object:
        return self._widget.isChecked()

    def set_value(self, value: object) -> None:
        self._widget.setChecked(bool(value))


class _ChoiceEditor(_InputEditor):
    def __init__(self, spec: FieldSpec, parent: QWidget | None = None):
        widget = QComboBox()
        for value, label in spec.choices:
            widget.addItem(label, value)
        ignore_wheel_unless_focused(widget)
        super().__init__(spec, widget, widget.currentIndexChanged, parent)

    def value(self) -> object:
        return self._widget.currentData()

    def set_value(self, value: object) -> None:
        self._widget.setCurrentIndex(self._widget.findData(value))


class _NumberEditor(_InputEditor):
    def __init__(self, spec: FieldSpec, parent: QWidget | None = None):
        ui = spec.metadata_of(NumericUi) or NumericUi()
        if spec.kind == "int":
            minimum, maximum = _int_limits(spec.metadata)
            widget = IntSpinBox(
                minimum=minimum,
                maximum=maximum,
                step=max(1, int(ui.step or 1)),
                unit=ui.unit,
            )
        else:
            minimum, maximum = _float_limits(spec.metadata)
            widget = ScaledSpinBox(
                unit=ui.unit,
                scale=ui.scale,
                conversion_factor=ui.conversion_factor,
                step=ui.step,
                decimals=ui.decimals,
            )
            widget.setRange(minimum, maximum)
        ignore_wheel_unless_focused(widget)
        super().__init__(spec, widget, widget.valueChanged, parent)

    def value(self) -> object:
        return self._widget.value()

    def set_value(self, value: object) -> None:
        self._widget.setValue(value)


class _TextEditor(_InputEditor):
    def __init__(self, spec: FieldSpec, parent: QWidget | None = None):
        ui = spec.metadata_of(TextUi) or TextUi()
        widget = CompactTextEdit() if ui.multiline else QLineEdit()
        widget.setPlaceholderText(ui.placeholder or "")
        if isinstance(widget, QLineEdit):
            for item in spec.metadata:
                if isinstance(item, MaxLen):
                    widget.setMaxLength(item.max_length)
        super().__init__(spec, widget, widget.textChanged, parent)

    def value(self) -> object:
        if isinstance(self._widget, QLineEdit):
            return self._widget.text()
        return self._widget.toPlainText()

    def set_value(self, value: object) -> None:
        if isinstance(self._widget, QLineEdit):
            self._widget.setText(value)
        else:
            self._widget.setPlainText(value)


class InvalidJsonError(ValueError):
    """The text of a JSON box is not JSON (yet)."""


class _JsonEditor(_InputEditor):
    """For types without an editor of their own."""

    def __init__(self, spec: FieldSpec, parent: QWidget | None = None):
        widget = CompactTextEdit()
        widget.setPlaceholderText("JSON")
        super().__init__(spec, widget, widget.textChanged, parent)

    def value(self) -> object:
        try:
            return json.loads(self._widget.toPlainText() or "null")
        except json.JSONDecodeError as exc:
            raise InvalidJsonError(
                f"Not valid JSON: {exc.msg} (line {exc.lineno}, column {exc.colno})"
            ) from exc

    def show_errors(self, errors: Errors) -> Errors:
        try:
            self.value()
        except InvalidJsonError as exc:
            return [((), str(exc))]
        return errors

    def set_value(self, value: object) -> None:
        self._widget.setPlainText(json.dumps(value, indent=2))


def _int_limits(metadata: tuple[object, ...]) -> tuple[int | None, int | None]:
    minimum = maximum = None
    for item in metadata:
        if isinstance(item, Ge):
            minimum = math.ceil(item.ge)
        elif isinstance(item, Gt):
            minimum = math.floor(item.gt) + 1
        elif isinstance(item, Le):
            maximum = math.floor(item.le)
        elif isinstance(item, Lt):
            maximum = math.ceil(item.lt) - 1
    return minimum, maximum


def _float_limits(metadata: tuple[object, ...]) -> tuple[float, float]:
    minimum, maximum = -math.inf, math.inf
    for item in metadata:
        if isinstance(item, Ge):
            minimum = item.ge
        elif isinstance(item, Gt):
            minimum = math.nextafter(item.gt, math.inf)
        elif isinstance(item, Le):
            maximum = item.le
        elif isinstance(item, Lt):
            maximum = math.nextafter(item.lt, -math.inf)
    return minimum, maximum


class CompactHeight:
    """Mixin for scrolling widgets, which Qt makes about 200 pixels tall."""

    def sizeHint(self) -> QSize:
        hint = super().sizeHint()
        hint.setHeight(self.fontMetrics().lineSpacing() * 6)
        return hint


class CompactTextEdit(CompactHeight, QPlainTextEdit):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setTabChangesFocus(True)


class _WheelFilter(QObject):
    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if event.type() == QEvent.Type.Wheel and not watched.hasFocus():
            event.ignore()
            return True
        return False


def ignore_wheel_unless_focused(widget: QWidget) -> None:
    """Keep scrolling a page from editing the inputs under the pointer."""
    widget.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
    widget.installEventFilter(_WheelFilter(widget))
