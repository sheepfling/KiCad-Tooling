"""Reviewed root-enable offsets relative to a common event."""

from typing import Annotated

from pydantic import Field, model_validator

from .model_primitives import Identifier, NonEmptyText, StrictModel
from .power_sequence_timing_models import Milliseconds


class PowerSequenceRootOffset(StrictModel):
    """Bounds on a path root's enable assertion after the common event."""

    path_id: Identifier
    earliest_ms: Milliseconds
    latest_ms: Milliseconds


class PowerSequenceJoinOrigins(StrictModel):
    """Project-reviewed timing origins for every participating path."""

    event: NonEmptyText
    basis: NonEmptyText
    offsets: Annotated[tuple[PowerSequenceRootOffset, ...], Field(min_length=2)]

    @model_validator(mode="after")
    def unique_ordered_offsets(self) -> "PowerSequenceJoinOrigins":
        if len({item.path_id.casefold() for item in self.offsets}) != len(self.offsets):
            raise ValueError("Join root offsets must name distinct paths")
        if any(item.earliest_ms > item.latest_ms for item in self.offsets):
            raise ValueError("Join root offset bounds must be ordered")
        return self
