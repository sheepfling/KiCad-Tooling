"""Reviewed solder-paste aperture ratio range."""

from typing import Literal

from pydantic import model_validator

from .model_primitives import NonEmptyText, StrictModel


class PcbPasteRatioMap(StrictModel):
    """Signed per-axis paste ratio bounds in parts per million."""

    schema_version: Literal["1"] = "1"
    basis: NonEmptyText
    minimum_ratio_ppm: int
    maximum_ratio_ppm: int

    @model_validator(mode="after")
    def ordered_range(self) -> "PcbPasteRatioMap":
        if self.minimum_ratio_ppm > self.maximum_ratio_ppm:
            raise ValueError("Paste ratio maximum must be at least the minimum")
        return self

    def accepts(self, ratio_ppm: int) -> bool:
        return self.minimum_ratio_ppm <= ratio_ppm <= self.maximum_ratio_ppm
