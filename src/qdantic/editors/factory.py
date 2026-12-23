from functools import partial

from PySide6.QtWidgets import QAbstractSpinBox, QComboBox, QWidget

from ..fields import FieldSpec
from ..metadata import CustomEditor, WidgetUi
from .base import EditorWidget
from .inputs import (
    _BoolEditor,
    _ChoiceEditor,
    _JsonEditor,
    _NumberEditor,
    _TextEditor,
    ignore_wheel_unless_focused,
)
from .list_editor import _ListEditor
from .object_editor import _ObjectEditor
from .optional_editor import _OptionalEditor
from .tuple_editor import _TupleEditor
from .union_editor import _UnionEditor

CustomEditors = dict[object, type[EditorWidget]]


def build_editor(
    spec: FieldSpec,
    parent: QWidget | None = None,
    *,
    custom_editors: CustomEditors,
) -> EditorWidget:
    """Create the editor of a field. It has no value until `set_value` is called."""
    custom_cls = _custom_editor_class(spec, custom_editors)

    def build(parent: QWidget | None) -> EditorWidget:
        if custom_cls is not None:
            editor = custom_cls(spec, parent)
            for widget in editor.findChildren(QWidget):
                if isinstance(widget, (QAbstractSpinBox, QComboBox)):
                    ignore_wheel_unless_focused(widget)
        else:
            editor = _build_standard_editor(spec, parent, custom_editors)
        return _restrict(editor, spec)

    if spec.optional and not (custom_cls and custom_cls.handles_optional):
        return _restrict(_OptionalEditor(spec, build, parent), spec)
    return build(parent)


def _custom_editor_class(
    spec: FieldSpec,
    custom_editors: CustomEditors,
) -> type[EditorWidget] | None:
    for item in spec.metadata:
        if isinstance(item, CustomEditor):
            if item.key not in custom_editors:
                raise ValueError(f"No custom editor registered for key {item.key!r}.")
            return custom_editors[item.key]
        if type(item) in custom_editors:
            return custom_editors[type(item)]
    return None


def _build_standard_editor(
    spec: FieldSpec,
    parent: QWidget | None,
    custom_editors: CustomEditors,
) -> EditorWidget:
    build_nested = partial(build_editor, custom_editors=custom_editors)
    match spec.kind:
        case "bool":
            return _BoolEditor(spec, parent)
        case "int" | "float":
            return _NumberEditor(spec, parent)
        case "text":
            return _TextEditor(spec, parent)
        case "choice":
            return _ChoiceEditor(spec, parent)
        case "model":
            return _ObjectEditor(spec.model_cls, build_nested, parent)
        case "union":
            return _UnionEditor(spec, build_nested, parent)
        case "list":
            return _ListEditor(spec, build_nested, parent)
        case "tuple":
            return _TupleEditor(spec, build_nested, parent)
        case "json":
            return _JsonEditor(spec, parent)


def _restrict(editor: EditorWidget, spec: FieldSpec) -> EditorWidget:
    ui = spec.metadata_of(WidgetUi) or WidgetUi()
    if ui.display_only:
        editor.setEnabled(False)
    elif ui.read_only:
        editor.set_read_only()
    return editor
