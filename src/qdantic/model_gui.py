from functools import partial
from typing import Generic, TypeVar

from pydantic import BaseModel, ValidationError
from pydantic_core import from_json, to_json
from PySide6.QtCore import Signal, Slot
from PySide6.QtWidgets import QGroupBox, QVBoxLayout, QWidget

from .debouncer import ValueChangeDebouncer
from .editors import EditorWidget
from .editors.base import error_text, make_error_label
from .editors.factory import build_editor
from .editors.inputs import InvalidJsonError
from .editors.object_editor import _ObjectEditor
from .fields import dump_model, model_title

ModelT = TypeVar("ModelT", bound=BaseModel)


class ModelGui(QGroupBox, Generic[ModelT]):
    """A form for a Pydantic model.

    `value_changed` is emitted when an edit leaves the form valid. Otherwise the form
    shows the errors beside the fields and emits `validation_error` with the exception
    that `value()` raises: a `pydantic.ValidationError`, or a plain `ValueError` for
    broken JSON. With `debounce_ms`, signals wait until the edits pause for that long;
    `value()` is always current.
    """

    value_changed = Signal()
    validation_error = Signal(object)

    def __init__(
        self,
        model: type[ModelT],
        value: ModelT | dict[str, object] | None = None,
        debounce_ms: int = 0,
        custom_editors: dict[str, type[EditorWidget]] | None = None,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self._model_cls = model
        self.setTitle(model_title(model))

        build = partial(build_editor, custom_editors=custom_editors or {})
        self._editor = _ObjectEditor(model, build, self)
        self._editor.set_value(self._payload(value))
        # For errors that belong to no visible field.
        self._error_label = make_error_label(self)
        self._error_label.hide()
        layout = QVBoxLayout(self)
        layout.addWidget(self._editor)
        layout.addWidget(self._error_label)

        self._debouncer = ValueChangeDebouncer(debounce_ms, self)
        self._debouncer.triggered.connect(self._report_change)
        self._editor.value_changed.connect(self._debouncer.trigger)

    def value(self) -> ModelT:
        return self._model_cls.model_validate_json(
            self._json(), by_alias=True, by_name=True
        )

    def set_value(self, value: ModelT | dict[str, object] | None) -> None:
        """Load a model or its data. None restores the defaults."""
        self._editor.set_value(self._payload(value))
        self._debouncer.trigger()

    def json_state(self) -> dict[str, object]:
        """Return the current input as JSON data, without validating it."""
        return from_json(self._json())

    @Slot()
    def hold_value_updates(self) -> None:
        """Delay signals until a matching `resume_value_updates`.

        Edits made meanwhile, such as during a slow render, are reported once.
        """
        self._debouncer.hold()

    @Slot()
    def resume_value_updates(self) -> None:
        self._debouncer.release()

    @Slot()
    def flush_value_updates(self) -> None:
        """Report a pending change now instead of after `debounce_ms`."""
        self._debouncer.flush()

    def _payload(
        self,
        value: ModelT | dict[str, object] | None,
    ) -> dict[str, object]:
        if value is None:
            return {}
        if not isinstance(value, BaseModel):
            value = self._model_cls.model_validate(value, by_alias=True, by_name=True)
        return dump_model(value)

    def _json(self) -> bytes:
        return to_json(self._editor.value(), inf_nan_mode="constants")

    @Slot()
    def _report_change(self) -> None:
        errors, error = [], None
        try:
            self.value()
        except ValidationError as exc:
            error = exc
            errors = [(item["loc"], item["msg"]) for item in exc.errors()]
        except InvalidJsonError as exc:  # the JSON box itself knows what is wrong
            error = exc
        except ValueError as exc:  # from a custom editor
            error = exc
            errors = [((), str(exc))]

        unplaced = self._editor.show_errors(errors)
        self._error_label.setText(error_text(unplaced))
        self._error_label.setVisible(bool(unplaced))
        if error is None:
            self.value_changed.emit()
        else:
            self.validation_error.emit(error)
