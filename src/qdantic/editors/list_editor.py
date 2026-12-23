from annotated_types import MaxLen, MinLen
from PySide6.QtCore import QSignalBlocker, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QListWidget,
    QStackedWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from ..fields import FieldSpec, initial_values, model_field_specs, model_title
from ..metadata import ItemLabel
from .base import ERROR_COLOR, BuildEditor, EditorWidget, Errors, errors_at
from .inputs import CompactHeight, ignore_wheel_unless_focused


class _CompactListWidget(CompactHeight, QListWidget):
    pass


class _ListEditor(EditorWidget):
    """A list of items beside the editor of the selected one."""

    def __init__(
        self,
        spec: FieldSpec,
        build_editor: BuildEditor,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        (self._item_spec,) = spec.items
        self._build_editor = build_editor
        self._min_items = 0
        self._max_items = float("inf")
        for item in spec.metadata:
            if isinstance(item, MinLen):
                self._min_items = item.min_length
            elif isinstance(item, MaxLen):
                self._max_items = item.max_length

        self._list = _CompactListWidget(self)
        self._stack = QStackedWidget(self)
        self._type_picker = QComboBox(self)
        for variant in self._item_spec.variants:
            self._type_picker.addItem(variant.title, variant.tag)
        self._type_picker.setVisible(self._type_picker.count() > 0)
        ignore_wheel_unless_focused(self._type_picker)

        buttons = QHBoxLayout()
        buttons.addWidget(self._type_picker)
        self._add = self._add_button(buttons, "Add", self._add_item)
        self._remove = self._add_button(buttons, "Remove", self._remove_item)
        self._up = self._add_button(buttons, "Up", lambda: self._move_item(-1))
        self._down = self._add_button(buttons, "Down", lambda: self._move_item(1))
        buttons.addStretch(1)
        body = QHBoxLayout()
        body.addWidget(self._list, 1)
        body.addWidget(self._stack, 3)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(buttons)
        layout.addLayout(body)

        self._list.currentRowChanged.connect(self._stack.setCurrentIndex)
        self._list.currentRowChanged.connect(self._update_buttons)

    def _add_button(self, layout: QHBoxLayout, text: str, action) -> QToolButton:
        button = QToolButton(self)
        button.setText(text)
        button.clicked.connect(action)
        layout.addWidget(button)
        return button

    def _editors(self) -> list[EditorWidget]:
        return [self._stack.widget(index) for index in range(self._stack.count())]

    def _append(self, value: object) -> None:
        editor = self._build_editor(self._item_spec, self)
        editor.set_value(value)
        editor.value_changed.connect(self._update_labels)
        editor.value_changed.connect(self.value_changed)
        self._stack.addWidget(editor)
        self._list.addItem("")

    def _drop(self, index: int) -> None:
        editor = self._stack.widget(index)
        self._stack.removeWidget(editor)
        editor.deleteLater()
        self._list.takeItem(index)

    def _select(self, index: int) -> None:
        self._list.setCurrentRow(index)
        self._stack.setCurrentIndex(index)
        self._update_labels()
        self._update_buttons()

    def _update_labels(self) -> None:
        for index, editor in enumerate(self._editors()):
            try:
                label = _item_label(self._item_spec, editor.value())
            except ValueError:  # half-typed JSON inside the item
                continue
            self._list.item(index).setText(label)

    def _update_buttons(self) -> None:
        count, index = self._list.count(), self._list.currentRow()
        self._add.setEnabled(count < self._max_items)
        self._remove.setEnabled(index >= 0 and count > self._min_items)
        self._up.setEnabled(index > 0)
        self._down.setEnabled(0 <= index < count - 1)

    def _add_item(self) -> None:
        value = self._item_spec.present_value
        if self._item_spec.kind == "union":
            variant = self._item_spec.variants[self._type_picker.currentIndex()]
            value = initial_values(variant.model_cls)
        self._append(value)
        self._select(self._list.count() - 1)
        self.value_changed.emit()

    def _remove_item(self) -> None:
        index = self._list.currentRow()
        self._drop(index)
        self._select(min(index, self._list.count() - 1))
        self.value_changed.emit()

    def _move_item(self, offset: int) -> None:
        index = self._list.currentRow()
        with QSignalBlocker(self._list):
            self._list.insertItem(index + offset, self._list.takeItem(index))
        editor = self._stack.widget(index)
        self._stack.removeWidget(editor)
        self._stack.insertWidget(index + offset, editor)
        self._select(index + offset)
        self.value_changed.emit()

    def value(self) -> object:
        return [editor.value() for editor in self._editors()]

    def set_value(self, value: object) -> None:
        while self._list.count():
            self._drop(0)
        for item in value:
            self._append(item)
        self._select(0 if value else -1)

    def show_errors(self, errors: Errors) -> Errors:
        rest = [error for error in errors if not error[0]]
        for index, editor in enumerate(self._editors()):
            inner = errors_at(errors, index)
            unplaced = editor.show_errors(inner)
            rest += [((f"Item {index + 1}", *loc), text) for loc, text in unplaced]
            # The editor of an item is hidden until the item is selected.
            color = QColor(ERROR_COLOR) if inner or unplaced else None
            self._list.item(index).setData(Qt.ItemDataRole.ForegroundRole, color)
        return rest


def _item_label(spec: FieldSpec, value: object) -> str:
    model_cls = spec.model_cls
    for variant in spec.variants:
        if isinstance(value, dict) and value[spec.discriminator] == variant.tag:
            model_cls = variant.model_cls
    if model_cls is None or value is None:
        return "(empty)" if value == "" else str(value)
    for field in model_field_specs(model_cls):
        if field.metadata_of(ItemLabel) and value[field.name] not in (None, ""):
            return f"{model_title(model_cls)}: {value[field.name]}"
    return model_title(model_cls)
