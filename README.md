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

Nested models, optional fields, lists, fixed-length tuples, enums and
discriminated unions get their own editors. Other types fall back to a JSON text
box. Do not use a form for secrets such as `SecretStr`: Pydantic masks them, so
their value is lost.

While the form holds invalid input, it shows the errors below the fields, emits
`validation_error` instead of `value_changed`, and `form.value()` raises a
`ValueError` (usually a `pydantic.ValidationError`).

Lists show the type of each model. To tell items of the same type apart, mark the
field that identifies them:

```python
class Laser(BaseModel):
    serial: Annotated[str, ItemLabel()] = "A1"  # listed as "Laser: A1"
```

For long forms, put the `ModelGui` in a `QScrollArea` with
`setWidgetResizable(True)`.

To use your own widget for a field, subclass `qdantic.editors.EditorWidget` and
pass it through `ModelGui(..., custom_editors=...)`; `src/qdantic/demo.py` has an example.

## Development

```
pip install -e ".[dev]"
pytest
python -m qdantic   # demo window
```

## License

MIT
