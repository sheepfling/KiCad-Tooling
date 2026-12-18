"""Reviewed all-of startup joins across ordered power paths."""

from typing import Annotated

from pydantic import Field, model_validator

from .model_primitives import Identifier, NonEmptyText, StrictModel
from .power_sequence_join_delay import PowerSequenceJoinDelay
from .power_sequence_join_offsets import PowerSequenceJoinOrigins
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

    propagation: PowerSequenceJoinDelay | None = Field(default=None, exclude_if=lambda v: v is None)

    origins: PowerSequenceJoinOrigins | None = Field(default=None, exclude_if=lambda v: v is None)

    output_settling_min_ms: Milliseconds | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    output_settling_max_ms: Milliseconds | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    output_valid_earliest_ms: Milliseconds | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    output_valid_latest_ms: Milliseconds | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    output_valid_basis: NonEmptyText | None = Field(default=None, exclude_if=lambda v: v is None)

    @model_validator(mode="after")
    def ordered_bounds(self) -> "PowerSequenceJoinDeadline":
        if len({id_.casefold() for id_ in self.path_ids}) != len(self.path_ids):
            raise ValueError("Join path IDs must be unique")
        if self.earliest_enable_ms is not None and self.earliest_enable_ms > self.latest_enable_ms:
            raise ValueError("Earliest join enable cannot exceed latest deadline")
        if self.origins is not None and {
            item.path_id.casefold() for item in self.origins.offsets
        } != {id_.casefold() for id_ in self.path_ids}:
            raise ValueError("Join origins must cover exactly the named paths")
        minimum = (self.output_settling_min_ms, self.output_valid_earliest_ms)
        maximum = (self.output_settling_max_ms, self.output_valid_latest_ms)
        for pair in (minimum, maximum):
            if (pair[0] is None) != (pair[1] is None):
                raise ValueError("Join output bounds require settling and absolute time")
        has_output = any(v is not None for v in (*minimum, *maximum))
        if has_output != (self.output_valid_basis is not None):
            raise ValueError("Join output bounds require a reviewed basis")
        if (
            self.output_settling_min_ms is not None
            and self.output_settling_max_ms is not None
            and self.output_settling_min_ms > self.output_settling_max_ms
        ):
            raise ValueError("Join output settling bounds must be ordered")
        if (
            self.output_valid_earliest_ms is not None
            and self.output_valid_latest_ms is not None
            and self.output_valid_earliest_ms > self.output_valid_latest_ms
        ):
            raise ValueError("Join output-valid bounds must be ordered")
        return self
