"""Project-authored board-wide copper connection width requirement."""

from typing import Annotated, Literal

from pydantic import Field

from .model_primitives import NonEmptyText, StrictModel


class PcbConnectionWidthMinimumMap(StrictModel):
    """Minimum width required for board-wide copper connection checks."""

    schema_version: Literal["1"] = "1"
    basis: NonEmptyText
    minimum_connection_width_nm: Annotated[int, Field(strict=True, ge=1, le=100_000_000)]
