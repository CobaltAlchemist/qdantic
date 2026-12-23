"""A custom type with its own editor, as an application using qdantic would add."""

from dataclasses import dataclass

from pydantic_core import core_schema
from PySide6.QtWidgets import QDoubleSpinBox, QHBoxLayout, QWidget

from qdantic.editors import EditorWidget


class Span:
    """A plain Python class that Pydantic cannot handle by itself."""

    def __init__(self, low: float, high: float):
        self.low = low
        self.high = high

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Span) and self.payload() == other.payload()

    def payload(self) -> dict[str, float]:
        return {"low": self.low, "high": self.high}


def _validate_span(value: object) -> Span:
    if isinstance(value, Span):
        return value
    if isinstance(value, dict) and value.keys() == {"low", "high"}:
        return Span(float(value["low"]), float(value["high"]))
    raise ValueError("Expected a Span or a low/high payload.")


@dataclass(frozen=True, slots=True)
class SpanSpec:
    decimals: int = 3

    def __get_pydantic_core_schema__(self, source_type, handler):
        return core_schema.no_info_plain_validator_function(
            _validate_span,
            serialization=core_schema.plain_serializer_function_ser_schema(
                Span.payload
            ),
        )


class SpanEditor(EditorWidget):
    def __init__(self, spec, parent: QWidget | None = None):
        super().__init__(parent)
        self._boxes: dict[str, QDoubleSpinBox] = {}
        layout = QHBoxLayout(self)
        for name in ("low", "high"):
            box = QDoubleSpinBox(self)
            box.setDecimals(spec.metadata_of(SpanSpec).decimals)
            box.valueChanged.connect(self.value_changed)
            layout.addWidget(box)
            self._boxes[name] = box

    def value(self) -> object:
        return {name: box.value() for name, box in self._boxes.items()}

    def set_value(self, value: object) -> None:
        for name, box in self._boxes.items():
            box.setValue(value[name])
