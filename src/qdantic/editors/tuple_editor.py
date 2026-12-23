from PySide6.QtWidgets import QHBoxLayout, QWidget

from ..fields import FieldSpec
from .base import BuildEditor, EditorWidget, Errors, errors_at


class _TupleEditor(EditorWidget):
    """The items of a fixed-length tuple, side by side."""

    def __init__(
        self,
        spec: FieldSpec,
        build_editor: BuildEditor,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self._editors = [build_editor(item, self) for item in spec.items]
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        for item, editor in zip(spec.items, self._editors, strict=True):
            editor.setToolTip(item.description or "")
            editor.value_changed.connect(self.value_changed)
            layout.addWidget(editor)

    def value(self) -> object:
        return [editor.value() for editor in self._editors]

    def set_value(self, value: object) -> None:
        for editor, item in zip(self._editors, value, strict=True):
            editor.set_value(item)

    def show_errors(self, errors: Errors) -> Errors:
        rest = [error for error in errors if not error[0]]
        for index, editor in enumerate(self._editors):
            for loc, message in editor.show_errors(errors_at(errors, index)):
                rest.append(((f"Item {index + 1}", *loc), message))
        return rest
