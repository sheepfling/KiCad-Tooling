"""Project-authored ordered copper layer inventory."""

import re
from typing import Annotated, Literal

from pydantic import Field, model_validator

from .model_primitives import NonEmptyText, StrictModel


def is_canonical_copper_layer(layer: str) -> bool:
    """Recognize canonical KiCad copper names, including inner layers 1–30."""
    return layer in {"F.Cu", "B.Cu"} or bool(re.fullmatch(r"In(?:[1-9]|[12][0-9]|30)\.Cu", layer))


def validate_copper_stack(layers: tuple[str, ...]) -> None:
    """Require the canonical KiCad copper stack order."""
    expected = ("F.Cu", *(f"In{i}.Cu" for i in range(1, len(layers) - 1)), "B.Cu")
    if not 2 <= len(layers) <= 32 or len(layers) % 2 or layers != expected:
        raise ValueError("Copper stack must contain ordered canonical KiCad copper layers")


class PcbCopperStackMap(StrictModel):
    """Reviewed ordered copper layers for the board."""

    schema_version: Literal["1"] = "1"
    basis: NonEmptyText
    copper_layers: Annotated[tuple[str, ...], Field(min_length=2, max_length=32)]

    @model_validator(mode="after")
    def canonical_stack(self) -> "PcbCopperStackMap":
        validate_copper_stack(self.copper_layers)
        return self
