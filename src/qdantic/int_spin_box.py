import re

from PySide6.QtCore import QSize, Signal
from PySide6.QtGui import QValidator
from PySide6.QtWidgets import QAbstractSpinBox, QWidget

_PARTIAL_INTEGER = re.compile(r"[+-]?[0-9]*")


class IntSpinBox(QAbstractSpinBox):
    """A spin box for Python integers of any size (QSpinBox stops at 32 bits)."""

    valueChanged = Signal(object)

    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        minimum: int | None = None,
        maximum: int | None = None,
        step: int = 1,
        unit: str | None = None,
    ):
        super().__init__(parent)
        self._minimum = minimum
        self._maximum = maximum
        self._step = step
        self._suffix = f" {unit}" if unit else ""
        self._value = self._limited(0)
        self._show_value()
        self.lineEdit().textEdited.connect(self._read_text)
        self.editingFinished.connect(self._finish_editing)

    def value(self) -> int:
        return self._value

    def setValue(self, value: int) -> None:
        self._store(self._limited(value))
        self._show_value()

    def minimum(self) -> int | None:
        return self._minimum

    def maximum(self) -> int | None:
        return self._maximum

    def stepBy(self, steps: int) -> None:
        self.setValue(self._value + steps * self._step)

    def stepEnabled(self) -> QAbstractSpinBox.StepEnabledFlag:
        enabled = QAbstractSpinBox.StepEnabledFlag.StepNone
        if not self.isReadOnly():
            if self._value != self._maximum:
                enabled |= QAbstractSpinBox.StepEnabledFlag.StepUpEnabled
            if self._value != self._minimum:
                enabled |= QAbstractSpinBox.StepEnabledFlag.StepDownEnabled
        return enabled

    def validate(self, text: str, pos: int) -> tuple[QValidator.State, str, int]:
        if not _PARTIAL_INTEGER.fullmatch(self._number_text(text)):
            return (QValidator.State.Invalid, text, pos)
        # A number outside the range may be the start of a longer, valid one.
        value = self._parse(text)
        if value is None or value != self._limited(value):
            return (QValidator.State.Intermediate, text, pos)
        return (QValidator.State.Acceptable, text, pos)

    def sizeHint(self) -> QSize:
        hint = super().sizeHint()
        text_width = self.fontMetrics().horizontalAdvance("0" * 10 + self._suffix)
        hint.setWidth(text_width + 2 * hint.height())
        return hint

    def minimumSizeHint(self) -> QSize:
        return self.sizeHint()

    def _number_text(self, text: str) -> str:
        return text.strip().removesuffix(self._suffix.strip()).strip()

    def _parse(self, text: str) -> int | None:
        try:
            return int(self._number_text(text))
        except ValueError:
            return None

    def _limited(self, value: int) -> int:
        if self._minimum is not None:
            value = max(value, self._minimum)
        if self._maximum is not None:
            value = min(value, self._maximum)
        return value

    def _store(self, value: int) -> None:
        if value != self._value:
            self._value = value
            self.valueChanged.emit(value)

    def _show_value(self) -> None:
        self.lineEdit().setText(f"{self._value}{self._suffix}")

    def _read_text(self, text: str) -> None:
        value = self._parse(text)
        if value is not None and value == self._limited(value):
            self._store(value)

    def _finish_editing(self) -> None:
        value = self._parse(self.lineEdit().text())
        self.setValue(self._value if value is None else value)
