"""Markers for `Annotated[...]` that tell a form how to show a field."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True, kw_only=True)
class NumericUi:
    """How to show a number. `scale` and `decimals` never change the value."""

    unit: str | None = None
    scale: str | None = None
    conversion_factor: float | None = None
    step: float | None = None
    decimals: int | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class TextUi:
    placeholder: str | None = None
    multiline: bool = False


@dataclass(frozen=True, slots=True, kw_only=True)
class WidgetUi:
    """`read_only` text can still be selected; `display_only` is greyed out."""

    read_only: bool = False
    display_only: bool = False
    visible: bool = True


@dataclass(frozen=True, slots=True)
class ItemLabel:
    """Marks the field whose value identifies a model in a list, after its type."""


@dataclass(frozen=True, slots=True)
class CustomEditor:
    """Selects the editor registered under `key` in `ModelGui(custom_editors=...)`."""

    key: str
