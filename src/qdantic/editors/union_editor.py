from PySide6.QtCore import QSignalBlocker
from PySide6.QtWidgets import QComboBox, QStackedWidget, QVBoxLayout, QWidget

from ..fields import FieldSpec
from .base import BuildEditor, EditorWidget, Errors, errors_at
from .inputs import ignore_wheel_unless_focused
from .object_editor import _ObjectEditor


class _UnionEditor(EditorWidget):
    """A drop-down of models above the form of the selected one.

    Each form is created the first time it is selected, so that a union can contain
    itself.
    """

    def __init__(
        self,
        spec: FieldSpec,
        build_editor: BuildEditor,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self._spec = spec
        self._build_editor = build_editor
        self._forms: dict[str, _ObjectEditor] = {}

        self._picker = QComboBox(self)
        for variant in spec.variants:
            self._picker.addItem(variant.title, variant.tag)
        ignore_wheel_unless_focused(self._picker)
        self._stack = QStackedWidget(self)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._picker)
        layout.addWidget(self._stack)

        self._picker.currentIndexChanged.connect(self._show_form)
        self._picker.currentIndexChanged.connect(self.value_changed)

    def _show_form(self) -> None:
        variant = self._spec.variants[self._picker.currentIndex()]
        form = self._forms.get(variant.tag)
        if form is None:
            form = _ObjectEditor(variant.model_cls, self._build_editor, self)
            form.set_value({})
            form.value_changed.connect(self.value_changed)
            self._forms[variant.tag] = form
            self._stack.addWidget(form)
        self._stack.setCurrentWidget(form)

    def value(self) -> object:
        return self._stack.currentWidget().value()

    def set_value(self, value: object) -> None:
        tag = value[self._spec.discriminator]
        with QSignalBlocker(self._picker):
            self._picker.setCurrentIndex(self._picker.findData(tag))
        self._show_form()
        self._stack.currentWidget().set_value(value)

    def show_errors(self, errors: Errors) -> Errors:
        own = [error for error in errors if not error[0]]
        inner = errors_at(errors, self._picker.currentData())
        return own + self._stack.currentWidget().show_errors(inner)
