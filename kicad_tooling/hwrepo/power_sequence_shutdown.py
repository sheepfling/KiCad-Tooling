"""Reviewed shutdown ordering for mapped power-sequence dependencies."""

from fractions import Fraction

from pydantic import Field, model_validator

from .model_primitives import NonEmptyText, StrictModel
from .power_sequence_timing_models import Milliseconds


class PowerShutdownTiming(StrictModel):
    """Bounds relative to one explicitly reviewed common shutdown event."""

    predecessor_invalid_earliest_ms: Milliseconds
    successor_safe_latest_ms: Milliseconds
    required_separation_ms: Milliseconds
    basis: NonEmptyText

    predecessor_invalid_latest_ms: Milliseconds | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    @model_validator(mode="after")
    def ordered_bounds(self) -> "PowerShutdownTiming":
        if (
            self.predecessor_invalid_latest_ms is not None
            and self.predecessor_invalid_latest_ms < self.predecessor_invalid_earliest_ms
        ):
            raise ValueError("Latest predecessor invalid time must follow the earliest time")
        return self


def power_shutdown_issue(dependency_id: str, timing: PowerShutdownTiming) -> str | None:
    """Require the successor to become safe before the predecessor becomes invalid."""
    required = Fraction(str(timing.successor_safe_latest_ms)) + Fraction(
        str(timing.required_separation_ms)
    )
    available = Fraction(str(timing.predecessor_invalid_earliest_ms))
    if available < required:
        return (
            f"{dependency_id}: earliest predecessor invalid time ({available} ms) precedes "
            f"required successor-safe separation ({required} ms); basis: {timing.basis}"
        )
    return None
