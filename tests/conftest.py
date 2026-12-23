import os
from functools import lru_cache
from types import SimpleNamespace
from typing import Annotated

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

pytest.importorskip("PySide6")


@lru_cache(maxsize=1)
def _sandbox_spec() -> SimpleNamespace:
    from pydantic import BaseModel, Field
    from qdantic import CustomEditor, NumericUi
    from span import Span, SpanEditor, SpanSpec

    class NestedSandboxModel(BaseModel):
        enabled: bool = True
        count: int = 2
        label: str = "nested"

    class ListItemModel(BaseModel):
        name: str = "alpha"
        weight: float = 0.25

    class SandboxModel(BaseModel):
        integer_scalar: int = 7
        floating_scalar: float = 0.5
        text_scalar: str = "sandbox"
        optional_scalar: float | None = None
        nested: NestedSandboxModel = Field(default_factory=NestedSandboxModel)
        homogeneous_list: list[ListItemModel] = Field(
            default_factory=lambda: [
                ListItemModel(),
                ListItemModel(name="beta", weight=0.5),
            ]
        )
        span: Annotated[Span, SpanSpec(), CustomEditor("span")] = Field(
            default_factory=lambda: Span(0.5, 1.5)
        )
        meter_anchor: Annotated[float, NumericUi(unit="m", scale="milli")] = 1.5e-3
        second_anchor: Annotated[float, NumericUi(unit="s", scale="milli")] = 2.5e-3

    default_model = SandboxModel()
    updated_model = SandboxModel(
        integer_scalar=11,
        floating_scalar=1.25,
        text_scalar="updated",
        optional_scalar=3.5,
        nested=NestedSandboxModel(enabled=False, count=9, label="changed"),
        homogeneous_list=[
            ListItemModel(name="gamma", weight=0.75),
            ListItemModel(name="delta", weight=0.9),
        ],
        span=Span(4.0, 4.5),
        meter_anchor=3.0e-3,
        second_anchor=4.0e-3,
    )

    return SimpleNamespace(
        model_cls=SandboxModel,
        nested_model_cls=NestedSandboxModel,
        list_item_model_cls=ListItemModel,
        default_model=default_model,
        default_payload=default_model.model_dump(),
        updated_model=updated_model,
        updated_payload=updated_model.model_dump(),
        custom_editors={"span": SpanEditor},
    )


@pytest.fixture(scope="session")
def sandbox_spec() -> SimpleNamespace:
    return _sandbox_spec()


@pytest.fixture(scope="session")
def model_gui_cls():
    from qdantic import ModelGui

    return ModelGui

@pytest.fixture(scope="session")
def demo_widget_factory():
    from qdantic.demo import DemoWidget

    return DemoWidget
