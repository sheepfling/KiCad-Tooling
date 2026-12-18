"""Project-authored end-to-end startup deadlines for ordered dependency paths."""

from typing import Annotated

from pydantic import Field, model_validator

from .model_primitives import Identifier, NonEmptyText, StrictModel
from .power_sequence_timing_models import Milliseconds


class PowerSequencePathDeadline(StrictModel):
    """Latest final enable relative to the first stage's enable assertion."""

    id: Identifier
    dependency_ids: Annotated[tuple[Identifier, ...], Field(min_length=2)]
    latest_enable_ms: Milliseconds
    basis: NonEmptyText
    earliest_enable_ms: Milliseconds | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    final_output_valid_max_after_enable_ms: Milliseconds | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    output_valid_deadline_ms: Milliseconds | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    output_valid_basis: NonEmptyText | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    @model_validator(mode="after")
    def complete_output_deadline(self) -> "PowerSequencePathDeadline":
        if self.earliest_enable_ms is not None and self.earliest_enable_ms > self.latest_enable_ms:
            raise ValueError("Earliest path enable cannot exceed the latest deadline")
        fields = (
            self.final_output_valid_max_after_enable_ms,
            self.output_valid_deadline_ms,
            self.output_valid_basis,
        )
        if any(value is None for value in fields) and any(value is not None for value in fields):
            raise ValueError("Output-valid deadline requires a settling bound and basis")
        return self
