from typing import Annotated, Literal, Union

import pytest
from annotated_types import Gt, Lt
from pydantic import BaseModel, Field
from typing_extensions import TypeAliasType

from qdantic import NumericUi
from qdantic.fields import FieldSpec, model_field_specs
from span import Span, SpanSpec


class Cat(BaseModel):
    kind: Literal["cat"] = "cat"
    lives: int = 9


class Dog(BaseModel):
    kind: Literal["dog"]
    bark: int = 1


def _specs(model_cls: type[BaseModel]) -> dict[str, FieldSpec]:
    return {spec.name: spec for spec in model_field_specs(model_cls)}


def test_common_types_and_their_defaults():
    class ExampleModel(BaseModel):
        scalar: Annotated[float, NumericUi(unit="m", scale="milli")] = 1.5e-3
        child: Cat = Cat(lives=3)
        values: list[int] = [1, 2]
        pair: tuple[int, str] = (1, "ok")
        status: Literal["ready", "running"] = "running"
        span: Annotated[Span, SpanSpec()] = Field(
            default_factory=lambda: Span(0.0, 1.0)
        )

    specs = _specs(ExampleModel)

    assert {name: (spec.kind, spec.initial_value) for name, spec in specs.items()} == {
        "scalar": ("float", 1.5e-3),
        "child": ("model", {"kind": "cat", "lives": 3}),
        "values": ("list", [1, 2]),
        "pair": ("tuple", [1, "ok"]),
        "status": ("choice", "running"),
        "span": ("json", {"low": 0.0, "high": 1.0}),
    }
    assert specs["scalar"].metadata_of(NumericUi) == NumericUi(unit="m", scale="milli")
    assert specs["status"].choices == (("ready", "ready"), ("running", "running"))
    assert specs["span"].metadata_of(SpanSpec) == SpanSpec()
    assert specs["span"].metadata_of(NumericUi) is None


def test_required_fields_start_from_an_empty_value():
    class RequiredModel(BaseModel):
        name: str
        values: list[int]
        extra: dict[str, int]
        pet: Annotated[Cat | Dog, Field(discriminator="kind")]
        given: int = 5

    specs = _specs(RequiredModel)

    assert {name: spec.initial_value for name, spec in specs.items()} == {
        "name": "",
        "values": [],
        "extra": {},
        "pet": {"kind": "cat", "lives": 9},
        "given": 5,
    }
    assert [variant.tag for variant in specs["pet"].variants] == ["cat", "dog"]


@pytest.mark.parametrize(
    ("annotation", "kind"),
    [
        (int | None, "int"),
        (Literal["a", "b", None], "choice"),
        (Annotated[Cat | Dog, Field(discriminator="kind")] | None, "union"),
        (int | str | None, "json"),
    ],
)
def test_none_makes_a_field_optional(annotation, kind):
    class OptionalModel(BaseModel):
        field: annotation = None

    spec = _specs(OptionalModel)["field"]

    assert spec.optional
    assert spec.kind == kind
    assert spec.initial_value is None


def test_metadata_is_collected_through_aliases_optionals_and_items():
    positive = TypeAliasType("positive", Annotated[float, Field(gt=0.0, title="Alias")])

    class NestedModel(BaseModel):
        alias: Annotated[Union[positive, None], NumericUi(unit="m")] = None
        values: list[Annotated[float, Field(gt=0.0, lt=1.0)]] = []

    specs = _specs(NestedModel)
    (item,) = specs["values"].items

    assert specs["alias"].kind == "float"
    assert specs["alias"].title == "Alias"
    assert specs["alias"].metadata_of(NumericUi) == NumericUi(unit="m")
    assert specs["alias"].metadata_of(Gt) == Gt(0.0)
    assert specs["values"].metadata == ()
    assert item.metadata == (Gt(0.0), Lt(1.0))
