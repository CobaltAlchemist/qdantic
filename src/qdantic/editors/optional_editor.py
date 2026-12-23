from collections.abc import Callable

from PySide6.QtCore import QSignalBlocker
from PySide6.QtWidgets import QCheckBox, QGroupBox, QHBoxLayout, QVBoxLayout, QWidget

from ..fields import FieldSpec
from .base import EditorWidget, Errors


class _OptionalEditor(EditorWidget):
    """An editor with a switch; switched off means None.

    The inner editor is created the first time it is switched on, so that a model
    can contain itself.
    """

    def __init__(
        self,
        spec: FieldSpec,
        build_child: Callable[[QWidget], EditorWidget],
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self._spec = spec
        self._build_child = build_child
        self._child: EditorWidget | None = None

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        # A form shows the check box as the label of the row.
        self.switch: QCheckBox | QGroupBox
        if spec.kind == "model":
            self.switch = QGroupBox(spec.title, self)
            self.switch.setCheckable(True)
            self._child_layout = QVBoxLayout(self.switch)
        else:
            self.switch = QCheckBox(self)
            self._child_layout = layout
        layout.addWidget(self.switch)
        self.switch.setChecked(False)
        self.switch.toggled.connect(self._show_child)
        self.switch.toggled.connect(self.value_changed)

    def _show_child(self, present: bool) -> None:
        if present and self._child is None:
            self._child = self._build_child(self)
            self._child.set_value(self._spec.present_default_json)
            self._child.value_changed.connect(self.value_changed)
            self._child_layout.addWidget(self._child, 1)
        if self._child is not None:
            self._child.setVisible(present)

    def value(self) -> object:
        return self._child.value() if self.switch.isChecked() else None

    def set_value(self, value: object) -> None:
        present = value is not None
        with QSignalBlocker(self.switch):
            self.switch.setChecked(present)
        self._show_child(present)
        if self._child is not None:
            self._child.set_value(value if present else self._spec.present_default_json)

    def set_read_only(self) -> None:
        self.switch.setEnabled(False)

    def show_errors(self, errors: Errors) -> Errors:
        return self._child.show_errors(errors) if self.switch.isChecked() else errors
