from collections.abc import Callable

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QLabel, QWidget

from ..fields import FieldSpec

ERROR_COLOR = "#e5534b"

# Validation errors as (location, message), with the location relative to an editor.
Errors = list[tuple[tuple[str | int, ...], str]]


class EditorWidget(QWidget):
    """Edits one value as JSON-compatible data.

    Subclass it for a custom editor, with `(spec, parent)` as constructor arguments.
    Emit `value_changed` on user edits. The form calls `set_value` before it reads
    the value, and ignores signals emitted meanwhile.
    """

    value_changed = Signal()

    # Set this if `set_value` accepts None and `value` can return it. Otherwise
    # optional fields get a check box that switches the editor off.
    handles_optional = False

    def value(self) -> object:
        raise NotImplementedError

    def set_value(self, value: object) -> None:
        raise NotImplementedError

    def set_read_only(self) -> None:
        self.setEnabled(False)

    def show_errors(self, errors: Errors) -> Errors:
        """Show errors next to the parts of this editor that they belong to.

        Replaces the errors shown before. Returns the ones that do not belong to a
        part, for the caller to show.
        """
        return errors


# Builds the editor of a nested field.
BuildEditor = Callable[[FieldSpec, QWidget], EditorWidget]


def errors_at(errors: Errors, *keys: object) -> Errors:
    """Return the errors below any of `keys`, relative to it."""
    return [(loc[1:], message) for loc, message in errors if loc and loc[0] in keys]


def error_text(errors: Errors) -> str:
    return "\n".join(
        ": ".join([*map(str, loc), message]) for loc, message in errors
    )


def make_error_label(parent: QWidget) -> QLabel:
    label = QLabel(parent)
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setWordWrap(True)
    label.setStyleSheet(f"color: {ERROR_COLOR}")
    return label
