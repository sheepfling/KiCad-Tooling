"""Project-authored nominal PCB thickness range."""

from typing import Literal

from pydantic import model_validator

from .model_primitives import NonEmptyText, PositiveCount, StrictModel


class PcbBoardThicknessMap(StrictModel):
    """Reviewed nominal board thickness range in nanometers."""

    schema_version: Literal["1"] = "1"
    basis: NonEmptyText
    minimum_thickness_nm: PositiveCount
    maximum_thickness_nm: PositiveCount

    @model_validator(mode="after")
    def ordered_range(self) -> "PcbBoardThicknessMap":
        if self.maximum_thickness_nm < self.minimum_thickness_nm:
            raise ValueError("Board thickness maximum must be at least the minimum")
        return self
