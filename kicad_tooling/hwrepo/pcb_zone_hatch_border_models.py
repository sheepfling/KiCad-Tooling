"""Project-authored hatch border algorithms for identified PCB zones."""

from typing import Annotated, Literal

from pydantic import Field, model_validator

from .model_primitives import NativePcbUuid, NonEmptyText, StrictModel
from .pcb_zone_hatch_border_source import HatchBorderAlgorithm


class PcbZoneHatchBorderRequirement(StrictModel):
    zone_uuid: NativePcbUuid
    algorithm: HatchBorderAlgorithm
    basis: NonEmptyText


class PcbZoneHatchBorderMap(StrictModel):
    schema_version: Literal["1"] = "1"
    requirements: Annotated[tuple[PcbZoneHatchBorderRequirement, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def unique_zones(self) -> "PcbZoneHatchBorderMap":
        ids = tuple(item.zone_uuid.casefold() for item in self.requirements)
        if len(set(ids)) != len(ids):
            raise ValueError("Hatch border algorithm requirements must identify unique zones")
        return self
