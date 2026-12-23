# AGENTS.md for `qdantic`

`qdantic` builds a Qt form from a Pydantic model class. Keep it independent of the
applications that use it.

## How it works

```
model class -> FieldSpec per field -> tree of editors -> JSON data -> validated model
```

1. `fields.py` describes each field as a `FieldSpec`: its kind (`"int"`, `"model"`,
   `"union"`, ...), title, default, metadata, and nested specs for items.
2. `editors/factory.py` picks an editor for each spec. It is the only place that does.
3. Editors read and write JSON-compatible data. They never see model instances.
4. `ModelGui` turns the data into a model. Pydantic does all validation; do not
   repeat its rules in the widgets.

| File | Contents |
|---|---|
| `metadata.py` | Markers for `Annotated[...]`: `NumericUi`, `TextUi`, `WidgetUi`, `ItemLabel`, `CustomEditor` |
| `editors/base.py` | `EditorWidget`, the interface of every editor |
| `editors/inputs.py` | Editors made of one Qt input |
| `editors/*_editor.py` | Editors that contain other editors |
| `int_spin_box.py`, `scaled_spin_box.py` | Number inputs |

## Rules

**A form never changes a value the user did not edit.** `IntSpinBox` exists because
`QSpinBox` stops at 32 bits; `ScaledSpinBox` stores the exact float and only rounds
its text. Hidden fields and allowed extra fields stay in the payload of
`_ObjectEditor`. Models are dumped only by `dump_model`. Known exception: secrets
(`SecretStr`) are masked by Pydantic when dumped, so they are lost.

**Editors have no value until `set_value` is called.** Whoever creates an editor
sets its value. Constructors do not.

**One place blocks signals.** `_ObjectEditor.set_value` silences changes made by code,
so other editors need no blocking for that. One user action emits `value_changed`
once. Selecting a list item is not an edit.

**`_OptionalEditor` is the only one that deals with `None`.** Other editors always get
a real value, unless a custom editor sets `handles_optional`.

**Optional and union editors create their contents on first use.** This is what lets a
model contain itself.

**Errors go to the field they belong to.** `ModelGui` passes them down through
`show_errors`; each container keeps what its parts can show and returns the rest, so
that no error is lost. What reaches `ModelGui` again is shown below the form.

**Never guess meaning from a field's name.** List items show their type; a model opts in
to more with `ItemLabel()`.

**Inputs accept incomplete text while typing**, such as `1e-` or a number that is still
below the minimum, and move to the nearest limit when editing finishes.

**`import qdantic` must not import Qt.** `__init__.py` loads `ModelGui` on first use, so
that models can be annotated in programs without a GUI.

## Custom editors

Mark the field with `CustomEditor("key")` and register the editor under that key with
`ModelGui(custom_editors=...)` (`demo.py`). Settings for the editor go in a marker of
their own (`tests/span.py`). There is no global registry. Editors for one application
belong in that application.

## Public API

What `qdantic/__init__.py` exports is public. Everything else can change in any
release. Keep one way to do each thing.

## Releases

Set the version in `pyproject.toml` and publish a GitHub release tagged `v<version>`.
`publish.yml` runs the tests and uploads the package to PyPI.

## Tests

Test through `ModelGui` with real input (`tests/test_input.py`) rather than through
internals or mocks. Use `qtbot` and `qtbot.addWidget(...)`.
