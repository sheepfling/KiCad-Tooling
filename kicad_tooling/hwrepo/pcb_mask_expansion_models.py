"""Reviewed range for board-wide solder-mask expansion."""

from typing import Literal

from pydantic import model_validator

from .model_primitives import NonEmptyText, StrictModel


class PcbMaskExpansionMap(StrictModel):
    """Signed board-wide expansion limits in integer nanometers."""

    schema_version: Literal["1"] = "1"
    basis: NonEmptyText
    minimum_expansion_nm: int
    maximum_expansion_nm: int

    @model_validator(mode="after")
    def ordered_range(self) -> "PcbMaskExpansionMap":
        if self.minimum_expansion_nm > self.maximum_expansion_nm:
            raise ValueError("Mask expansion maximum must be at least the minimum")
        return self

    def accepts(self, expansion_nm: int) -> bool:
        return self.minimum_expansion_nm <= expansion_nm <= self.maximum_expansion_nm
