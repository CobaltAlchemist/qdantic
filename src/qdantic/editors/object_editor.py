from pydantic import BaseModel
from PySide6.QtCore import QSignalBlocker
from PySide6.QtWidgets import (
    QCheckBox,
    QFormLayout,
    QGroupBox,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from ..fields import FieldSpec, model_field_specs
from ..metadata import WidgetUi
from .base import (
    BuildEditor,
    EditorWidget,
    Errors,
    error_text,
    errors_at,
    make_error_label,
)
from .optional_editor import _OptionalEditor


class _ObjectEditor(EditorWidget):
    """A form with one row per field of a model."""

    def __init__(
        self,
        model_cls: type[BaseModel],
        build_editor: BuildEditor,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self._model_cls = model_cls
        self._specs = model_field_specs(model_cls)
        self._editors: dict[str, EditorWidget] = {}
        self._error_labels: dict[str, QLabel] = {}
        # Holds what the form does not show: hidden fields and allowed extras.
        self._payload: dict[str, object] = {}
        self._form = QFormLayout(self)
        self._form.setContentsMargins(0, 0, 0, 0)
        self._form.setFieldGrowthPolicy(
            QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow
        )
        for spec in self._specs:
            if not _is_hidden(spec):
                self._add_row(spec, build_editor(spec, self))

    def _add_row(self, spec: FieldSpec, editor: EditorWidget) -> None:
        self._editors[spec.name] = editor
        editor.value_changed.connect(self.value_changed)
        editor.setToolTip(spec.description or "")

        if isinstance(editor, _OptionalEditor):
            label = editor.switch
        elif spec.kind == "model":
            label = QGroupBox(spec.title, self)
            QVBoxLayout(label).addWidget(editor)
        else:
            label = QLabel(spec.title, self)
        label.setToolTip(spec.description or "")

        if isinstance(label, QCheckBox):
            label.setText(spec.title)
        if isinstance(label, QGroupBox):
            self._form.addRow(editor if editor.isAncestorOf(label) else label)
        else:
            self._form.addRow(label, editor)

    def value(self) -> object:
        edited = {name: editor.value() for name, editor in self._editors.items()}
        return {**self._payload, **edited}

    def set_value(self, value: object) -> None:
        defaults = {spec.name: spec.default_json for spec in self._specs}
        self._payload = {**defaults, **value}
        with QSignalBlocker(self):
            for name, editor in self._editors.items():
                editor.set_value(self._payload[name])

    def show_errors(self, errors: Errors) -> Errors:
        rest = errors
        for name, editor in self._editors.items():
            # Pydantic reports a field under its alias if it has one.
            keys = (name, self._model_cls.model_fields[name].validation_alias)
            unplaced = editor.show_errors(errors_at(errors, *keys))
            self._show_row_error(name, error_text(unplaced))
            rest = [error for error in rest if error[0][:1] not in [(k,) for k in keys]]
        return rest

    def _show_row_error(self, name: str, text: str) -> None:
        label = self._error_labels.get(name)
        if label is None:
            if not text:
                return
            label = self._error_labels[name] = make_error_label(self)
            editor = self._editors[name]
            row, _role = self._form.getWidgetPosition(editor)
            if row < 0:  # the editor is inside a group box
                row, _role = self._form.getWidgetPosition(editor.parentWidget())
            self._form.insertRow(row + 1, "", label)
        label.setText(text)
        self._form.setRowVisible(label, bool(text))


def _is_hidden(spec: FieldSpec) -> bool:
    ui = spec.metadata_of(WidgetUi) or WidgetUi()
    return not ui.visible or len(spec.choices) == 1
