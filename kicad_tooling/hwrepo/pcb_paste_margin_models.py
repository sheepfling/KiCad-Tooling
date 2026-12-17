"""Reviewed solder-paste aperture margin range."""

from typing import Literal

from pydantic import model_validator

from .model_primitives import NonEmptyText, StrictModel


class PcbPasteMarginMap(StrictModel):
    """Signed per-axis paste margin bounds in integer nanometers."""

    schema_version: Literal["1"] = "1"
    basis: NonEmptyText
    minimum_margin_nm: int
    maximum_margin_nm: int

    @model_validator(mode="after")
    def ordered_range(self) -> "PcbPasteMarginMap":
        if self.minimum_margin_nm > self.maximum_margin_nm:
            raise ValueError("Paste margin maximum must be at least the minimum")
        return self

    def accepts(self, margin_nm: int) -> bool:
        return self.minimum_margin_nm <= margin_nm <= self.maximum_margin_nm
