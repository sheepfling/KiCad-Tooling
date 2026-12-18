"""Reviewed all-of startup joins across ordered power paths."""

from typing import Annotated

from pydantic import Field, model_validator

from .model_primitives import Identifier, NonEmptyText, StrictModel
from .power_sequence_timing_models import Milliseconds


class PowerSequenceJoinDeadline(StrictModel):
    """Final enable requires every named path, relative to a common root enable."""

    id: Identifier
    path_ids: Annotated[tuple[Identifier, ...], Field(min_length=2)]
    latest_enable_ms: Milliseconds
    basis: NonEmptyText
    earliest_enable_ms: Milliseconds | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    @model_validator(mode="after")
    def ordered_bounds(self) -> "PowerSequenceJoinDeadline":
        if len({id_.casefold() for id_ in self.path_ids}) != len(self.path_ids):
            raise ValueError("Join path IDs must be unique")
        if self.earliest_enable_ms is not None and self.earliest_enable_ms > self.latest_enable_ms:
            raise ValueError("Earliest join enable cannot exceed latest deadline")
        return self
