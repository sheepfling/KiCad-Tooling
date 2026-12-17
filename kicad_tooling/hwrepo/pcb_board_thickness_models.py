"""Project-authored nominal PCB thickness range."""

from typing import Literal

from pydantic import model_validator

from .model_primitives import NonEmptyText, NonNegativeCount, PositiveCount, StrictModel


class PcbBoardThicknessTolerance(StrictModel):
    """Reviewed fabrication deviations from the saved nominal thickness."""

    minus_nm: NonNegativeCount
    plus_nm: NonNegativeCount
    basis: NonEmptyText


class PcbBoardThicknessMap(StrictModel):
    """Reviewed nominal board thickness range in nanometers."""

    schema_version: Literal["1"] = "1"
    basis: NonEmptyText
    minimum_thickness_nm: PositiveCount
    maximum_thickness_nm: PositiveCount
    fabrication_tolerance: PcbBoardThicknessTolerance | None = None

    @model_validator(mode="after")
    def ordered_range(self) -> "PcbBoardThicknessMap":
        if self.maximum_thickness_nm < self.minimum_thickness_nm:
            raise ValueError("Board thickness maximum must be at least the minimum")
        tolerance = self.fabrication_tolerance
        if tolerance is not None and (
            tolerance.minus_nm + tolerance.plus_nm
            > self.maximum_thickness_nm - self.minimum_thickness_nm
        ):
            raise ValueError("Fabrication tolerance exceeds the allowed board thickness range")
        return self

    def thickness_interval_nm(self, nominal_nm: int) -> tuple[int, int]:
        """Return the inclusive finished-thickness bounds for this nominal."""
        tolerance = self.fabrication_tolerance
        if tolerance is None:
            return nominal_nm, nominal_nm
        return nominal_nm - tolerance.minus_nm, nominal_nm + tolerance.plus_nm

    def accepts_thickness(self, nominal_nm: int) -> bool:
        """Check the full authored interval against the allowed range."""
        lower, upper = self.thickness_interval_nm(nominal_nm)
        return self.minimum_thickness_nm <= lower and upper <= self.maximum_thickness_nm
