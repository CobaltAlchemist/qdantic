"""Markers for `Annotated[...]` that tell a form how to show a field."""

from dataclasses import dataclass
from typing import Literal

ScaleName = Literal[
    "pico", "nano", "micro", "milli", "centi", "percent", "kilo", "mega", "giga"
]


@dataclass(frozen=True, slots=True, kw_only=True)
class NumericUi:
    """How to show a number. This never changes the value itself.

    A named `scale` adds its prefix to `unit`: a length in meters is shown in "um" with
    `NumericUi(unit="m", scale="micro")`. For any other unit, `scale` is the value of one
    displayed unit, as in `NumericUi(unit="in", scale=0.0254)`. `step` is in the
    displayed unit. Integers ignore `scale` and `decimals`.
    """

    unit: str | None = None
    scale: ScaleName | float = 1.0
    step: float | None = None
    decimals: int | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class TextUi:
    placeholder: str | None = None
    multiline: bool = False


@dataclass(frozen=True, slots=True, kw_only=True)
class WidgetUi:
    read_only: bool = False
    visible: bool = True


@dataclass(frozen=True, slots=True)
class ItemLabel:
    """Marks the field whose value identifies a model in a list, after its type."""


@dataclass(frozen=True, slots=True)
class CustomEditor:
    """Selects the editor registered under `key` in `ModelGui(custom_editors=...)`."""

    key: str
