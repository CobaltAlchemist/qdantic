import sys
from typing import Annotated

from pydantic import BaseModel, Field
from PySide6.QtWidgets import (
    QApplication,
    QDoubleSpinBox,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QVBoxLayout,
    QWidget,
)

from .editors import EditorWidget
from .fields import FieldSpec
from .metadata import CustomEditor, NumericUi
from .model_gui import ModelGui


class RangeEditor(EditorWidget):
    """Example custom editor: a (low, high) pair on one line."""

    def __init__(self, spec: FieldSpec, parent: QWidget | None = None):
        super().__init__(parent)
        self._low = QDoubleSpinBox()
        self._high = QDoubleSpinBox()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._low)
        layout.addWidget(QLabel("to"))
        layout.addWidget(self._high)
        self._low.valueChanged.connect(self.value_changed)
        self._high.valueChanged.connect(self.value_changed)

    def value(self) -> object:
        return [self._low.value(), self._high.value()]

    def set_value(self, value: object) -> None:
        low, high = value
        self._low.setValue(low)
        self._high.setValue(high)


class DemoNestedModel(BaseModel):
    enabled: bool = True
    sample_distance: Annotated[
        float,
        NumericUi(unit="m", scale="milli", step=0.1, decimals=2),
    ] = Field(default=1.5e-3, title="Sample distance")


class DemoModel(BaseModel):
    name: str = Field(default="demo", description="Simple standalone demo model.")
    optional_value: float | None = None
    nested: DemoNestedModel = Field(default_factory=DemoNestedModel)
    limits: Annotated[tuple[float, float], CustomEditor("demo.range")] = (0.5, 1.5)


class DemoWidget(QWidget):
    """A form with the resulting JSON below it."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.form = ModelGui(DemoModel, custom_editors={"demo.range": RangeEditor})
        self.json_view = QPlainTextEdit()
        self.json_view.setReadOnly(True)
        layout = QVBoxLayout(self)
        layout.addWidget(self.form)
        layout.addWidget(QLabel("Resulting JSON"))
        layout.addWidget(self.json_view)
        self.form.value_changed.connect(self._show_json)
        self._show_json()

    def _show_json(self) -> None:
        self.json_view.setPlainText(self.form.value().model_dump_json(indent=2))


def main() -> int:
    app = QApplication(sys.argv)
    window = DemoWidget()
    window.setWindowTitle("qdantic demo")
    window.resize(640, 480)
    window.show()
    return app.exec()
