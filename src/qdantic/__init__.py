from importlib import import_module
from typing import TYPE_CHECKING

from .fields import FieldSpec
from .metadata import CustomEditor, ItemLabel, NumericUi, TextUi, WidgetUi

if TYPE_CHECKING:
    from .debouncer import ValueChangeDebouncer
    from .editors import EditorWidget
    from .int_spin_box import IntSpinBox
    from .model_gui import ModelGui
    from .scaled_spin_box import ScaledSpinBox

__all__ = [
    "CustomEditor",
    "EditorWidget",
    "FieldSpec",
    "IntSpinBox",
    "ItemLabel",
    "ModelGui",
    "NumericUi",
    "ScaledSpinBox",
    "TextUi",
    "ValueChangeDebouncer",
    "WidgetUi",
]

# Loaded on first use, so models can be annotated without importing Qt.
_QT_EXPORTS = {
    "EditorWidget": ".editors",
    "IntSpinBox": ".int_spin_box",
    "ModelGui": ".model_gui",
    "ScaledSpinBox": ".scaled_spin_box",
    "ValueChangeDebouncer": ".debouncer",
}


def __getattr__(name: str) -> object:
    if name in _QT_EXPORTS:
        return getattr(import_module(_QT_EXPORTS[name], __name__), name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
