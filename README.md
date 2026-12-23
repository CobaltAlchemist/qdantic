# qdantic

Qt forms generated from Pydantic models. Give it a model class and it builds an
editor widget for every field; read back a validated model instance.

```python
from typing import Annotated, Literal

from pydantic import BaseModel, Field
from PySide6.QtWidgets import QApplication
from qdantic import ModelGui, NumericUi


class Camera(BaseModel):
    name: str = "main"
    mode: Literal["mono", "rgb"] = "mono"
    frames: int = Field(default=10, ge=1, le=100)
    pixel_size: Annotated[float, NumericUi(unit="m", scale="micro")] = 3.45e-6


app = QApplication([])
form = ModelGui(Camera)
form.value_changed.connect(lambda: print(form.value()))
form.show()
app.exec()
```

![The form next to the JSON it produces](https://raw.githubusercontent.com/CobaltAlchemist/qdantic/main/docs/demo.png)

Nested models, optional fields, lists, fixed-length tuples, enums and
discriminated unions get their own editors. Other types fall back to a JSON text
box. Do not use a form for secrets such as `SecretStr`: Pydantic masks them, so
their value is lost.

## Install

```
pip install qdantic
```

It needs Python 3.11 or newer. Qt comes from `PySide6-Essentials`, and is only loaded
when you create a form, so your models also work in programs without a GUI.

## Using a form

- `form.value()` returns a validated model. `form.set_value(...)` loads a model or its data.
- `value_changed` is emitted when an edit leaves the form valid. Pass `debounce_ms` to
  wait for a pause in the typing first.
- While something slow runs, such as a render, call `form.hold_value_updates()`, and
  `form.resume_value_updates()` when it is done. Edits made in between are reported once.
  `form.flush_value_updates()` skips the `debounce_ms` wait.
- While the input is invalid, the form shows the errors below the fields and emits
  `validation_error` instead. `form.value()` then raises a `ValueError` (usually a
  `pydantic.ValidationError`).
- For long forms, put the `ModelGui` in a `QScrollArea` with `setWidgetResizable(True)`.

## Changing how a field looks

Labels and tooltips come from the `title` and `description` of `Field`, and limits such
as `ge` and `max_length` apply while typing. For the rest, add a marker with `Annotated`:

| Marker | Effect |
|---|---|
| `NumericUi(unit="m", scale="micro")` | Shows meters as `um`; the value stays in meters |
| `NumericUi(unit="in", scale=0.0254)` | The same for a unit without a prefix |
| `NumericUi(step=0.5, decimals=2)` | Sets the arrow step and the decimals shown |
| `TextUi(placeholder="...", multiline=True)` | Sets the hint and size of a text box |
| `WidgetUi(read_only=True)`, `WidgetUi(visible=False)` | Locks or hides a field |
| `ItemLabel()` | In lists, shows this field after the type, as in `Laser: A1` |
| `CustomEditor("key")` | Uses your own widget |

## Custom editors

Subclass `EditorWidget`, mark the field, and register the editor under the same key:

```python
class SliderEditor(EditorWidget):
    def __init__(self, spec, parent=None):
        super().__init__(parent)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.valueChanged.connect(self.value_changed)
        QHBoxLayout(self).addWidget(self.slider)

    def value(self):
        return self.slider.value()

    def set_value(self, value):
        self.slider.setValue(value)


class Lamp(BaseModel):
    brightness: Annotated[int, CustomEditor("slider")] = 50


form = ModelGui(Lamp, custom_editors={"slider": SliderEditor})
```

Editors read and write JSON data. `spec` describes the field, including its other
markers (`spec.metadata_of(NumericUi)`).

## Development

```
pip install -e ".[dev]"
pytest
python -m qdantic   # demo window
```

## License

MIT
