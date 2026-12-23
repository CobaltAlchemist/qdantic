from importlib import import_module
from typing import TYPE_CHECKING

from .metadata import CustomEditor, ItemLabel, NumericUi, TextUi, WidgetUi

if TYPE_CHECKING:
    from .debouncer import ValueChangeDebouncer
    from .model_gui import ModelGui

__all__ = [
    "CustomEditor",
    "ItemLabel",
    "ModelGui",
    "NumericUi",
    "TextUi",
    "ValueChangeDebouncer",
    "WidgetUi",
]

# Loaded on first use, so models can be annotated without importing Qt.
_QT_EXPORTS = {
    "ModelGui": ".model_gui",
    "ValueChangeDebouncer": ".debouncer",
}


def __getattr__(name: str) -> object:
    if name in _QT_EXPORTS:
        return getattr(import_module(_QT_EXPORTS[name], __name__), name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
