"""Project-authored rectangular SMD paste aperture bounds."""

from typing import Annotated, Literal

from pydantic import Field, model_validator

from .model_primitives import NonEmptyText, PositiveCount, Reference, StrictModel


class PcbPasteApertureRequirement(StrictModel):
    """Inclusive local-axis aperture dimensions for one exact pad."""

    pad: Reference
    footprint: NonEmptyText
    minimum_x_nm: PositiveCount
    maximum_x_nm: PositiveCount
    minimum_y_nm: PositiveCount
    maximum_y_nm: PositiveCount
    stencil_thickness_nm: PositiveCount | None = None
    minimum_area_ratio_ppm: PositiveCount | None = None
    stencil_basis: NonEmptyText | None = None

    @model_validator(mode="after")
    def ordered_bounds(self) -> "PcbPasteApertureRequirement":
        stencil = (self.stencil_thickness_nm, self.minimum_area_ratio_ppm, self.stencil_basis)
        if any(value is not None for value in stencil) and any(value is None for value in stencil):
            raise ValueError("Stencil area ratio requires thickness, minimum ratio and basis")
        if self.pad.count(".") != 1:
            raise ValueError("Paste aperture requires an exact reference and pad")
        if self.minimum_x_nm > self.maximum_x_nm or self.minimum_y_nm > self.maximum_y_nm:
            raise ValueError("Paste aperture maximum must be at least its minimum")
        return self


class PcbPasteApertureMap(StrictModel):
    """Reviewed rectangular pad aperture dimensions."""

    schema_version: Literal["1"] = "1"
    basis: NonEmptyText
    requirements: Annotated[tuple[PcbPasteApertureRequirement, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def unique_pads(self) -> "PcbPasteApertureMap":
        if len({item.pad.casefold() for item in self.requirements}) != len(self.requirements):
            raise ValueError("Paste aperture pads must be unique")
        return self
