import re
from math import floor, inf, isfinite, log10

from PySide6.QtCore import QLocale, QSize
from PySide6.QtGui import QValidator
from PySide6.QtWidgets import QDoubleSpinBox, QWidget

# The most Qt allows, so that the spin box never rounds the value it stores.
_STORAGE_DECIMALS = 323
_SHORTEST_TEXT_DIGITS = 12
_PARTIAL_NUMBER = re.compile(r"[+-]?[0-9.,]*([eE][+-]?[0-9]*)?")

# Unit prefix, factor and the unit to show when none is given.
_SCALES = {
    None: ("", 1.0, ""),
    "nano": ("n", 1e-9, ""),
    "micro": ("u", 1e-6, ""),
    "milli": ("m", 1e-3, ""),
    "percent": ("", 1e-2, "%"),
}


class ScaledSpinBox(QDoubleSpinBox):
    """Edits a float exactly, optionally shown in a scaled unit.

    `value()` is always the unscaled value; the arguments only affect the text.
    `conversion_factor` replaces the factor of `scale`, for units like um^2. Without
    `decimals` the text is as short as possible and uses scientific notation when
    needed. Without `step` the arrows follow the size of the value.
    """

    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        unit: str | None = None,
        scale: str | None = None,
        conversion_factor: float | None = None,
        step: float | None = None,
        decimals: int | None = None,
    ):
        super().__init__(parent)
        if scale not in _SCALES:
            supported = ", ".join(repr(name) for name in _SCALES)
            raise ValueError(f"Unsupported scale {scale!r}. Expected one of: {supported}.")
        prefix, factor, default_unit = _SCALES[scale]
        self._factor = conversion_factor or factor
        self._step = step
        self._decimals = decimals
        self._auto_step = 0.0
        self._last_stepped_value: float | None = None

        suffix = prefix + (unit or default_unit)
        self.setSuffix(f" {suffix}" if suffix else "")
        self.setDecimals(_STORAGE_DECIMALS)
        self.setRange(-inf, inf)

    @property
    def factor(self) -> float:
        return self._factor

    def scaledValue(self) -> float:
        return self.value() / self._factor

    def setScaledValue(self, value: float) -> None:
        self.setValue(self._unscaled(value))

    def textFromValue(self, value: float) -> str:
        locale = self.locale()
        if not self.isGroupSeparatorShown():
            locale.setNumberOptions(
                locale.numberOptions() | QLocale.NumberOption.OmitGroupSeparator
            )
        if self._decimals is None:
            return locale.toString(value / self._factor, "g", _SHORTEST_TEXT_DIGITS)
        return locale.toString(value / self._factor, "f", self._decimals)

    def valueFromText(self, text: str) -> float:
        number_text = self._number_text(text)
        value, ok = self.locale().toDouble(number_text)
        # Unedited text may be rounded, so it must not replace the exact value.
        if not ok or number_text == self.textFromValue(self.value()):
            return self.value()
        return self._unscaled(value)

    def validate(self, text: str, pos: int) -> tuple[QValidator.State, str, int]:
        number_text = self._number_text(text)
        _, ok = self.locale().toDouble(number_text)
        if not ok and not _PARTIAL_NUMBER.fullmatch(number_text):
            return (QValidator.State.Invalid, text, pos)
        # A number outside the range may be the start of a longer, valid one.
        if ok and self.minimum() <= self.valueFromText(text) <= self.maximum():
            return (QValidator.State.Acceptable, text, pos)
        return (QValidator.State.Intermediate, text, pos)

    def fixup(self, text: str) -> str:
        value = min(max(self.valueFromText(text), self.minimum()), self.maximum())
        number_text = self.locale().toString(value / self._factor, "g", 17)
        return number_text + self.suffix()

    def stepBy(self, steps: int) -> None:
        # Keep one step size while stepping, so that zero can be reached.
        if self.value() != self._last_stepped_value:
            self._auto_step = _step_for(self.scaledValue())
        step = self._step or self._auto_step
        scaled_value = self.scaledValue() + steps * step
        if abs(scaled_value) < step * 1e-9:
            scaled_value = 0.0
        self.setScaledValue(float(f"{scaled_value:.15g}"))
        self._last_stepped_value = self.value()

    def sizeHint(self) -> QSize:
        hint = super().sizeHint()
        text_width = self.fontMetrics().horizontalAdvance("0" * 10 + self.suffix())
        hint.setWidth(text_width + 2 * hint.height())
        return hint

    def minimumSizeHint(self) -> QSize:
        return self.sizeHint()

    def _number_text(self, text: str) -> str:
        return text.strip().removesuffix(self.suffix().strip()).strip()

    def _unscaled(self, scaled_value: float) -> float:
        if self._factor == 1.0:
            return scaled_value
        # 632.8 * 1e-9 is 6.328000000000001e-07; drop that rounding noise.
        return float(f"{scaled_value * self._factor:.15g}")


def _step_for(value: float) -> float:
    if value == 0 or not isfinite(value):
        return 0.1
    return 10.0 ** (floor(log10(abs(value))) - 1)
