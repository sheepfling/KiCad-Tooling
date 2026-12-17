"""Project-authored board-wide thermal relief spoke count requirement."""

from typing import Annotated, Literal

from pydantic import Field

from .model_primitives import NonEmptyText, StrictModel


class PcbThermalSpokeMinimumMap(StrictModel):
    """Minimum resolved spokes required for board-wide thermal relief checks."""

    schema_version: Literal["1"] = "1"
    basis: NonEmptyText
    minimum_resolved_spokes: Annotated[int, Field(strict=True, ge=1, le=4)]
