"""Describes the fields of a Pydantic model in the terms a form needs."""

from collections.abc import Iterable
from dataclasses import dataclass
from enum import Enum, Flag
from functools import lru_cache
from pathlib import PurePath
from types import NoneType, UnionType
from typing import Any, Literal, TypeVar, Union, get_args, get_origin

from pydantic import BaseModel
from pydantic.fields import FieldInfo

T = TypeVar("T")

FieldKind = Literal[
    "bool",
    "int",
    "float",
    "text",
    "choice",
    "model",
    "union",
    "list",
    "tuple",
    "json",
]


@dataclass(frozen=True, slots=True)
class UnionVariant:
    tag: str
    title: str
    model_cls: type[BaseModel]


@dataclass(frozen=True, slots=True)
class FieldSpec:
    """One field, list item or tuple item.

    `annotation` is the type without `Annotated` and `None`. `default` is the default
    as JSON data, or None if there is none; editors use the properties below.
    """

    name: str
    title: str
    description: str | None
    annotation: Any
    metadata: tuple[object, ...]
    kind: FieldKind
    optional: bool
    default: object
    empty: object = None
    choices: tuple[tuple[object, str], ...] = ()
    model_cls: type[BaseModel] | None = None
    variants: tuple[UnionVariant, ...] = ()
    discriminator: str | None = None
    items: tuple["FieldSpec", ...] = ()

    @property
    def default_json(self) -> object:
        """The initial value. It is None only for optional fields."""
        return self.default if self.optional else self.present_default_json

    @property
    def present_default_json(self) -> object:
        """The value to start from when an optional field is switched on."""
        if self.default is not None:
            return self.default
        # Only computed when needed, because a model can contain itself.
        if self.kind == "model":
            return model_default_json(self.model_cls)
        if self.kind == "union":
            return model_default_json(self.variants[0].model_cls)
        if self.kind == "tuple":
            return [item.default_json for item in self.items]
        return self.empty

    def metadata_of(self, metadata_type: type[T]) -> T | None:
        for item in self.metadata:
            if type(item) is metadata_type:
                return item
        return None


@lru_cache(maxsize=None)
def model_field_specs(model_cls: type[BaseModel]) -> tuple[FieldSpec, ...]:
    try:
        defaults = model_cls()
    except Exception:  # some fields are required
        defaults = model_cls.model_construct()
    payload = dump_model(defaults)
    return tuple(
        _describe(name, field_label(name), info, payload.get(name))
        for name, info in model_cls.model_fields.items()
    )


def model_default_json(model_cls: type[BaseModel]) -> dict[str, object]:
    """Return a value for every field, including required ones."""
    return {spec.name: spec.default_json for spec in model_field_specs(model_cls)}


def dump_model(model: BaseModel) -> dict[str, object]:
    """Return the JSON-compatible payload that editors work on."""
    return model.model_dump(mode="json", by_alias=False, round_trip=True)


def field_label(name: str) -> str:
    text = name.replace("_", " ").strip()
    return text[:1].upper() + text[1:]


def _describe(
    name: str,
    label: str,
    info: FieldInfo,
    default: object = None,
) -> FieldSpec:
    annotation, infos, optional = _unwrap(info)
    discriminator = _first(item.discriminator for item in infos)
    shape = _shape(annotation, discriminator)
    return FieldSpec(
        name=name,
        title=_first(item.title for item in infos) or label,
        description=_first(item.description for item in infos),
        annotation=annotation,
        metadata=tuple(entry for item in infos for entry in item.metadata),
        optional=optional,
        default=default,
        **shape,
    )


def _unwrap(info: FieldInfo) -> tuple[Any, list[FieldInfo], bool]:
    """Strip `None` and type aliases, collecting the metadata found on the way."""
    infos = [info]
    optional = False
    while True:
        annotation = infos[-1].annotation
        args = get_args(annotation)
        if hasattr(annotation, "__value__"):  # type Alias = ...
            inner = annotation.__value__
        elif get_origin(annotation) in (Union, UnionType) and NoneType in args:
            optional = True
            inner = Union[tuple(arg for arg in args if arg is not NoneType)]
        elif get_origin(annotation) is Literal and None in args and len(args) > 1:
            optional = True
            inner = Literal[tuple(arg for arg in args if arg is not None)]
        else:
            return annotation, infos, optional
        infos.append(FieldInfo.from_annotation(inner))


def _shape(annotation: Any, discriminator: object) -> dict[str, Any]:
    """Return the `FieldSpec` arguments that follow from the type."""
    origin, args = get_origin(annotation), get_args(annotation)
    if annotation is bool:
        return {"kind": "bool", "empty": False}
    if annotation is int:
        return {"kind": "int", "empty": 0}
    if annotation is float:
        return {"kind": "float", "empty": 0.0}
    if annotation is str or _is_subclass(annotation, PurePath):
        return {"kind": "text", "empty": ""}
    if _is_subclass(annotation, BaseModel):
        return {"kind": "model", "model_cls": annotation}
    if choices := _choices(annotation):
        return {"kind": "choice", "empty": choices[0][0], "choices": choices}
    if variants := _variants(annotation, discriminator):
        return {
            "kind": "union",
            "variants": variants,
            "discriminator": discriminator,
        }
    if origin is list:
        item = _describe("item", "Item", FieldInfo.from_annotation(args[0]))
        if item.kind != "json":
            return {"kind": "list", "empty": [], "items": (item,)}
    if origin is tuple and args and args[-1] is not Ellipsis:
        items = tuple(
            _describe(f"item_{number}", f"Item {number}", FieldInfo.from_annotation(arg))
            for number, arg in enumerate(args, start=1)
        )
        return {"kind": "tuple", "items": items}
    empty = {dict: {}, list: []}.get(origin or annotation)
    return {"kind": "json", "empty": empty}


def _choices(annotation: Any) -> tuple[tuple[object, str], ...]:
    """Return (JSON value, label) pairs for a Literal or a simple Enum."""
    if get_origin(annotation) is Literal:
        options = get_args(annotation)
    elif _is_subclass(annotation, Enum) and not issubclass(annotation, Flag):
        options = tuple(annotation)
    else:
        return ()
    choices = []
    for option in options:
        value = option.value if isinstance(option, Enum) else option
        if not isinstance(value, (str, int, float)):
            return ()
        named = isinstance(option, Enum) and not isinstance(value, str)
        choices.append((value, option.name if named else str(value)))
    return tuple(choices)


def _variants(annotation: Any, discriminator: object) -> tuple[UnionVariant, ...]:
    """Return the models of a discriminated union, or nothing if it isn't one."""
    if not isinstance(discriminator, str):
        return ()
    variants = []
    for member in get_args(annotation):
        model_cls = FieldInfo.from_annotation(member).annotation
        if not _is_subclass(model_cls, BaseModel):
            return ()
        tags = get_args(model_cls.model_fields[discriminator].annotation)
        if len(tags) != 1 or not isinstance(tags[0], str):
            return ()
        title = model_cls.model_config.get("title") or model_cls.__name__
        variants.append(UnionVariant(tags[0], title, model_cls))
    return tuple(variants)


def _is_subclass(annotation: Any, base: type) -> bool:
    return isinstance(annotation, type) and issubclass(annotation, base)


def _first(values: Iterable[T | None]) -> T | None:
    return next((value for value in values if value is not None), None)
